"""Cadastro pelo link: a pessoa cria a própria conta em /cadastro/<token>/.

O link é ligado, desligado e trocado no Início do admin (/#admin). Sem link ligado, o
cadastro fica fechado e as contas continuam nascendo só pela equipe (Alunos > Novo aluno).

Confirmação do e-mail (achado B3 da auditoria, 27/12/2026): o formulário pede só nome e e-mail
e manda um link para esse e-mail. A conta só nasce quando a pessoa abre o link e cria a senha,
então ninguém cria conta com o e-mail de outra pessoa nem escolhe a senha dela. O link é assinado
(nome, e-mail e convite dentro dele, sem nada guardado no banco) e vale 24 horas. A tela depois do
envio é a mesma com ou sem conta para aquele e-mail: quem já tem conta recebe um e-mail lembrando
de entrar ou de usar Esqueci minha senha, e a tela não revela quais e-mails têm conta.

Quem confirma cai logado no app e, como qualquer aluno, aceita os termos na primeira tela.

Proteção: no máximo CADASTRO_POR_IP envios do formulário por IP em uma hora e CADASTRO_POR_EMAIL
e-mails para o mesmo endereço por hora (mesmo esquema de core/limites.py); e-mail único (o usuário
da conta é o próprio e-mail, como no admin).
"""

import re
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import login
from django.contrib.auth.password_validation import validate_password
from django.core import signing
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.shortcuts import redirect, render
from django.template.loader import render_to_string
from django.views.decorators.cache import never_cache

from .limites import MSG_EMAILS, contar, contar_email, email_liberado, estourou, ip_do
from .models import Aluno, ConviteCadastro, User

JANELA = timedelta(hours=1)
CADASTRO_POR_IP = 10  # envios do formulário do mesmo IP por hora (certos ou errados)
CADASTRO_POR_EMAIL = 3  # e-mails de cadastro para o mesmo endereço por hora
VALIDADE = 24 * 3600  # o link do e-mail vale 24 horas
SAL = "vortte.cadastro.confirmar"
MSG_LIMITE = "Muitas tentativas de cadastro em pouco tempo. Espere uma hora e tente de novo."


def ativo():
    return ConviteCadastro.objects.filter(ativo=True).order_by("-criado").first()


def _convite(token):
    if not token:
        return None
    return ConviteCadastro.objects.filter(token=token, ativo=True).first()


def _existe(email):
    return User.objects.filter(Q(email__iexact=email) | Q(username__iexact=email)).exists()


@never_cache
def cadastro(r, token):
    """Passo 1: nome e e-mail. Manda o link de confirmação."""
    c = _convite(token)
    if not c:
        return render(r, "conta/cadastro_fechado.html", status=404)
    if r.user.is_authenticated:
        return redirect("/")
    dados = dict(nome="", email="")
    erros = []
    if r.method == "POST":
        ip = ip_do(r)
        dados = dict(
            nome=" ".join(str(r.POST.get("nome", "")).split())[:150],
            email=str(r.POST.get("email", "")).strip().lower()[:254],
        )
        if estourou("cadastro-ip", ip, CADASTRO_POR_IP, JANELA):
            erros = [MSG_LIMITE]
        else:
            contar("cadastro-ip", ip, JANELA)
            erros = _validar(dados)
            if not erros and estourou("cadastro-email", dados["email"], CADASTRO_POR_EMAIL, JANELA):
                erros = [MSG_LIMITE]
            if not erros and not email_liberado(ip):
                erros = [MSG_EMAILS]
            if not erros:
                contar("cadastro-email", dados["email"], JANELA)
                contar_email(ip)
                _mandar(r, c, dados)
                return render(r, "conta/cadastro_enviado.html", dict(email=dados["email"]))
    return render(r, "conta/cadastro.html", dict(dados=dados, erros=erros))


NOME_OK = re.compile(r"^[^\W\d_]+\.?(?:(?: |-|' ?)[^\W\d_]+\.?)*$")


def _validar(dados):
    erros = []
    if not dados["nome"]:
        erros.append("Informe seu nome.")
    elif len(dados["nome"]) > 60 or not NOME_OK.match(dados["nome"]):
        # Só letras, espaço, ponto, hífen e apóstrofo (achado Q50 da auditoria de 30/12: dava para pôr um endereço de
        # site no nome e o e-mail do Vortte levava o link de golpe para outra pessoa).
        erros.append("Escreva seu nome só com letras.")
    try:
        if len(dados["email"]) > 150:  # vira o usuário, que tem 150 (achado Q48)
            raise ValidationError("longo")
        validate_email(dados["email"])
    except ValidationError:
        erros.append("Confira o e-mail.")
    return erros


