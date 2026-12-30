"""Aba Perfil: dados da conta, contato, foto e troca de senha."""

import io
import json
import re
from datetime import timedelta

from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.views import PasswordResetConfirmView
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from django.http import HttpResponse, JsonResponse
from django.utils import timezone
from django.views.decorators.cache import never_cache

from .legal import VERSAO
from .limites import contar, estourou
from .models import Aluno, User
from .entrada import ler_json

FOTO_MAX_BYTES = 8 * 1024 * 1024
FOTO_LADO = 512
MSG_LIMITE_SENHA = "Muitas tentativas com a senha errada. Espere 15 minutos e tente de novo."
FOTO_FORMATOS = ("JPEG", "PNG", "WEBP")
FOTO_MAX_PIXELS = 36_000_000  # 6.000 x 6.000
FOTO_MAX_LADO = 12_000
FOTOS_POR_HORA = 20


def _aluno(u):
    return Aluno.objects.get_or_create(usuario=u)[0]


def dados_conta(u):
    a = _aluno(u)
    foto = f"/perfil/foto/?v={int(a.foto_em.timestamp())}" if a.foto else ""
    return dict(
        # O que se digita para entrar: o e-mail da conta, ou o usuário de quem não tem e-mail (achado V10; o usuário
        # de quem trocou o e-mail continua o antigo e não deve aparecer como acesso).
        usuario=u.email or u.username,
        nome=u.first_name,
        sobrenome=u.last_name,
        email=u.email,
        whatsapp=a.whatsapp,
        cidade=a.cidade,
        foto=foto,
        tema=a.tema,
        desde=u.date_joined.isoformat(),
        ultimo_acesso=u.last_login.isoformat() if u.last_login else None,
        termos_pendente=a.termos_versao != VERSAO,
        termos_aceitos_em=a.termos_aceitos_em.isoformat() if a.termos_aceitos_em else None,
    )


def _erro(msg, status=400):
    return JsonResponse(dict(erro=msg), status=status)


@never_cache
@login_required
def perfil(r):
    u = r.user
    if r.method == "POST":
        try:
            d = ler_json(r.body)
        except ValueError:
            return _erro("Dados inválidos.")
        if not isinstance(d, dict):
            return _erro("Dados inválidos.")
        campos = {k: str(d.get(k, "")).strip() for k in ("nome", "sobrenome", "email", "whatsapp", "cidade")}
        if "sobrenome" not in d:
            # Perfil com um campo só de nome (auditoria de UX de 30/12, U14), como no cadastro: a primeira palavra vai
            # para o nome e o resto para o sobrenome.
            partes = " ".join(campos["nome"].split()).split(" ", 1)
            campos["nome"], campos["sobrenome"] = partes[0], (partes[1] if len(partes) > 1 else "")
        troca = campos["email"].lower() != (u.email or "").lower()
        if not campos["nome"]:
            return _erro("Informe seu nome.")
        if len(campos["nome"]) > 150 or len(campos["sobrenome"]) > 150:
            return _erro("Nome muito longo.")
        if campos["email"]:
            try:
                if len(campos["email"]) > 254:  # a coluna tem 254; mais que isso dava 500 no PostgreSQL (achado Q48)
                    raise ValidationError("longo")
                validate_email(campos["email"])
            except ValidationError:
                return _erro("Confira o e-mail.")
            # Se o e-mail já é de outra conta, a resposta é a mesma da troca normal, e só depois da senha
            # (achado Q47 da auditoria de 30/12: antes dizia "já está em outra conta" antes de pedir a senha,
            # e qualquer aluno descobria quem tem conta). O link não sai, e a confirmação também barra.
        digitos = re.sub(r"\D", "", campos["whatsapp"])
        if campos["whatsapp"] and (not 10 <= len(digitos) <= 13 or len(campos["whatsapp"]) > 20):
            return _erro("Confira o WhatsApp, com DDD.")
        if len(campos["cidade"]) > 80:
            return _erro("Cidade muito longa.")
        aviso = ""
        if troca:
            # Achado N6 da auditoria de 28/12, noite: trocar o e-mail pede a senha atual, e o e-mail novo só vale
            # depois de confirmado pelo link mandado a ele (o antigo recebe um aviso). Antes, quem pegasse a sessão
            # aberta trocava o e-mail e ficava com a conta pelo "Esqueci minha senha".
            erro = _conferir_senha(r, u, d.get("senha"))
            if erro:
                return erro
            if campos["email"]:
                if estourou("troca-email", u.pk, TROCAS_POR_HORA, timedelta(hours=1)):
                    return _erro("Muitos pedidos de troca de e-mail. Espere uma hora e tente de novo.", status=429)
                from .limites import MSG_EMAILS, contar_email, email_liberado, ip_do

                if not email_liberado(ip_do(r)):
                    return _erro(MSG_EMAILS, status=429)
                contar("troca-email", u.pk, timedelta(hours=1))
                contar_email(ip_do(r))
                if not User.objects.filter(email__iexact=campos["email"]).exclude(pk=u.pk).exists():
                    _mandar_troca(r, u, campos["email"])
                aviso = f"Mandamos um link para {campos['email']}. O e-mail da conta muda quando você confirmar por ele."
        u.first_name, u.last_name = campos["nome"], campos["sobrenome"]
        campos_user = ["first_name", "last_name"]
        if troca and not campos["email"]:  # tirar o e-mail da conta: com a senha, vale na hora
            u.email = ""
            campos_user.append("email")
        u.save(update_fields=campos_user)
        a = _aluno(u)
        a.whatsapp, a.cidade = campos["whatsapp"], campos["cidade"]
        a.save(update_fields=["whatsapp", "cidade"])
        return JsonResponse(dict(dados_conta(u), aviso=aviso))
    return JsonResponse(dados_conta(u))


