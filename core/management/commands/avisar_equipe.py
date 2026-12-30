"""Manda um aviso curto para a equipe, no mesmo endereço dos alertas de erro (core/alertas.destino).

Usado por scripts do servidor que não são o app, como a cópia diária do banco para o Google Drive
(deploy/backup-drive.sh), para avisar quando algo falha. Sai com erro se o e-mail não sair, para o
script registrar no journal que nem o aviso foi.
"""

from django.core.mail import send_mail
from django.core.management.base import BaseCommand

from core import alertas


class Command(BaseCommand):
    help = "Manda um aviso curto para a equipe (mesmo endereço dos alertas de erro)."

    def add_arguments(self, parser):
        parser.add_argument("assunto")
        parser.add_argument("texto")

    def handle(self, assunto, texto, **_):
        # O texto vem do próprio servidor (sem dados de aluno): só corta o tamanho.
        assunto = " ".join(str(assunto).split())[:140]
        texto = str(texto)[:4000]
        send_mail(f"[Vortte] {assunto}", texto, None, [alertas.destino()], fail_silently=False)
        self.stdout.write(f"Aviso mandado para a equipe: {assunto}")
