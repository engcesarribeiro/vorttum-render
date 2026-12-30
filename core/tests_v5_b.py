"""Quinta auditoria (30/12), grupo B: custo das chamadas que caem (V5), quedas da mesma folha (V6), prazos da fila no
"Tentar de novo" (V7), treino excluído enquanto gera (V19) e sobras da régua e do "Gerar lote" (V32). Tudo com IA
falsa, sem rede."""

import json
import os
from datetime import timedelta
from types import SimpleNamespace
from unittest import mock

from django.conf import settings
from django.contrib.auth.models import User
from django.db import transaction
from django.test import TestCase
from django.utils import timezone

from .models import Alternativa, EtiquetasNo, FolhaGerada, Questao, TreinoLivre

settings.EXIGIR_ACEITE = False
ENV_IA = dict(OPENAI_API_KEY="k", OPENAI_BASE_URL="https://openrouter.example/api/v1", IA_CONFERIR="0")


def _timeout():
    import httpx
    import openai

    return openai.APITimeoutError(request=httpx.Request("POST", "https://openrouter.example/api/v1/chat/completions"))


def _cliente(contador, erro):
    class Completions:
        def create(self, **kw):
            contador.append(kw)
            raise erro()

    return mock.Mock(return_value=SimpleNamespace(chat=SimpleNamespace(completions=Completions())))


def _material(prompt, extra=None):
    vagas = json.loads(prompt.rsplit("Vagas: ", 1)[1])
    qs = []
    for v in vagas:
        q = {"posicao": v["posicao"], "no": v["no"], "conteudo": "c", "enunciado": f"Questão {v['posicao']} de {v['no']}",
             "opcoes": ["1", "2", "3", "4", "5"], "correta": 0, "etiquetas": [None, "S", "S", "S", "S"],
             "resolucao": "r", "mecanismos": ["m"], "dimensoes": ["d"], "figura": None}
        q.update(extra or {})
        qs.append(q)
    return {"teoria": "t", "questoes": qs}


class V5_ChamadaQueCaiEntraNoGasto(TestCase):
    def test_tempo_esgotado_soma_custo_estimado_no_dia_no_aluno_e_no_teste(self):
        from . import gasto, ia

        ana = User.objects.create_user("ana")
        feitas = []
        with mock.patch.dict(os.environ, dict(ENV_IA, OPENAI_MAX_TOKENS="32000", IA_PRECO_ENTRADA="1", IA_PRECO_SAIDA="4",
                                              IA_TETO_DIARIO_USD="50")), \
                mock.patch("openai.OpenAI", _cliente(feitas, _timeout)), mock.patch("time.sleep"):
            with gasto.medir() as m, gasto.por_aluno(ana):
                with self.assertRaises(ia.FalhaPassageira):
                    ia.gerar_material("x" * 3000)
        self.assertEqual(len(feitas), 3)
        h = gasto.hoje()
        self.assertEqual((h["chamadas"], h["estimadas"]), (3, 3))
        # por cima: a saída inteira permitida (32 000 tokens a US$ 4 por milhão) mais a entrada (3000 caracteres / 3)
        por_chamada = (1001 * 1 + 32000 * 4) / 1_000_000
        self.assertAlmostEqual(h["custo"], 3 * por_chamada, places=6)
        self.assertAlmostEqual(h["custo_estimado"], h["custo"], places=6)
        self.assertAlmostEqual(gasto.do_aluno(ana), 3 * por_chamada, places=6)
        self.assertEqual((m["chamadas"], m["estimadas"]), (3, 3))
        self.assertAlmostEqual(m["custo"], 3 * por_chamada, places=6)

    def test_queda_antes_de_enviar_ou_resposta_de_erro_nao_conta(self):
        import httpx
        import openai

        from . import gasto, ia

        req = httpx.Request("POST", "https://openrouter.example/api/v1/chat/completions")

        def nao_conectou():
            try:
                raise httpx.ConnectError("recusada")
            except httpx.ConnectError as causa:
                e = openai.APIConnectionError(request=req)
                e.__cause__ = causa
                return e

        def erro_500():
            return openai.InternalServerError("fora", response=httpx.Response(500, request=req), body=None)

        for erro in (nao_conectou, erro_500):
            with mock.patch.dict(os.environ, ENV_IA), mock.patch("openai.OpenAI", _cliente([], erro)), \
                    mock.patch("time.sleep"):
                with self.assertRaises(ia.FalhaPassageira):
                    ia.gerar_material("pedido")
        self.assertEqual(gasto.hoje()["chamadas"], 0)

    def test_conversa_conta_a_vez_na_queda_e_para_no_limite(self):
        from . import conversa, gasto

        ana = User.objects.create_user("ana")
        q = Questao.objects.create(conteudo="x", enunciado="Quanto é 2+2?", resolucao="4")
        Alternativa.objects.create(questao=q, ordem=0, texto="4", correta=True)
        Alternativa.objects.create(questao=q, ordem=1, texto="5", correta=False)
        feitas = []
        with mock.patch.dict(os.environ, dict(ENV_IA, IA_CONVERSA_LIMITE_DIA="5", IA_TETO_DIARIO_USD="50",
                                              IA_TETO_ALUNO_USD="10")), \
                mock.patch("openai.OpenAI", _cliente(feitas, _timeout)):
            status = [conversa.responder(ana, q, "Explique a conta com todos os detalhes")[1] for _ in range(8)]
        self.assertEqual(status, [503] * 5 + [429] * 3)  # a 6ª já para no limite do dia
        self.assertEqual(len(feitas), 5)
        self.assertEqual(conversa.usadas_hoje(ana), 5)
        self.assertEqual(gasto.hoje()["estimadas"], 5)
        self.assertGreater(gasto.do_aluno(ana), 0)