TROCAS_POR_HORA = 3
SAL_EMAIL = "vortte.perfil.email"


def _conferir_senha(r, u, senha):
    """None se a senha atual confere; senão a resposta de erro (com os contadores do login, achado B4)."""
    from django.contrib.auth import authenticate

    from .limites import senha_bloqueada, senha_errada

    if senha_bloqueada(r, u.get_username()):
        return _erro(MSG_LIMITE_SENHA, status=429)
    if not isinstance(senha, str) or not senha:
        return _erro("Para trocar o e-mail, digite sua senha atual.")
    if not authenticate(r, username=u.username, password=senha):
        senha_errada(r, u.get_username())
        return _erro("Senha incorreta.")
    return None


def _mandar_troca(r, u, novo):
    from django.conf import settings
    from django.core import signing
    from django.core.mail import send_mail
    from django.template.loader import render_to_string

    from .legal import controlador

    assinado = signing.dumps(dict(u=u.pk, de=(u.email or "").lower(), para=novo), salt=SAL_EMAIL, compress=True)
    ctx = dict(nome=u.first_name or u.username, novo=novo, contato=controlador()["email"],
               link=r.build_absolute_uri(f"/perfil/email/{assinado}/"))
    for modelo, para in (("conta/email_troca_confirmar", novo), ("conta/email_troca_aviso", u.email)):
        if para:
            assunto = "Confirme o novo e-mail no Vortte Concursos" if para == novo else "Pedido de troca do e-mail no Vortte Concursos"
            send_mail(assunto, render_to_string(modelo + ".txt", ctx), settings.DEFAULT_FROM_EMAIL, [para],
                      html_message=render_to_string(modelo + ".html", ctx))


@never_cache
def confirmar_email(r, assinado):
    """O link do e-mail novo: troca o e-mail da conta, se ela ainda tem o e-mail de quando o link saiu."""
    from django.core import signing
    from django.shortcuts import render

    try:
        d = signing.loads(assinado, salt=SAL_EMAIL, max_age=24 * 3600)
        u = User.objects.filter(pk=int(d["u"])).first()
        de, para = str(d["de"]), str(d["para"])
    except (signing.BadSignature, KeyError, TypeError, ValueError):
        u = None
    erro = ""
    if not u:
        erro = "O link venceu ou não é válido. Peça a troca de novo no seu Perfil."
    elif (u.email or "").lower() != de:
        erro = "O e-mail da conta mudou depois deste pedido. Peça a troca de novo no seu Perfil."
    elif User.objects.filter(email__iexact=para).exclude(pk=u.pk).exists():
        erro = "Este e-mail já está em outra conta."
    else:
        u.email = para
        u.save(update_fields=["email"])
    return render(r, "conta/email_trocado.html", dict(ok=not erro, erro=erro, email=para if not erro else ""),
                  status=400 if erro else 200)


