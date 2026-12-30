"""Quinta auditoria (30/12/2026), grupo E: V27 (exclusões voltam numa restauração), V28 (cópia de antes do restaurar
sem prazo), V29 (frase da política sobre o aparelho), V30 (Acervo com uma consulta por prova) e V35 (sobras da régua,
da trilha e do SQLite na documentação)."""

import datetime
import io
import json

import subprocess
import tempfile
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import User
from django.contrib.sessions.models import Session
from django.core.management import call_command
from django.db import connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from . import legal
from .models import Aluno, Caderno, ContaExcluida, Referencia

RAIZ = Path(settings.BASE_DIR)


def _aluno(nome, senha="senha-boa-123", **extra):
    u = User.objects.create_user(nome, f"{nome}@exemplo.com", senha, **extra)
    Aluno.objects.create(usuario=u)
    return u


def _excluir(client, u, senha="senha-boa-123"):
    client.force_login(u)
    return client.post("/perfil/excluir/", json.dumps(dict(confirmacao="EXCLUIR", senha=senha)),
                       content_type="application/json")


@override_settings(EXIGIR_ACEITE=False)
class V27ExclusoesSobrevivemARestauracao(TestCase):
    def test_excluir_grava_so_id_hash_e_data(self):
        u = _aluno("bia")
        pk = u.pk
        self.assertEqual(_excluir(self.client, u).status_code, 200)
        self.assertFalse(User.objects.filter(pk=pk).exists())
        e = ContaExcluida.objects.get()
        self.assertEqual(e.conta_id, pk)
        self.assertEqual(e.email_hash, legal.hash_email("BIA@exemplo.com "))  # normalizado
        self.assertEqual(len(e.email_hash), 64)
        self.assertNotIn("bia", e.email_hash)
        self.assertLess(abs((timezone.now() - e.excluida_em).total_seconds()), 60)
        # sem ligação com a conta: nenhum campo aponta para o usuário
        self.assertEqual({f.name for f in ContaExcluida._meta.get_fields()}, {"id", "conta_id", "email_hash", "excluida_em"})

    def test_hash_usa_o_sal_do_servidor(self):
        self.assertNotEqual(legal.hash_email("a@a.com", "sal-1"), legal.hash_email("a@a.com", "sal-2"))
        import hashlib

        self.assertNotEqual(legal.hash_email("a@a.com"), hashlib.sha256(b"a@a.com").hexdigest())
        self.assertEqual(legal.hash_email(""), "")

    def _restaurar_copia(self, u, senha="senha-boa-123"):
        """Simula a cópia de antes da exclusão: guarda a conta, exclui e põe a conta de volta com o mesmo id."""
        dados = dict(pk=u.pk, username=u.username, email=u.email, date_joined=u.date_joined, password=u.password)
        self.assertEqual(_excluir(self.client, u, senha).status_code, 200)
        self.client.logout()
        lista = io.StringIO()
        call_command("reaplicar_exclusoes", "--exportar", stdout=lista)
        # a cópia restaurada não tem as exclusões feitas depois dela
        ContaExcluida.objects.all().delete()
        volta = User.objects.create(**dados)
        Aluno.objects.create(usuario=volta)
        return volta, lista.getvalue()

    def test_reaplicar_apaga_de_novo_a_conta_que_voltou_com_a_copia(self):
        u = _aluno("caio")
        outro = _aluno("duda")
        volta, lista = self._restaurar_copia(u)
        self.assertTrue(User.objects.filter(pk=volta.pk).exists())
        arq = Path(tempfile.mkdtemp()) / "exclusoes.json"
        arq.write_text(lista, encoding="utf-8")
        saida = io.StringIO()
        call_command("reaplicar_exclusoes", "--de", str(arq), stdout=saida)
        self.assertIn("1 conta(s) excluída(s) apagada(s) de novo", saida.getvalue())
        self.assertFalse(User.objects.filter(pk=volta.pk).exists())
        self.assertFalse(Aluno.objects.filter(usuario_id=volta.pk).exists())
        self.assertTrue(User.objects.filter(pk=outro.pk).exists())
        # a lista de antes da restauração fica no banco restaurado (vale para uma próxima restauração)
        self.assertEqual(ContaExcluida.objects.filter(conta_id=volta.pk).count(), 1)
        # rodar de novo não duplica nem apaga mais nada
        call_command("reaplicar_exclusoes", "--de", str(arq), stdout=io.StringIO())
        self.assertEqual(ContaExcluida.objects.count(), 1)
        self.assertTrue(User.objects.filter(pk=outro.pk).exists())

    def test_reaplicar_pela_entrada_padrao(self):
        u = _aluno("eva")
        volta, lista = self._restaurar_copia(u)
        import sys
        from unittest import mock

        with mock.patch.object(sys, "stdin", io.StringIO(lista)):
            call_command("reaplicar_exclusoes", "--de", "-", stdout=io.StringIO())
        self.assertFalse(User.objects.filter(pk=volta.pk).exists())

    def test_conta_nova_que_reusou_o_id_ou_o_email_fica(self):
        u = _aluno("fabi")
        pk, email = u.pk, u.email
        self.assertEqual(_excluir(self.client, u).status_code, 200)
        self.client.logout()
        # depois da exclusão, alguém cria conta com o mesmo e-mail e outra conta pega o id antigo
        mesmo_email = User.objects.create_user("fabi2", email, "x")
        mesmo_id = User.objects.create_user("gil", "gil@exemplo.com", "x")
        User.objects.filter(pk=mesmo_id.pk).update(id=pk)
        call_command("reaplicar_exclusoes", stdout=io.StringIO())
        self.assertTrue(User.objects.filter(pk=mesmo_email.pk).exists())
        self.assertTrue(User.objects.filter(pk=pk, username="gil").exists())

    def test_reaplicar_acha_pelo_email_quando_o_id_mudou(self):
        u = _aluno("hugo")
        dados = dict(username=u.username, email=u.email, date_joined=u.date_joined)
        self.assertEqual(_excluir(self.client, u).status_code, 200)
        self.client.logout()
        volta = User.objects.create(**dados)  # mesma conta, id diferente
        call_command("reaplicar_exclusoes", stdout=io.StringIO())
        self.assertFalse(User.objects.filter(pk=volta.pk).exists())

    def test_equipe_nunca_e_apagada(self):
        adm = User.objects.create_superuser("adm", "adm@exemplo.com", "x")
        ContaExcluida.objects.create(conta_id=adm.pk, email_hash=legal.hash_email(adm.email),
                                     excluida_em=timezone.now())
        call_command("reaplicar_exclusoes", stdout=io.StringIO())
        self.assertTrue(User.objects.filter(pk=adm.pk).exists())

    def test_simular_nao_apaga(self):
        u = _aluno("ines")
        volta, lista = self._restaurar_copia(u)
        arq = Path(tempfile.mkdtemp()) / "l.json"
        arq.write_text(lista, encoding="utf-8")
        saida = io.StringIO()
        call_command("reaplicar_exclusoes", "--de", str(arq), "--simular", stdout=saida)
        self.assertIn("1 conta(s)", saida.getvalue())
        self.assertTrue(User.objects.filter(pk=volta.pk).exists())

    def test_reaplicar_apaga_as_sessoes_da_conta_que_voltou(self):
        u = _aluno("joao")
        volta, lista = self._restaurar_copia(u)
        self.client.force_login(volta)
        self.assertEqual(Session.objects.count(), 1)
        ContaExcluida.objects.create(**{**json.loads(lista)[0], "excluida_em": timezone.now()})
        call_command("reaplicar_exclusoes", stdout=io.StringIO())
        self.assertEqual(Session.objects.count(), 0)

    def test_lista_estranha_e_recusada(self):
        arq = Path(tempfile.mkdtemp()) / "l.json"
        from django.core.management.base import CommandError

        for texto in ('{"a": 1}', '[{"conta_id": "1", "excluida_em": "2026-12-30T10:00:00+00:00"}]', "não é json"):
            arq.write_text(texto, encoding="utf-8")
            with self.assertRaises(CommandError):
                call_command("reaplicar_exclusoes", "--de", str(arq), stdout=io.StringIO())

    def test_faxina_pelo_prazo_das_copias(self):
        agora = timezone.now()
        velha = ContaExcluida.objects.create(conta_id=1, email_hash="", excluida_em=agora - datetime.timedelta(days=397))
        nova = ContaExcluida.objects.create(conta_id=2, email_hash="", excluida_em=agora - datetime.timedelta(days=390))
        self.assertGreaterEqual(legal.PRAZO_EXCLUSOES, datetime.timedelta(days=395))  # 13 meses
        self.assertEqual(legal.faxina_exclusoes(), 1)
        self.assertFalse(ContaExcluida.objects.filter(pk=velha.pk).exists())
        self.assertTrue(ContaExcluida.objects.filter(pk=nova.pk).exists())

    def test_faxina_roda_no_worker_e_na_exclusao(self):
        from core.management.commands.worker import Command

        ContaExcluida.objects.create(conta_id=1, email_hash="", excluida_em=timezone.now() - datetime.timedelta(days=500))
        Command().faxina_diaria()
        self.assertEqual(ContaExcluida.objects.count(), 0)
        ContaExcluida.objects.create(conta_id=999999, email_hash="", excluida_em=timezone.now() - datetime.timedelta(days=500))
        self.assertEqual(_excluir(self.client, _aluno("lia")).status_code, 200)
        self.assertFalse(ContaExcluida.objects.filter(conta_id=999999).exists())
        self.assertEqual(ContaExcluida.objects.count(), 1)

    def test_restaurar_do_script_roda_o_reaplicar_depois_do_migrate(self):
        s = (RAIZ / "deploy/backup-drive.sh").read_text(encoding="utf-8")
        corpo = s[s.index("\nrestaurar() {"):s.index("\nreaplicar_exclusoes() {")]
        exportar = corpo.index("reaplicar_exclusoes --exportar")
        self.assertLess(exportar, corpo.index("pg_dump -Fc"))  # lista lida do banco de antes
        self.assertLess(corpo.index("app_manage migrate"), corpo.index("reaplicar_exclusoes --de -"))
        self.assertNotIn("apague de novo as que foram excluídas", s)
        doc = (RAIZ / "deploy/BACKUP-E-LOGS.md").read_text(encoding="utf-8")
        self.assertIn("reaplicar_exclusoes", doc)
        self.assertNotIn("voltam com ela: apague de novo", doc)

    def test_politica_continua_prometendo_e_cita_o_registro_minimo(self):
        r = self.client.get("/privacidade/")
        texto = r.content.decode()
        self.assertIn("as contas excluídas depois dela são apagadas de novo", texto)
        self.assertIn("número da conta", texto)


