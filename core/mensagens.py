"""E-mails do Vortte (enviados pela Brevo via SMTP, configurado no settings)."""
import os

from django.conf import settings
from django.contrib.auth.forms import PasswordResetForm
from django.contrib.auth.tokens import default_token_generator
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

DOMINIO = os.getenv("SITE_DOMINIO", "concursos.vortte.com.br")
PASTA = "conta/password_reset_"


class FormNovaSenha(PasswordResetForm):
    """Igual ao do Django, mas manda o link também para conta sem senha definida
    (aluno criado pela compra, que ainda não escolheu a senha)."""

    def get_users(self, email):
        from django.contrib.auth import get_user_model

        return get_user_model()._default_manager.filter(
            email__iexact=email, is_active=True
        )


def enviar_link_senha(user, novo=False, dominio=None):
    """Envia o link para criar senha. novo=True é o e-mail de boas-vindas."""
    if not user.email:
        raise ValueError("Usuário sem e-mail cadastrado.")
    contexto = {
        "email": user.email,
        "domain": dominio or DOMINIO,
        "site_name": "Vortte Concursos",
        "uid": urlsafe_base64_encode(force_bytes(user.pk)),
        "user": user,
        "token": default_token_generator.make_token(user),
        "protocol": "https",
        "novo": novo,
    }
    FormNovaSenha().send_mail(
        PASTA + "subject.txt",
        PASTA + "email.txt",
        contexto,
        settings.DEFAULT_FROM_EMAIL,
        user.email,
        html_email_template_name=PASTA + "email.html",
    )