@never_cache
@login_required
def foto(r):
    a = _aluno(r.user)
    if r.method == "GET":
        if not a.foto:
            return HttpResponse(status=404)
        resp = HttpResponse(bytes(a.foto), content_type="image/jpeg")
        resp["Cache-Control"] = "private, max-age=31536000, immutable"
        return resp
    if r.method == "DELETE":
        a.foto, a.foto_em = None, None
        a.save(update_fields=["foto", "foto_em"])
        return JsonResponse(dados_conta(r.user))
    if r.method != "POST":
        return HttpResponse(status=405)
    if estourou("foto", r.user.pk, FOTOS_POR_HORA, timedelta(hours=1)):
        return _erro("Muitas fotos em pouco tempo. Espere uma hora e tente de novo.", status=429)
    contar("foto", r.user.pk, timedelta(hours=1))
    arquivo = r.FILES.get("foto")
    if not arquivo:
        return _erro("Escolha uma imagem.")
    if arquivo.size > FOTO_MAX_BYTES:
        return _erro("A imagem passa de 8 MB. Escolha uma menor.")
    try:
        from PIL import Image, ImageOps

        # Só os formatos que a tela aceita: o Pillow reconhece o arquivo pelo conteúdo, não pelo nome,
        # e sem `formats` um arquivo disfarçado chegaria a decodificadores raros (achado B9).
        im = Image.open(arquivo, formats=FOTO_FORMATOS)
        # Achado N7 da auditoria de 28/12, noite: o tamanho em pixels vem do cabeçalho, antes de abrir a imagem.
        # Um PNG de uma cor só com 13 mil x 13 mil pixels tem 190 KB e ocupava 1 GB de memória ao abrir.
        if im.width * im.height > FOTO_MAX_PIXELS or max(im.size) > FOTO_MAX_LADO:
            return _erro("Essa imagem é grande demais. Use uma foto de até 6.000 pixels de lado.")
        if im.format == "JPEG":
            im.draft("RGB", (FOTO_LADO * 2, FOTO_LADO * 2))  # o JPEG já abre reduzido
        im.load()
        im = ImageOps.exif_transpose(im).convert("RGB")
    except Exception:
        return _erro("Não consegui abrir essa imagem. Use JPG, PNG ou WEBP.")
    lado = min(im.size)
    x, y = (im.width - lado) // 2, (im.height - lado) // 2
    im = im.crop((x, y, x + lado, y + lado))
    if lado > FOTO_LADO:
        im = im.resize((FOTO_LADO, FOTO_LADO), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=85, optimize=True)
    a.foto, a.foto_em = buf.getvalue(), timezone.now()
    a.save(update_fields=["foto", "foto_em"])
    return JsonResponse(dados_conta(r.user))


@never_cache
@login_required
def senha(r):
    if r.method != "POST":
        return HttpResponse(status=405)
    try:
        d = ler_json(r.body)
    except ValueError:
        return _erro("Dados inválidos.")
    if not isinstance(d, dict):  # achado B14: corpo [] dava erro 500
        return _erro("Dados inválidos.")
    d = {k: v if isinstance(v, str) else "" for k, v in d.items()}
    from .limites import senha_bloqueada, senha_errada

    if senha_bloqueada(r, r.user.get_username()):
        return _erro(MSG_LIMITE_SENHA, status=429)
    form = PasswordChangeForm(
        r.user,
        dict(old_password=d.get("atual", ""), new_password1=d.get("nova", ""), new_password2=d.get("confirmar", "")),
    )
    if not form.is_valid():
        if "old_password" in form.errors:
            senha_errada(r, r.user.get_username())
        msgs = [m for erros in form.errors.values() for m in erros]
        return _erro(" ".join(msgs) or "Não deu para trocar a senha.")
    form.save()
    update_session_auth_hash(r, form.user)
    from .aluno_teste import apagar_voltas

    apagar_voltas(form.user, exceto=r.session.session_key)  # achado V8
    return JsonResponse(dict(ok=True))


class RedefinirSenha(PasswordResetConfirmView):
    """Nova senha pelo link do e-mail: apaga também as sessões do aluno de teste que voltariam para esta conta
    (achado V8 da quinta auditoria). As outras sessões da conta já caem com a troca do hash da senha."""

    def form_valid(self, form):
        resp = super().form_valid(form)
        from .aluno_teste import apagar_voltas

        apagar_voltas(form.user)
        return resp


@never_cache
@login_required
def sair_dos_outros(r):
    """Sair dos outros aparelhos (auditoria de UX de 30/12, U6): o login dura 90 dias e se renova com o uso, então o
    aluno precisa de um jeito de derrubar o de um celular perdido ou de um computador emprestado. Fica a sessão deste
    aparelho."""
    if r.method != "POST":
        return HttpResponse(status=405)
    from django.contrib.sessions.models import Session

    from .aluno_teste import SESSAO

    alvo, atual, n = str(r.user.pk), r.session.session_key, 0
    for sess in Session.objects.exclude(session_key=atual).iterator():
        try:
            d = sess.get_decoded()
            # Também a sessão do aluno de teste aberta por esta conta, que voltaria para ela (achado V8).
            if d.get("_auth_user_id") == alvo or str(d.get(SESSAO)) == alvo:
                sess.delete()
                n += 1
        except Exception:  # noqa: BLE001 — sessão estragada não impede as outras
            continue
    return JsonResponse(dict(ok=True, saiu=n))
