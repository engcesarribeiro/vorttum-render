"""Quinta auditoria (30/12/2026, tarde): as 5 decisões do César ("Aplico as 5 e publica tudo junto").

V3 (teste de entrada misturado), V16 (30% da folha C de nó sem pré-requisito vêm do nível anterior), V17 (nível 6 fica
com 5 nós), V31 (provas sem dia conhecido mostram só o ano) e V34 (ficha do aluno sem o pedido da trilha, com o Método)."""

import json
from datetime import date

from django.contrib.auth.models import User
from django.test import TestCase

from .models import Caderno, Concurso, Edicao, Pedido


class FolhaCDeNoSemPreRequisito(TestCase):
    def test_c_tira_30_porcento_do_nivel_anterior(self):
        from . import fila, folhas

        por_id = fila._por_id()
        for no in ("L03", "L13", "L20", "N13"):
            self.assertFalse(por_id[no]["pre"], no)
            vs = folhas.vagas(no, "C")
            outros = [v["no"] for v in vs if v["no"] != no]
            self.assertEqual(len(outros), round(0.3 * len(vs)), no)
            self.assertTrue(all(por_id[o]["nivel"] == por_id[no]["nivel"] - 1 for o in outros), (no, outros))

    def test_nivel_1_sem_pre_requisito_continua_so_com_o_proprio_no(self):
        from . import folhas

        for no in ("N01", "N05"):
            self.assertEqual({v["no"] for v in folhas.vagas(no, "C")}, {no})

    def test_no_com_pre_requisito_continua_com_os_pre_requisitos(self):
        from . import fila, folhas

        no = next(i for i, x in fila._por_id().items() if x["pre"])
        outros = {v["no"] for v in folhas.vagas(no, "C")} - {no}
        self.assertTrue(outros and outros <= set(fila._por_id()[no]["pre"]))


class NivelSeis(TestCase):
    def test_nivel_6_fica_com_5_nos(self):
        from . import fila

        self.assertEqual(sum(1 for x in fila._por_id().values() if x["nivel"] == 6), 5)


class ProvaSoComOAno(TestCase):
    def test_sete_provas_da_ibfc_marcadas_e_ficha_com_o_ano(self):
        from . import perfil

        marcadas = Edicao.objects.filter(so_ano=True)
        self.assertEqual(marcadas.count(), 7)
        self.assertEqual(set(marcadas.values_list("banca", flat=True)), {"IBFC"})
        e = marcadas.first()
        self.assertEqual(perfil.data_da_edicao(e), str(e.data.year))
        outra = Edicao.objects.filter(so_ano=False).first()
        self.assertEqual(perfil.data_da_edicao(outra), outra.data.isoformat())

    def test_json_marca_as_mesmas_sete(self):
        from pathlib import Path

        docs = json.loads((Path(__file__).resolve().parent / "concursos.json").read_text(encoding="utf-8"))
        self.assertEqual(sum(1 for d in docs if d.get("data_so_ano")), 7)
        self.assertTrue(all(d["data"].endswith("-01-01") for d in docs if d.get("data_so_ano")))

    def test_acervo_mostra_so_o_ano(self):
        self.client.force_login(User.objects.create_superuser("adm"))
        e = Edicao.objects.filter(so_ano=True).first()
        c = Caderno.objects.filter(edicao=e).first()
        from . import perfil

        self.assertEqual(perfil.data_da_edicao(c.edicao), str(date.fromisoformat(e.data.isoformat()).year))


class FichaDoAluno(TestCase):
    def setUp(self):
        from . import fila

        self.adm = User.objects.create_superuser("adm")
        self.ana = User.objects.create_user("ana", email="ana@x.com")
        fila.escolher_alvo(self.ana, "area-bancos")
        self.client.force_login(self.adm)

    def test_ficha_traz_o_metodo_e_sem_listas_da_trilha(self):
        d = self.client.get(f"/gestao/alunos/{self.ana.pk}/").json()
        self.assertNotIn("tentativas", d)
        m = d["metodo"]
        self.assertEqual(m["dominados"], 0)
        self.assertGreater(m["total"], 0)
        self.assertIn("andamento", m)
        self.assertEqual(m["travados"], [])

    def test_aluno_sem_alvo(self):
        bia = User.objects.create_user("bia")
        self.assertIsNone(self.client.get(f"/gestao/alunos/{bia.pk}/").json()["metodo"])

    def test_copiar_pedido_saiu(self):
        p = Pedido.objects.create(aluno=self.ana, perfil=dict(prova="X", cargo="Y"))
        self.assertEqual(self.client.get(f"/gestao/pedidos/{p.pk}/prompt/").status_code, 404)
        from .admin import Pedidos

        self.assertFalse(hasattr(Pedidos, "prompt_text"))
        from django.conf import settings

        js = (settings.BASE_DIR / "dist" / "gestao.js").read_text(encoding="utf-8")
        self.assertNotIn("Copiar pedido", js)
        self.assertNotIn("Listas entregues", js)
        self.assertIn("gMetodoAluno", js)