class V6_QuedasDaMesmaFolha(TestCase):
    def setUp(self):
        for i in ("G01", "N02"):
            EtiquetasNo.objects.create(no=i, etiquetas=[dict(codigo=f"{i}-a", descricao="a"), dict(codigo=f"{i}-b", descricao="b")])
        self.ana = User.objects.create_user("ana")
        self.chamadas = dict(ok=0, queda=0)
        self.cai = True

    def falso(self, prompt, **kw):
        from . import gasto, ia

        vagas = json.loads(prompt.rsplit("Vagas: ", 1)[1])
        if vagas[0]["posicao"] > 24 and self.cai:  # 3º pedaço da folha C do G01 (33 questões)
            self.chamadas["queda"] += 1
            e = ia.OpenAIGenerationError("Falha na chamada da OpenAI: Request timed out.")
            e.__cause__ = _timeout()
            raise e
        self.chamadas["ok"] += 1
        gasto.registrar(SimpleNamespace(cost=0.05, prompt_tokens=1000, completion_tokens=1000))
        d = _material(prompt)
        kw["validador"](d)
        return d

    def volta(self, forcar=False):
        from . import folhas

        f = folhas.garantir("G01", "C", por=self.ana, forcar=forcar)
        if f.situacao == "pendente":
            f = folhas.passo()
        return f

    def passar(self, **kw):
        FolhaGerada.objects.filter(situacao="erro").update(atualizada=timezone.now() - timedelta(**kw))

    def test_limite_proprio_e_continua_de_onde_parou(self):
        from . import folhas

        with mock.patch("core.ia._gerar_material", side_effect=self.falso), mock.patch("time.sleep"):
            for _ in range(folhas.QUEDAS_ESPERA):
                f = self.volta()
                self.assertTrue(f.erro.startswith(folhas.PREFIXO_QUEDA))
                self.passar(minutes=11)
            # os 2 pedaços prontos saíram uma vez só: as folhas seguintes continuaram do 3º
            self.assertEqual(self.chamadas["ok"], 2)
            self.assertEqual(self.chamadas["queda"], 3 * folhas.QUEDAS_ESPERA)
            # 3 quedas em 24 h: espera de 1 h, nem o "Tentar de novo" passa
            self.assertEqual(self.volta(forcar=True).situacao, "erro")
            self.assertEqual(FolhaGerada.objects.filter(no="G01", tipo="C").count(), folhas.QUEDAS_ESPERA)
            for _ in range(folhas.QUEDAS_POR_DIA - folhas.QUEDAS_ESPERA):
                self.passar(minutes=61)
                f = self.volta()
                self.assertTrue(f.erro.startswith(folhas.PREFIXO_QUEDA))
            # 6 quedas: só no dia seguinte
            self.passar(hours=2)
            self.assertEqual(self.volta(forcar=True).situacao, "erro")
            self.assertEqual(FolhaGerada.objects.filter(no="G01", tipo="C").count(), folhas.QUEDAS_POR_DIA)
            self.assertEqual(self.chamadas["ok"], 2)
            # no outro dia a IA voltou: a folha sai inteira, sem gerar de novo os 2 primeiros pedaços
            self.passar(hours=25)
            self.cai = False
            f = self.volta()
        self.assertEqual(f.situacao, "pronta")
        self.assertEqual(self.chamadas["ok"], 3)
        self.assertEqual(len(folhas.questoes(f)), folhas.quantas("G01", "C"))
        self.assertNotIn("parcial", f.contexto)
        self.assertEqual(f.lote.material["conferencia"]["conferidas"], folhas.quantas("G01", "C"))

    def test_teto_no_meio_guarda_os_pedacos_da_propria_folha(self):
        from . import folhas
        from .gasto import TetoIAAtingido

        def teto_no_3o(prompt, **kw):
            if json.loads(prompt.rsplit("Vagas: ", 1)[1])[0]["posicao"] > 24 and self.cai:
                raise TetoIAAtingido()
            return self.falso(prompt, **kw)

        with mock.patch("core.ia.gerar_material", side_effect=teto_no_3o):
            f = self.volta()
            self.assertIsNone(f)  # voltou para a fila
            f = FolhaGerada.objects.get(no="G01", tipo="C")
            self.assertEqual((f.situacao, len(f.contexto["parcial"]["pedacos"])), ("pendente", 2))
            self.cai = False
            f = folhas.passo()
        self.assertEqual(f.situacao, "pronta")
        self.assertEqual(self.chamadas["ok"], 3)


