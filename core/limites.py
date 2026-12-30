"""Limite de tentativas no login e no "esqueci minha senha", por IP e por conta.

Os contadores ficam no banco (modelo Limite) para não zerar a cada deploy.
E-mail e usuário entram só como hash na chave.
"""

import hashlib
import ipaddress
from datetime import timedelta

from django.contrib.admin.forms import AdminAuthenticationForm
from django.contrib.auth.backends import ModelBackend
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.views import PasswordResetView
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

JANELA_LOGIN = timedelta(minutes=15)
LOGIN_POR_CONTA = 10  # senhas erradas na mesma conta em 15 minutos
LOGIN_POR_IP = 30  # senhas erradas do mesmo IP em 15 minutos (várias contas)
JANELA_SENHA = timedelta(hours=1)
SENHA_POR_EMAIL = 3  # pedidos de link para o mesmo e-mail por hora
SENHA_POR_IP = 10  # pedidos de link do mesmo IP por hora

MSG_LOGIN = (
    "Muitas tentativas de entrar. Espere 15 minutos e tente de novo, "
    "ou use “Esqueci minha senha”."
)
MSG_SENHA = "Muitos pedidos de link em pouco tempo. Espere uma hora e tente de novo."

# E-mails que qualquer um dispara (cadastro, nova senha, troca de e-mail), somados (achado N9 da auditoria de
# 28/12, noite). A Brevo grátis manda 300 por dia: um IP sozinho chegava a 480. Metade fica para o resto
# (acesso mandado pela equipe e alertas).
JANELA_DIA = timedelta(days=1)
EMAILS_POR_DIA = 150
EMAILS_POR_IP_DIA = 20
MSG_EMAILS = "Muitos e-mails pedidos hoje. Tente de novo amanhã."


def ip_do(request):
    """IP do aluno, para o limite por IP (achado M3 da auditoria).

    O nginx do kit fala com o gunicorn em 127.0.0.1 e põe o IP real em X-Real-IP
    (`proxy_set_header X-Real-IP $remote_addr`, que sobrescreve o que o cliente mandou).
    Só confiamos nesse cabeçalho quando a conexão vem do próprio servidor (REMOTE_ADDR
    local): quem fala direto com o app não escolhe o próprio IP. X-Forwarded-For não é
    lido, porque o cliente pode mandar o dele. Sem cabeçalho e com IP interno, um IP
    seria o mesmo para todo mundo: nesse caso não há limite por IP, só por conta.
    """
    remoto = (request.META.get("REMOTE_ADDR") or "").strip()
    try:
        conexao = ipaddress.ip_address(remoto) if remoto else None
    except ValueError:
        conexao = None
    do_proxy = conexao is None or conexao.is_loopback  # sem endereço: socket local
    ip = request.META.get("HTTP_X_REAL_IP", "").strip() if do_proxy else remoto
    try:
        endereco = ipaddress.ip_address(ip)
    except ValueError:
        return None
    if endereco.is_loopback or endereco.is_unspecified:
        return None
    if not do_proxy and endereco.is_private:  # conexão direta de rede interna: vale só o limite por conta
        return None
    if endereco.version == 6:
        # Uma conexão IPv6 comum tem um /64 inteiro (bilhões de endereços): conta pelo bloco (achado Q20, 30/12).
        return str(ipaddress.ip_network(f"{endereco}/64", strict=False))
    return str(endereco)


def _normal(texto):
    """O que foi digitado como o Django o lê (NFKC, sem espaço nas pontas)."""
    import unicodedata

    return unicodedata.normalize("NFKC", texto).strip() if isinstance(texto, str) else ""


def contas_do_login(texto):
    """As contas que o texto digitado no campo E-mail pode querer dizer, na ordem em que a senha é conferida
    (achado V10 da quinta auditoria, 30/12): o usuário exato; a conta com esse e-mail, sem diferença de maiúsculas;
    o usuário sem diferença de maiúsculas (equipe que entra pelo nome de usuário, conta sem e-mail). E-mail ou
    usuário que bate com mais de uma conta não vale (só o exato)."""
    from django.contrib.auth.models import User

    t = _normal(texto)
    if not t:
        return []
    achou = list(User.objects.filter(username=t)[:1])
    if "@" in t:
        por_email = list(User.objects.filter(email__iexact=t)[:2])
        if len(por_email) == 1:
            achou += por_email
    por_usuario = list(User.objects.filter(username__iexact=t)[:2])
    if len(por_usuario) == 1:
        achou += por_usuario
    vistos = set()
    return [u for u in achou if not (u.pk in vistos or vistos.add(u.pk))]


