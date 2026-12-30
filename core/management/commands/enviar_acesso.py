from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError

from core.mensagens import enviar_link_senha


class Command(BaseCommand):
    help = "Manda o e-mail de acesso (criar senha) para um aluno. Aceita usuário ou e-mail."

    def add_arguments(self, parser):
        parser.add_argument("usuario")

    def handle(self, usuario, **_):
        u = User.objects.filter(username=usuario).first() or User.objects.filter(email__iexact=usuario).first()
        if not u:
            raise CommandError("Usuário não encontrado.")
        try:
            enviar_link_senha(u, novo=not u.has_usable_password())
        except ValueError as e:
            raise CommandError(str(e))
        self.stdout.write(self.style.SUCCESS(f"Link enviado para {u.email}."))