class V7_TentarDeNovoDepoisDoPrazo(TestCase):
    def test_explicacao_de_ontem_gera_de_novo(self):
        from . import duvidas, explicacao
        from .management.commands.worker import Command
        from .models import Duvida, ExplicacaoGuiada

        ana = User.objects.create_user("ana")
        q = Questao.objects.create(conteudo="x", enunciado="Quanto é 2+2?", resolucao="4")
        Alternativa.objects.create(questao=q, ordem=0, texto="quatro inteiros", correta=True)
        Alternativa.objects.create(questao=q, ordem=1, texto="5", correta=False)
        ontem = timezone.now() - timedelta(days=1)
        d = Duvida.objects.create(aluno=ana, questao=q, entrou_em=ontem, auxilio=duvidas.GUIADA)
        e = ExplicacaoGuiada.objects.create(questao=q, duvida=d, rodada=ontem, situacao="erro", erro=explicacao.MSG_TETO)
        ExplicacaoGuiada.objects.filter(pk=e.pk).update(criada=ontem, atualizada=ontem)
        self.client.force_login(ana)
        with mock.patch.dict(os.environ, {"TREINO_LIVRE_SINCRONO": "0"}):
            j = self.client.post(f"/duvidas/{d.pk}/explicacao/").json()
        self.assertEqual(j["explicacao"]["situacao"], "gerando")
        texto = "Comece somando as duas parcelas, uma de cada vez, e confira o resultado antes de marcar."
        with mock.patch("core.ia.gerar_material", return_value={"explicacao": texto}) as ia:
            self.assertTrue(Command().explicacao())
        ia.assert_called_once()
        self.assertEqual(self.client.get(f"/duvidas/{d.pk}/explicacao/").json()["explicacao"],
                         dict(situacao="pronta", texto=texto))

    def test_explicacao_na_fila_nao_conta_como_pega(self):
        from . import explicacao
        from .models import ExplicacaoGuiada

        q = Questao.objects.create(conteudo="x", enunciado="Q", resolucao="r")
        e = ExplicacaoGuiada.objects.create(questao=q, situacao="gerando", na_fila_em=timezone.now() - timedelta(minutes=30))
        ExplicacaoGuiada.objects.filter(pk=e.pk).update(criada=timezone.now() - timedelta(hours=5))
        explicacao.vencer_paradas()
        self.assertEqual(ExplicacaoGuiada.objects.get(pk=e.pk).situacao, "gerando")  # esperando a vez, há 30 min
        ExplicacaoGuiada.objects.filter(pk=e.pk).update(pego_em=timezone.now() - timedelta(minutes=11))
        explicacao.vencer_paradas()
        self.assertEqual(ExplicacaoGuiada.objects.get(pk=e.pk).situacao, "erro")  # pega há mais de 10 min

    def _tentar_treino(self, horas):
        from .management.commands.worker import Command
        from . import treino_livre

        ana = User.objects.create_user(f"ana{horas}")
        pedido = dict(escopo="alvo", assuntos=["x"], nos=["N01"], escolhidos=[], folha="A", quantidade=10)
        t = TreinoLivre.objects.create(aluno=ana, titulo="t", pedido=pedido, status="erro", erro=treino_livre.MSG_TETO)
        TreinoLivre.objects.filter(pk=t.pk).update(criado=timezone.now() - timedelta(hours=horas))
        self.client.force_login(ana)
        with mock.patch.dict(os.environ, {"TREINO_LIVRE_SINCRONO": "0"}):
            r = self.client.post(f"/treinos/{t.pk}/tentar/")
        self.assertEqual(r.status_code, 200)
        x = next(x for x in r.json()["treinos"] if x["id"] == t.pk)
        self.assertEqual(x["status"], "gerando")
        with mock.patch("core.treino_livre.montar", side_effect=RuntimeError("IA chamada")) as montar:
            self.assertTrue(Command().treino())
        self.assertEqual(montar.call_args[0][0].pk, t.pk)

    def test_treino_tentar_depois_de_3_horas(self):
        self._tentar_treino(3)

    def test_treino_tentar_depois_de_um_dia(self):
        self._tentar_treino(26)

    def test_treino_pego_vence_15_min_depois_de_pego(self):
        from . import treino_livre

        ana = User.objects.create_user("ana")
        t = TreinoLivre.objects.create(aluno=ana, titulo="t", pedido={}, na_fila_em=timezone.now(),
                                       pego_em=timezone.now() - timedelta(minutes=5))
        treino_livre.vencer_parados(ana)
        self.assertEqual(TreinoLivre.objects.get(pk=t.pk).status, "gerando")
        TreinoLivre.objects.filter(pk=t.pk).update(pego_em=timezone.now() - timedelta(minutes=16))
        treino_livre.vencer_parados(ana)
        self.assertEqual(TreinoLivre.objects.get(pk=t.pk).erro, treino_livre.MSG_DEMOROU)