def chave_da_conta(texto):
    """O usuário digitado como o Django o lê (NFKC) e sem diferença de maiúsculas: "ａｎａ" e "ANA" contam na mesma
    chave que "ana" (achado Q20 da auditoria de 30/12: cada grafia ganhava 10 tentativas novas). Conta que existe
    conta pelo id, achada como o login acha (e-mail ou usuário, achado V10). Recebe também a própria conta."""
    if hasattr(texto, "pk"):
        return f"u{texto.pk}"
    contas = contas_do_login(texto)
    return f"u{contas[0].pk}" if contas else _normal(texto).casefold()


class EntraPeloEmail(ModelBackend):
    """Entrar com o e-mail da conta, sem diferença de maiúsculas, ou com o usuário (achado V10 da quinta auditoria,
    30/12). A tela diz "E-mail", mas o ModelBackend só achava o usuário escrito igualzinho: quem trocava o e-mail
    no Perfil só entrava com o antigo, e "Ana@..." não entrava (e gastava o limite da conta).

    Escolha: procurar pelo e-mail em vez de trocar o usuário quando o e-mail novo é confirmado. Assim nenhum dado
    muda, vale para quem já trocou o e-mail antes, a equipe sem e-mail continua entrando pelo usuário e o usuário de
    quem trocou não fica de repente igual ao e-mail de outra conta.

    O ModelBackend segue na lista do settings só para as sessões abertas antes desta mudança: quando a senha não
    confere aqui, o pedido para (PermissionDenied) e ele não confere de novo."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        from django.contrib.auth.models import User

        if username is None:
            username = kwargs.get(User.USERNAME_FIELD)
        if username is None or password is None:
            return None
        contas = contas_do_login(username)
        if not contas:
            User().set_password(password)  # o mesmo tempo de quando a conta existe, como no ModelBackend
        for u in contas:
            if u.check_password(password) and self.user_can_authenticate(u):
                return u
        raise PermissionDenied


def email_liberado(ip):
    """Ainda dá para mandar e-mail pedido por este IP hoje (e pelo site todo)?"""
    import logging

    if estourou("emails-dia", "todos", EMAILS_POR_DIA, JANELA_DIA):
        logging.getLogger(__name__).warning("Teto diário de e-mails de cadastro e senha atingido")
        return False
    return not estourou("emails-ip-dia", ip, EMAILS_POR_IP_DIA, JANELA_DIA)


def contar_email(ip):
    contar("emails-dia", "todos", JANELA_DIA)
    contar("emails-ip-dia", ip, JANELA_DIA)


def travar_aluno(aluno):
    """Trava a linha do usuário até o fim da transação em curso (achado B6 da auditoria): as contagens de
    limite por aluno (treinos, folhas, conversa, pedidos de edital, reportes) contam e depois criam, e dois
    pedidos ao mesmo tempo passavam juntos do limite. Com a trava, o segundo espera o primeiro gravar.
    Chame dentro de transaction.atomic. No SQLite não faz nada (lá a escrita já é uma por vez)."""
    from django.contrib.auth.models import User

    pk = getattr(aluno, "pk", aluno)
    if pk:
        list(User.objects.select_for_update().filter(pk=pk).values_list("pk", flat=True))


def _chave(tipo, valor):
    return tipo + ":" + hashlib.sha256(str(valor).strip().lower().encode()).hexdigest()[:40]


def estourou(tipo, valor, maximo, janela):
    from .models import Limite

    if not valor:
        return False
    l = Limite.objects.filter(chave=_chave(tipo, valor)).first()
    return bool(l and l.inicio > timezone.now() - janela and l.contagem >= maximo)


def contagem(tipo, valor, janela):
    """Quantas vezes o contador contou na janela em curso (0 se não há janela aberta)."""
    from .models import Limite

    if not valor:
        return 0
    l = Limite.objects.filter(chave=_chave(tipo, valor)).first()
    return l.contagem if l and l.inicio > timezone.now() - janela else 0


def contar(tipo, valor, janela):
    from .models import Limite

    if not valor:
        return
    agora = timezone.now()
    with transaction.atomic():
        l, novo = Limite.objects.select_for_update().get_or_create(
            chave=_chave(tipo, valor), defaults=dict(inicio=agora, contagem=0)
        )
        if l.inicio <= agora - janela:
            l.inicio, l.contagem = agora, 0
        l.contagem += 1
        l.save()
    # Faxina: contador parado há mais de um dia não serve para nada.
    Limite.objects.filter(inicio__lt=agora - timedelta(days=1)).delete()


def zerar(tipo, valor):
    from .models import Limite

    if valor:
        Limite.objects.filter(chave=_chave(tipo, valor)).delete()


def senha_bloqueada(request, usuario):
    """Troca de senha e exclusão de conta pedem a senha atual: usam os mesmos contadores do login
    (achado B4 da auditoria), para quem tem uma sessão roubada não testar senhas à vontade por elas."""
    return estourou("login-conta", chave_da_conta(usuario), LOGIN_POR_CONTA, JANELA_LOGIN) or estourou(
        "login-ip", ip_do(request), LOGIN_POR_IP, JANELA_LOGIN
    )


def senha_errada(request, usuario):
    contar("login-conta", chave_da_conta(usuario), JANELA_LOGIN)
    contar("login-ip", ip_do(request), JANELA_LOGIN)


class ComLimite:
    """Limite de senhas erradas por conta e por IP, para qualquer formulário de entrada."""

    def clean(self):
        conta = chave_da_conta(self.data.get("username"))
        ip = ip_do(self.request) if self.request else None
        if estourou("login-conta", conta, LOGIN_POR_CONTA, JANELA_LOGIN) or estourou(
            "login-ip", ip, LOGIN_POR_IP, JANELA_LOGIN
        ):
            raise ValidationError(MSG_LOGIN, code="limite")
        try:
            dados = super().clean()
        except ValidationError:
            contar("login-conta", conta, JANELA_LOGIN)
            contar("login-ip", ip, JANELA_LOGIN)
            raise
        zerar("login-conta", conta)
        return dados


class FormEntrar(ComLimite, AuthenticationForm):
    """Entrada do app (/entrar/). O campo de usuário diz E-mail, porque o aluno entra com o e-mail, e abre o teclado
    de e-mail no celular (auditoria de UX de 30/12, U9). Conta da equipe sem e-mail no usuário continua entrando."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "E-mail"
        self.fields["username"].widget.attrs.update(inputmode="email", autocapitalize="none", spellcheck="false")