class V28CopiaDeAntesDoRestaurarTemPrazo(TestCase):
    def test_script_e_documento(self):
        s = (RAIZ / "deploy/backup-drive.sh").read_text(encoding="utf-8")
        self.assertRegex(s, r'ANTES_DIAS="\$\{ANTES_DIAS:-7\}"')
        faxina = s[s.index("faxina_antes() {"):]
        self.assertIn("antes-de-restaurar-*.dump", faxina[:600])
        copiar = s[s.index("\ncopiar() {"):s.index("\nconfigurar() {")]
        self.assertIn("faxina_antes", copiar)
        doc = (RAIZ / "deploy/BACKUP-E-LOGS.md").read_text(encoding="utf-8")
        self.assertIn("7 dias", doc)

    def test_faxina_apaga_so_o_que_passou_de_7_dias(self):
        """Roda a função faxina_antes do script de verdade, numa pasta temporária."""
        pasta = Path(tempfile.mkdtemp())
        velho = pasta / "antes-de-restaurar-2026-12-01_000000.dump"
        novo = pasta / "antes-de-restaurar-2026-12-29_000000.dump"
        lista = pasta / "exclusoes-2026-12-01_000000.json"
        copia = pasta / "vortte-concursos-2026-12-01_000000.dump"
        for f in (velho, novo, lista, copia):
            f.write_text("x")
        subprocess.run(["touch", "-d", "8 days ago", str(velho), str(lista), str(copia)], check=True)
        subprocess.run(["touch", "-d", "6 days ago", str(novo)], check=True)
        texto = (RAIZ / "deploy/backup-drive.sh").read_text(encoding="utf-8")
        log = next(x for x in texto.splitlines() if x.startswith("log() {"))
        ini = texto.index("faxina_antes() {")
        funcoes = log + "\n" + texto[ini:texto.index("\n}\n", ini) + 2]
        r = subprocess.run(["bash", "-c", f'set -Eeuo pipefail\nTRABALHO="{pasta}"\nANTES_DIAS=7\n{funcoes}\nfaxina_antes'],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(velho.exists())
        self.assertFalse(lista.exists())
        self.assertTrue(novo.exists())
        self.assertTrue(copia.exists())  # a faxina da cópia diária é outra (60 min), não mexe aqui


@override_settings(EXIGIR_ACEITE=False)
class V29PoliticaSobreOAparelho(TestCase):
    def test_frase_dos_outros_aparelhos(self):
        texto = self.client.get("/privacidade/").content.decode()
        self.assertNotIn("Tudo isso é apagado quando você sai da conta ou exclui a conta;", texto)
        self.assertIn("Neste aparelho, tudo isso é apagado quando você sai da conta ou exclui a conta", texto)
        self.assertIn("Nos outros aparelhos em que você entrou, o que ficou guardado continua no navegador", texto)
        from . import legal as lg

        self.assertEqual(lg.VERSAO, "2026-12-30.2")  # só esclarece: sem pedir o aceite de novo


@override_settings(EXIGIR_ACEITE=False)
class V30AcervoSemConsultaPorProva(TestCase):
    URL = "/acervo/?banco=Todas+as+provas&recorte=Hist%C3%B3ricas"

    def setUp(self):
        self.adm = User.objects.create_superuser("adm", "a@a.com", "x")
        self.client.force_login(self.adm)

    def _medir(self, url=None):
        with CaptureQueriesContext(connection) as c:
            r = self.client.get(url or self.URL)
        self.assertEqual(r.status_code, 200)
        return len(c), r.json()

    def test_numero_de_consultas_nao_cresce_com_os_cadernos(self):
        self._medir()  # aquece caches
        n1, d1 = self._medir()
        cadernos = Caderno.objects.filter(referencia__isnull=False).distinct().count()
        self.assertGreater(cadernos, 50)
        self.assertLess(n1, 30)
        # mais uma prova no banco: mesma quantidade de consultas
        ref = Referencia.objects.select_related("caderno").first()
        c = ref.caderno
        c.pk, c.codigo = None, "Novo caderno"
        c.save()
        Referencia.objects.filter(pk=ref.pk).update(caderno=c)
        n2, d2 = self._medir()
        self.assertEqual(len(d2["filters"]["recorte"]), len(d1["filters"]["recorte"]) + 1)
        self.assertEqual(n2, n1)
        with self.assertNumQueries(n1):
            self.client.get(self.URL)

    def test_contagens_iguais_as_do_filtro_de_verdade(self):
        """Cada número do Acervo bate com o total que a lista daria com aquele filtro."""
        from urllib.parse import quote

        for banco in ("Todas as provas", "Banco do Brasil"):
            _, base = self._medir(f"/acervo/?banco={quote(banco)}")
            cont = base["contagens"]["recorte"]
            self.assertEqual(cont[""], base["total"])
            for r in base["filters"]["recorte"]:
                _, d = self._medir(f"/acervo/?banco={quote(banco)}&recorte={quote(r)}")
                self.assertEqual(cont[r], d["total"], (banco, r))
        # com busca e recorte valendo: a contagem do recorte ignora a própria escolha e usa a busca
        _, d = self._medir("/acervo/?banco=Todas+as+provas&recorte=Anuladas&q=juros")
        for r in ("Históricas", "Anuladas", "Com figura"):
            _, so = self._medir(f"/acervo/?banco=Todas+as+provas&recorte={quote(r)}&q=juros")
            self.assertEqual(d["contagens"]["recorte"][r], so["total"], r)
        self.assertEqual(d["contagens"]["recorte"][""], self._medir("/acervo/?banco=Todas+as+provas&q=juros")[1]["total"])


class V35SemSobrasDaReguaTrilhaESqlite(TestCase):
    def test_documentacao(self):
        projeto = (RAIZ / "PROJETO.md").read_text(encoding="utf-8")
        topo = projeto[:projeto.index("## Decisões")]
        self.assertNotIn("classificadas por dificuldade", topo)
        self.assertNotIn("filtro por nível usa o nível guardado", topo)
        self.assertNotIn("Banco: SQLite", topo)
        self.assertNotIn("SQLite hoje", topo)
        self.assertIn("PostgreSQL", topo[:topo.index("## Stack")])
        readme = (RAIZ / "README.md").read_text(encoding="utf-8")
        self.assertNotIn("Nginx e SQLite para o piloto", readme)
        self.assertNotIn("banco em `/var/lib/apps/vortte-concursos/`", readme)
        for arq in ("deploy/vortte-worker.service", ".github/workflows/deploy.yml"):
            self.assertNotIn("trilha", (RAIZ / arq).read_text(encoding="utf-8"), arq)
