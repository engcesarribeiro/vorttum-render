"""Apaga de novo as contas excluídas que voltaram com uma cópia restaurada do banco (achado V27 da auditoria de 30/12).

O `vortte-backup-drive restaurar` (deploy/backup-drive.sh) roda, antes de trocar o banco,
    manage.py reaplicar_exclusoes --exportar > lista.json
e, depois do migrate na cópia restaurada,
    manage.py reaplicar_exclusoes --de lista.json
que junta a lista de antes da restauração com a da cópia e apaga as contas que estão nela.
Sem opção, só apaga (com a lista que está no banco). Também faz a faxina das exclusões mais velhas que o prazo.
"""

import json
import sys

from django.core.management.base import BaseCommand, CommandError
from django.utils.dateparse import parse_datetime


class Command(BaseCommand):
    help = "Apaga de novo as contas excluídas que voltaram com uma cópia restaurada do banco."

    def add_arguments(self, parser):
        parser.add_argument("--exportar", action="store_true", help="Só escreve a lista de exclusões em JSON na saída.")
        parser.add_argument("--de", metavar="ARQUIVO", help="Junta a lista deste arquivo (- = entrada padrão) antes de apagar.")
        parser.add_argument("--simular", action="store_true", help="Mostra quantas contas seriam apagadas, sem apagar.")

    def handle(self, *args, **o):
        from core.legal import apagar_conta, contas_a_reapagar, faxina_exclusoes
        from core.models import ContaExcluida

        if o["exportar"]:
            lista = [dict(conta_id=e.conta_id, email_hash=e.email_hash, excluida_em=e.excluida_em.isoformat())
                     for e in ContaExcluida.objects.all()]
            self.stdout.write(json.dumps(lista))
            return
        if o["de"]:
            try:
                texto = sys.stdin.read() if o["de"] == "-" else open(o["de"], encoding="utf-8").read()
                lista = json.loads(texto or "[]")
            except (OSError, ValueError) as exc:
                raise CommandError(f"não consegui ler a lista de exclusões: {exc}")
            if not isinstance(lista, list):
                raise CommandError("a lista de exclusões não é uma lista.")
            novas = 0
            for x in lista:
                quando = parse_datetime(str(x.get("excluida_em", ""))) if isinstance(x, dict) else None
                cid = x.get("conta_id") if isinstance(x, dict) else None
                if quando is None or not isinstance(cid, int) or cid < 0:
                    raise CommandError(f"item estranho na lista de exclusões: {x!r}")
                h = str(x.get("email_hash") or "")[:64]
                _, criada = ContaExcluida.objects.get_or_create(conta_id=cid, email_hash=h, excluida_em=quando)
                novas += criada
            self.stdout.write(f"lista de exclusões: {len(lista)} no arquivo, {novas} novas no banco")
        faxina_exclusoes()
        contas = contas_a_reapagar()
        if o["simular"]:
            self.stdout.write(f"{len(contas)} conta(s) excluída(s) voltaram com a cópia (nada apagado)")
            return
        for u in contas:
            apagar_conta(u)
        self.stdout.write(f"{len(contas)} conta(s) excluída(s) apagada(s) de novo")