class V19_TreinoExcluidoEnquantoGera(TestCase):
    pedido = dict(escopo="alvo", assuntos=["x"], nos=["N01"], escolhidos=[], folha="A", quantidade=10)

    def test_excluido_e_cancelado_e_nao_ocupa_a_vaga(self):
        from .management.commands.worker import Command
        from . import treino_livre

        ana = User.objects.create_user("ana")
        t1 = TreinoLivre.objects.create(aluno=ana, titulo="t1", pedido=self.pedido)
        t2 = TreinoLivre.objects.create(aluno=ana, titulo="t2", pedido=self.pedido)
        self.client.force_login(ana)
        for t in (t1, t2):
            self.assertEqual(self.client.delete(f"/treinos/{t.pk}/").status_code, 200)
        for t in (t1, t2):
            t.refresh_from_db()
            self.assertEqual((t.excluido, t.status, t.erro), (True, "erro", treino_livre.MSG_CANCELADO))
        with transaction.atomic():
            self.assertIsNone(treino_livre.pode_pedir(ana))
        with mock.patch("core.treino_livre.montar") as montar:
            self.assertFalse(Command().treino())
        montar.assert_not_called()
        # o resumo do admin não mostra o cancelado como treino que falhou
        equipe = User.objects.create_superuser("eq", "eq@x.com", "x")
        self.client.force_login(equipe)
        r = self.client.get("/gestao/resumo/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["treinos_erro"], [])

    def test_conta_so_os_nao_excluidos_no_limite_de_gerando(self):
        from . import treino_livre

        ana = User.objects.create_user("ana")
        TreinoLivre.objects.create(aluno=ana, titulo="t1", pedido=self.pedido, excluido=True)  # dado antigo
        TreinoLivre.objects.create(aluno=ana, titulo="t2", pedido=self.pedido)
        with transaction.atomic():
            self.assertIsNone(treino_livre.pode_pedir(ana))
        TreinoLivre.objects.create(aluno=ana, titulo="t3", pedido=self.pedido)
        with transaction.atomic():
            self.assertIn("Espere um dos treinos", treino_livre.pode_pedir(ana))

    def test_excluido_no_meio_da_geracao_nao_volta_para_a_tela(self):
        from . import treino_livre

        ana = User.objects.create_user("ana")
        t = TreinoLivre.objects.create(aluno=ana, titulo="t", pedido=self.pedido)

        def montar(treino):
            TreinoLivre.objects.filter(pk=treino.pk).update(excluido=True, status="erro", erro=treino_livre.MSG_CANCELADO)
            raise RuntimeError("caiu")

        with mock.patch("core.treino_livre.montar", side_effect=montar):
            treino_livre.gerar(t.pk)
        t.refresh_from_db()
        self.assertEqual((t.excluido, t.status, t.erro), (True, "erro", treino_livre.MSG_CANCELADO))


class V32_SobrasDaReguaEDoGerarLote(TestCase):
    def test_folha_nao_grava_campos_da_regua(self):
        from . import folhas

        EtiquetasNo.objects.create(no="N01", etiquetas=[dict(codigo="N01-a", descricao="a"), dict(codigo="N01-b", descricao="b")])

        def falso(prompt, validador=None, **kw):
            d = _material(prompt, {"notas": {"carga": 12}, "nivel_solicitado": 7, "nivel": 9})
            validador(d)
            return d

        folhas.garantir("N01", "M", etiqueta="N01-a")
        with mock.patch("core.ia.gerar_material", side_effect=falso):
            f = folhas.passo()
        self.assertEqual(f.situacao, "pronta")
        for q in Questao.objects.filter(pk__in=folhas.questoes(f)):
            self.assertEqual((q.nivel, q.nivel_solicitado, q.notas, q.regua), (None, None, None, ""))

    def test_conferencia_dos_lotes_e_painel_js_sairam(self):
        from django.contrib.staticfiles import finders

        from . import conferencia
        from .admin import Pedidos

        for nome in ("conferir", "conferir_questoes", "refazer", "prompt_refazer", "validador_refazer", "prompt_conferir"):
            self.assertFalse(hasattr(conferencia, nome), nome)
        self.assertTrue(callable(conferencia.ligada))
        self.assertTrue(issubclass(conferencia.ConferenciaReprovada, ValueError))
        self.assertFalse(hasattr(Pedidos, "Media"))
        self.assertIsNone(finders.find("core/painel.js"))