def _mandar(r, c, dados):
    """Manda o link de confirmação ou, se o e-mail já tem conta, o lembrete de entrar."""
    if _existe(dados["email"]):
        base = r.build_absolute_uri("/")
        ctx = dict(nome=dados["nome"].split(" ")[0], entrar=base + "entrar/", esqueci=base + "esqueci-senha/")
        assunto, modelo = "Você já tem conta no Vortte Concursos", "conta/cadastro_ja_tem_conta"
    else:
        assinado = signing.dumps(dict(n=dados["nome"], e=dados["email"], c=c.pk), salt=SAL, compress=True)
        ctx = dict(nome=dados["nome"].split(" ")[0], link=r.build_absolute_uri(f"/cadastro/confirmar/{assinado}/"))
        assunto, modelo = "Confirme seu e-mail no Vortte Concursos", "conta/cadastro_confirmar"
    send_mail(assunto, render_to_string(modelo + ".txt", ctx), settings.DEFAULT_FROM_EMAIL, [dados["email"]],
              html_message=render_to_string(modelo + ".html", ctx))


def _ler(assinado):
    try:
        d = signing.loads(assinado, salt=SAL, max_age=VALIDADE)
        return dict(nome=str(d["n"])[:150], email=str(d["e"])[:254], convite=int(d["c"]))
    except (signing.BadSignature, KeyError, TypeError, ValueError):
        return None


@never_cache
def confirmar(r, assinado):
    """Passo 2: a pessoa abriu o link do e-mail e cria a senha. Só aqui a conta nasce."""
    if r.user.is_authenticated:
        return redirect("/")
    d = _ler(assinado)
    if not d:
        return render(r, "conta/cadastro_link_vencido.html", status=400)
    c = ConviteCadastro.objects.filter(pk=d["convite"], ativo=True).first()
    if not c:
        return render(r, "conta/cadastro_fechado.html", status=404)
    if _existe(d["email"]):
        return render(r, "conta/cadastro_ja_criada.html", dict(email=d["email"]))
    erros = []
    if r.method == "POST":
        # Senha uma vez só, com o botão de mostrar (auditoria de UX de 30/12, U9). Página antiga aberta que ainda
        # manda o "Repita a senha" continua conferida.
        senha = r.POST.get("senha", "")
        u, erros = _criar(c, d, senha, r.POST.get("confirmar", senha))
        if u:
            login(r, u, backend="django.contrib.auth.backends.ModelBackend")
            return redirect("/")
    return render(r, "conta/cadastro_senha.html", dict(dados=d, erros=erros))


def _criar(c, dados, senha, confirmar):
    nome, email = dados["nome"], dados["email"]
    erros = []
    if senha != confirmar:
        erros.append("As duas senhas não são iguais.")
    partes = nome.split(" ", 1)
    u = User(username=email, email=email, first_name=partes[0][:150],
             last_name=(partes[1] if len(partes) > 1 else "")[:150])
    if senha == confirmar:
        try:
            validate_password(senha, u)
        except ValidationError as exc:
            erros += list(exc.messages)
    if erros:
        return None, erros
    try:
        with transaction.atomic():
            # O convite pode ter sido desligado enquanto a pessoa preenchia.
            if not ConviteCadastro.objects.filter(pk=c.pk, ativo=True).exists():
                return None, ["Este link de cadastro foi desligado. Peça um novo a quem te mandou."]
            u.set_password(senha)
            u.save()
            a, _ = Aluno.objects.get_or_create(usuario=u)
            a.convite = c
            a.save(update_fields=["convite"])
    except IntegrityError:
        return None, ["Essa conta já foi criada. Use Entrar ou Esqueci minha senha."]
    return u, []


# Admin (/#admin, Início) ---------------------------------------------------------------


def situacao(request=None):
    c = ativo()
    ultimo = c or ConviteCadastro.objects.order_by("-criado").first()
    url = ""
    if c and request is not None:
        url = request.build_absolute_uri(f"/cadastro/{c.token}/")
    return dict(
        ligado=bool(c),
        existe=bool(ultimo),
        url=url,
        criado=ultimo.criado.isoformat() if ultimo else None,
        neste=ultimo.cadastros.count() if ultimo else 0,
        total=Aluno.objects.filter(convite__isnull=False).count(),
    )


def _novo(por):
    return ConviteCadastro.objects.create(token=secrets.token_urlsafe(24), criado_por=por)


def acao(acao, por):
    """ligar: volta o último link (ou cria o primeiro); desligar; trocar: link novo, o antigo para."""
    with transaction.atomic():
        if acao == "ligar":
            if not ativo():
                ultimo = ConviteCadastro.objects.select_for_update().order_by("-criado").first()
                if ultimo:
                    ultimo.ativo = True
                    ultimo.save(update_fields=["ativo"])
                else:
                    _novo(por)
        elif acao == "desligar":
            ConviteCadastro.objects.filter(ativo=True).update(ativo=False)
        elif acao == "trocar":
            ConviteCadastro.objects.filter(ativo=True).update(ativo=False)
            _novo(por)
        else:
            raise ValueError(acao)