class FormEntrarPainel(ComLimite, AdminAuthenticationForm):
    """Entrada do painel do Django (/painel/login/), com os mesmos contadores do /entrar/ (achado N2 da
    auditoria de 28/12, noite: o painel aceitava senha errada sem limite)."""


class NovaSenhaComLimite(PasswordResetView):
    """Cada pedido manda um e-mail pela Brevo (300 por dia no plano grátis)."""

    def form_valid(self, form):
        email = form.cleaned_data["email"]
        ip = ip_do(self.request)
        if estourou("senha-email", email, SENHA_POR_EMAIL, JANELA_SENHA) or estourou(
            "senha-ip", ip, SENHA_POR_IP, JANELA_SENHA
        ):
            form.add_error(None, MSG_SENHA)
            return self.form_invalid(form)
        # Teto de e-mails (achado N9). Confere para todo pedido (a resposta não diz se a conta existe), mas só
        # conta quando o e-mail sai mesmo: sem conta, o Django não manda nada.
        sai = any(True for _ in form.get_users(email))
        if not email_liberado(ip):
            form.add_error(None, MSG_EMAILS)
            return self.form_invalid(form)
        contar("senha-email", email, JANELA_SENHA)
        contar("senha-ip", ip, JANELA_SENHA)
        if sai:
            contar_email(ip)
        return super().form_valid(form)
