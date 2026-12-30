from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Manda um e-mail de teste para conferir a configuração da Brevo."

    def add_arguments(self, parser):
        parser.add_argument("destino")

    def handle(self, destino, **_):
        send_mail(
            "Teste do Vortte Concursos",
            "Se você recebeu este e-mail, o envio está funcionando.",
            settings.DEFAULT_FROM_EMAIL,
            [destino],
        )
        modo = "SMTP " + settings.EMAIL_HOST if settings.EMAIL_HOST else "só no log (EMAIL_HOST vazio)"
        self.stdout.write(self.style.SUCCESS(f"Enviado para {destino} via {modo}."))
