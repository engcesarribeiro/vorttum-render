"""Quinta auditoria (30/12/2026, tarde), grupo A: regras do método e a junção de nós do mapa 352n.

V1 (3ª falha herdada de novo do nó anterior), V2 (teste de nível refeito com questões novas), V3 (teste de nível
misturado), V4 e V18 (migração 0062 e rede de segurança), V15 (previsão sem o simulado do núcleo que não vem)."""

import importlib

from django.apps import apps
from django.contrib.auth.models import User
from django.test import TestCase

from .models import Alternativa, Diagnostica, EtiquetasNo, GrupoRevisao, MapaAluno, NoAluno, Questao, RespostaMetodo


def _respostas(certas, erradas=(), segundos=10):
    return [dict(certo=True, segundos=segundos)] * certas + [dict(certo=False, segundos=segundos, etiqueta=e) for e in erradas]


def _questao(no, folha, etiqueta=""):
    q = Questao.objects.create(conteudo=no, enunciado=f"{no} {folha}", resolucao="r", no=no, folha=folha)
    Alternativa.objects.create(questao=q, ordem=0, texto="certa", correta=True)
    Alternativa.objects.create(questao=q, ordem=1, texto="errada", correta=False, etiqueta=etiqueta)
    return q


def _aluno(nome="ana"):
    from . import fila

    a = User.objects.create_user(nome)
    fila.escolher_alvo(a, "area-bancos")
    Diagnostica.objects.create(aluno=a, alvo="area-bancos", tipo="inicial", situacao="concluida")
    return a


class TerceiraFalhaHerdadaDeNovo(TestCase):
    """V1. Regra (26/12): "Passou na RX mas erra pelo mesmo nó anterior → refaz folha C desse nó"."""

    def setUp(self):
        from . import fila, sessao

        self.f, self.s = fila, sessao
        self.ana = _aluno()
        for i in ("N01", "N02", "N07", "N08"):
            fila.dominar_pela_diagnostica(self.ana, i)

    def no(self, i):
        return NoAluno.objects.get(aluno=self.ana, no=i)

    def _ate_a_p2(self, no, pre):
        et = [f"{pre}-a"] * 3
        self.s.corrigir_folha(self.ana, no, _respostas(5, et))  # 1ª falha
        self.f.concluir_sessao(self.ana)
        r = self.s.corrigir_folha(self.ana, no, _respostas(5, et))  # 2ª falha, herdada
        self.assertEqual(self.no(no).passos, [dict(tipo="RX", no=pre)])
        self.assertTrue(self.s.corrigir_revisao(self.ana, dict(tipo="RX", no=pre), _respostas(10))["passou"])
        self.assertEqual(self.s.montar(self.ana)["no"]["versao"], "P2")
        return self.s.corrigir_folha(self.ana, no, _respostas(5, et))  # P2 errada pelo mesmo nó anterior

    def test_p2_errada_pelo_mesmo_no_anterior_refaz_a_c_dele_e_o_de_cima_espera(self):
        self.f.iniciar(self.ana, "N10")  # pré-requisitos N02 e N08
        self.assertEqual(self.f._por_id()["N10"]["pre"], ["N02", "N08"])
        r = self._ate_a_p2("N10", "N08")
        self.assertEqual((r["proximo"], r["diagnostico"], r["dono"]), ("travou", "herdado", "N08"))
        n08, n10 = self.no("N08"), self.no("N10")
        self.assertEqual((n08.situacao, n08.folha), ("andamento", "C"))
        self.assertEqual(n10.situacao, "travado")
        self.assertFalse(n10.ajuda)
        self.assertEqual(n10.passos, [dict(tipo="espera", no="N08"), dict(tipo="RX", no="N02")])
        self.assertFalse(self.no("N02").rx_pendente)  # a RX do N02 espera o N08 refazer a C
        # O N08 domina de novo pela C: o N10 anda para a RX do N02.
        self.s.corrigir_folha(self.ana, "N08", _respostas(10))
        self.assertEqual(self.no("N08").situacao, "dominado")
        n10 = self.no("N10")
        self.assertEqual((n10.situacao, n10.passos), ("travado", [dict(tipo="RX", no="N02")]))
        self.assertTrue(self.no("N02").rx_pendente)

    def test_unico_pre_requisito_espera_o_de_baixo_em_vez_de_ir_direto_para_a_p3(self):
        por_id = self.f._por_id()
        cand = next(i for i in self.f.mapa_do_aluno(self.ana).nos if len(por_id[i]["pre"]) == 1
                    and por_id[i]["camada"] == 1 and not por_id[por_id[i]["pre"][0]]["ferramenta"])
        pre = por_id[cand]["pre"][0]
        NoAluno.objects.filter(aluno=self.ana, no__in=[cand, pre]).delete()
        self.f.dominar_pela_diagnostica(self.ana, pre)
        self.f.iniciar(self.ana, cand)
        r = self._ate_a_p2(cand, pre)
        self.assertEqual(r["proximo"], "travou")
        n = self.no(cand)
        self.assertEqual((n.situacao, n.falhas, n.passos, n.ajuda), ("travado", 3, [dict(tipo="espera", no=pre)], False))
        self.assertEqual((self.no(pre).situacao, self.no(pre).folha), ("andamento", "C"))
        self.s.corrigir_folha(self.ana, pre, _respostas(10))  # o de baixo refez a C
        n = self.no(cand)
        self.assertEqual((n.situacao, n.falhas, n.passos), ("andamento", 3, []))  # agora sim, a P3

    def test_rx_do_proprio_no_reprovada_herdada_de_novo_refaz_a_c_do_de_baixo(self):
        NoAluno.objects.filter(aluno=self.ana, no="N10").delete()
        self.f.dominar_pela_diagnostica(self.ana, "N10")
        NoAluno.objects.filter(aluno=self.ana, no="N10").update(revisao_sessao=self.f.sessao_atual(self.ana))
        et = ["N08-a"] * 3
        r = self.s.corrigir_revisao(self.ana, dict(tipo="R", no="N10"), _respostas(5, et))  # R1 reprovada, herdada
        self.assertEqual(r["proximo"], "desvio")
        self.assertEqual(self.no("N10").passos, [dict(tipo="RX", no="N08")])
        self.assertTrue(self.s.corrigir_revisao(self.ana, dict(tipo="RX", no="N08"), _respostas(10))["passou"])
        n10 = self.no("N10")
        self.assertEqual((n10.situacao, n10.folha, n10.passos), ("andamento", "RX", []))
        r = self.s.corrigir_revisao(self.ana, dict(tipo="RX_proprio", no="N10"), _respostas(5, et))
        self.assertEqual(r["proximo"], "travou")
        self.assertEqual((self.no("N08").situacao, self.no("N08").folha), ("andamento", "C"))
        n10 = self.no("N10")
        self.assertEqual(n10.situacao, "travado")
        self.assertEqual(n10.passos[0], dict(tipo="espera", no="N08"))

    def test_terceira_falha_herdada_de_no_que_nao_teve_rx_segue_a_trava_de_sempre(self):
        """Sem RX desse nó nesta falha (2ª falha foi lenta), a trava pede as RX dos pré-requisitos, como antes."""
        self.f.iniciar(self.ana, "N10")
        self.s.corrigir_folha(self.ana, "N10", _respostas(5, ["N08-a"] * 3))
        self.f.concluir_sessao(self.ana)
        n = self.no("N10")
        n.passos, n.falhas = [], 2  # 2ª falha já resolvida por outro desvio (sem RX do N08)
        n.save()
        r = self.s.corrigir_folha(self.ana, "N10", _respostas(5, ["N08-a"] * 3))
        self.assertEqual(r["proximo"], "travou")
        self.assertEqual(self.no("N08").situacao, "dominado")
        self.assertEqual(self.no("N10").passos, [dict(tipo="RX", no="N02"), dict(tipo="RX", no="N08")])


class TesteDeNivel(TestCase):
    """V2 (refeito com questões novas) e V3 (misturado, sem duas do mesmo nó seguidas)."""

    def setUp(self):
        from . import fila

        self.f = fila
        self.ana = _aluno()
        por_id = fila._por_id()
        self.nos1 = [i for i in fila.mapa_do_aluno(self.ana).nos if por_id[i]["nivel"] == 1]
        self.assertGreaterEqual(len(self.nos1), 3)

    def _questoes(self, folhas):
        for i in self.nos1:
            for folha in folhas:
                _questao(i, folha)
            self.f.dominar_pela_diagnostica(self.ana, i)
        NoAluno.objects.filter(aluno=self.ana, no=self.nos1[0]).update(pela_diagnostica=False)

    def _fazer(self, erra=None):
        from . import diagnostica

        d = diagnostica.iniciar(self.ana, "nivel", 1)
        ordem, ids = [], {}
        while d.situacao == "andamento":
            p = diagnostica.resumo(d)["pendentes"][0]
            ordem.append(p["no"])
            ids.setdefault(p["no"], []).append(p["questao"])
            d = diagnostica.responder(d, p["indice"], p["no"] != erra, 1)
        return d, ordem, ids

    def test_misturado_sem_duas_do_mesmo_no_seguidas(self):
        self._questoes(("T", "T"))
        d, ordem, _ = self._fazer()
        self.assertEqual(sorted(ordem), sorted(i for i in self.nos1 for _ in range(2)))
        self.assertTrue(all(a != b for a, b in zip(ordem, ordem[1:])), ordem)
        self.assertTrue(d.resultado["passou"])

    def test_refeito_nao_repete_questao_ja_respondida(self):
        self._questoes(("T", "T", "C", "C", "C", "C"))
        errado = self.nos1[-1]
        d1, _, ids1 = self._fazer(errado)
        self.assertEqual(d1.resultado["errados"], [errado])
        self.f.passar_folha(self.ana, errado)  # refez a C e dominou de novo
        d2, _, ids2 = self._fazer()
        for i in self.nos1:
            self.assertFalse(set(ids1[i]) & set(ids2[i]), i)

    def test_refeito_sem_questao_nova_pede_a_versao_seguinte_da_folha_t(self):
        from . import diagnostica
        from .models import FolhaGerada

        self._questoes(("T", "T"))
        errado = self.nos1[-1]
        self._fazer(errado)
        self.f.passar_folha(self.ana, errado)
        with self.assertRaisesMessage(ValueError, "sendo preparadas"):
            diagnostica.iniciar(self.ana, "nivel", 1)
        self.assertEqual(set(FolhaGerada.objects.filter(tipo="T", versao=0).values_list("no", flat=True)), set(self.nos1))

    def test_questao_respondida_em_prova_sai_so_do_teste_de_nivel(self):
        from . import diagnostica

        q = _questao("N05", "T")
        RespostaMetodo.objects.create(aluno=self.ana, questao=q, certo=True, no="N05", origem="prova", rotulo="t",
                                      entrega="prova-1", viu_gabarito=False)
        self.assertIsNone(diagnostica._questao("N05", [], ("T", "C"), self.ana, "nivel"))
        self.assertEqual(diagnostica._questao("N05", [], ("T", "C"), self.ana, "entrada"), q.pk)

    def test_teste_de_entrada_tambem_mistura(self):
        """V3: o César decidiu que o teste de entrada também sai misturado ("Aplico as 5")."""
        from . import diagnostica

        self.assertEqual(set(diagnostica.MISTURA), {"nivel", "entrada"})

    def test_misturar_nunca_deixa_duas_do_mesmo_no_seguidas(self):
        from . import diagnostica

        for n in range(2, 12):
            itens = [dict(no=f"X{k:02d}", questao=k * 10 + j) for k in range(n) for j in range(2)]
            for semente in range(30):
                saida = diagnostica.misturar(itens, semente)
                self.assertEqual(sorted(x["questao"] for x in saida), sorted(x["questao"] for x in itens))
                self.assertTrue(all(a["no"] != b["no"] for a, b in zip(saida, saida[1:])))


class Migracao0062(TestCase):
    """V4 e V18: o que a junção de nós do 352n (migração 0059) deixou para trás."""

    def setUp(self):
        from . import fila, sessao

        self.f, self.s = fila, sessao
        self.m59 = importlib.import_module("core.migrations.0059_juntar_nos_352n")
        self.m62 = importlib.import_module("core.migrations.0062_consertar_juncao_352n")
        self.ana = _aluno()

    def juntar(self):
        self.m59.juntar(apps, None)
        self.m62.consertar(apps, None)

    def test_a15_na_2a_falha_vira_d12_que_segue_para_a_p2(self):
        NoAluno.objects.create(aluno=self.ana, no="D12", situacao="dominado", rx_pendente=True, rx_pedida_por="A15",
                               dominado_sessao=0, revisao_sessao=1)
        NoAluno.objects.create(aluno=self.ana, no="A15", situacao="andamento", folha="B", falhas=2,
                               passos=[dict(tipo="RX", no="D12")], rx_ja=["D12"])
        self.juntar()
        n = NoAluno.objects.get(aluno=self.ana, no="D12")
        self.assertEqual((n.situacao, n.passos, n.rx_ja), ("andamento", [], []))
        self.s.consertar_passos(self.ana)
        n.refresh_from_db()
        self.assertEqual(n.passos, [])
        self.assertFalse(self.s._bloqueado(n))
        self.assertEqual(self.s.montar(self.ana)["no"]["versao"], "P2")
        self.assertEqual(self.s.corrigir_folha(self.ana, "D12", _respostas(10))["proximo"], "proxima_folha")

    def test_pedido_de_rx_feito_pelo_proprio_no_some(self):
        NoAluno.objects.create(aluno=self.ana, no="D12", situacao="dominado", dominado_sessao=0, revisao_sessao=1)
        NoAluno.objects.create(aluno=self.ana, no="A15", situacao="dominado", rx_pendente=True, rx_pedida_por="D12",
                               dominado_sessao=0, revisao_sessao=1)
        NoAluno.objects.filter(aluno=self.ana, no="D12").update(rx_pendente=True, rx_pedida_por="A15")
        self.juntar()
        n = NoAluno.objects.get(aluno=self.ana, no="D12")
        self.assertEqual((n.rx_pendente, n.rx_pedida_por), (False, ""))

    def test_rede_de_seguranca_tira_espera_e_rx_do_proprio_no(self):
        NoAluno.objects.create(aluno=self.ana, no="D12", situacao="andamento", folha="B", falhas=2,
                               passos=[dict(tipo="espera", no="D12")], rx_ja=["D12"])
        NoAluno.objects.create(aluno=self.ana, no="X20", situacao="travado", folha="C", falhas=3, travado_sessao=0,
                               passos=[dict(tipo="RX", no="X20")], rx_ja=["X20"])
        NoAluno.objects.create(aluno=self.ana, no="X38", situacao="andamento", folha="B", falhas=2,
                               passos=[dict(tipo="M", no="X38", etiqueta="X38-a")])
        self.s.consertar_passos(self.ana)
        d12, x20, x38 = (NoAluno.objects.get(aluno=self.ana, no=i) for i in ("D12", "X20", "X38"))
        self.assertEqual((d12.passos, d12.rx_ja), ([], []))
        self.assertEqual((x20.situacao, x20.falhas, x20.passos), ("andamento", 3, []))  # volta com a P3
        self.assertEqual(x38.passos, [dict(tipo="M", no="X38", etiqueta="X38-a")])  # desvio de verdade fica

    def test_d12_que_sai_do_dominio_sai_da_revisao_do_nivel(self):
        g = GrupoRevisao.objects.create(aluno=self.ana, nivel=17, nos=["D12", "D11"], revisao_sessao=1)
        NoAluno.objects.create(aluno=self.ana, no="D12", situacao="dominado", grupo=g, pela_diagnostica=True)
        NoAluno.objects.create(aluno=self.ana, no="D11", situacao="dominado", grupo=g, pela_diagnostica=True)
        NoAluno.objects.create(aluno=self.ana, no="A15", situacao="andamento", folha="A")
        self.juntar()
        self.assertEqual(NoAluno.objects.get(aluno=self.ana, no="D12").situacao, "andamento")
        g.refresh_from_db()
        self.assertEqual(g.nos, ["D11"])
        devidas = self.f.revisoes_devidas(self.ana, sessao=1)
        self.assertFalse(any("D12" in (d.get("nos") or []) for d in devidas))

    def test_no_dominado_que_ficou_segue_na_revisao_do_nivel(self):
        g = GrupoRevisao.objects.create(aluno=self.ana, nivel=17, nos=["D12", "D11"], revisao_sessao=1)
        NoAluno.objects.create(aluno=self.ana, no="D12", situacao="dominado", grupo=g, pela_diagnostica=True)
        NoAluno.objects.create(aluno=self.ana, no="D11", situacao="dominado", grupo=g, pela_diagnostica=True)
        self.juntar()
        g.refresh_from_db()
        self.assertEqual(g.nos, ["D12", "D11"])

    def test_etiquetas_do_no_que_saiu_passam_para_o_que_ficou(self):
        EtiquetasNo.objects.create(no="D12", etiquetas=[dict(codigo="D12-a", descricao="x"), dict(codigo="D12-b", descricao="y")])
        t16 = _questao("T16", "C", "A15-b")
        t16c = _questao("T16", "C", "A15-c")  # o D12 não tem a letra c: vai a primeira etiqueta dele
        x = _questao("Y01", "C", "X39-a")  # o X38 não tem etiquetas guardadas: mesma letra
        velha = _questao("A15", "C", "A15-a")  # questão do nó que saiu fica guardada como está
        self.juntar()
        et = lambda q: Alternativa.objects.get(questao=q, correta=False).etiqueta
        self.assertEqual((et(t16), et(t16c), et(x), et(velha)), ("D12-b", "D12-a", "X38-a", "A15-a"))
        from . import sessao

        f = sessao.ficha("T16", _respostas(5, ["D12-b"] * 3), 0.9, 1500)
        self.assertEqual((f["diagnostico"], f["dono"]), ("herdado", "D12"))


class PrevisaoSemOSimuladoDoNucleoQueNaoVem(TestCase):
    """V15. O simulado do núcleo só entra na previsão enquanto ainda pode vir."""

    def test_fim_do_mapa_chega_a_zero(self):
        from . import fila, previsao, sessao, simulado

        ana = _aluno()
        por_id = fila._por_id()
        m = fila.mapa_do_aluno(ana)
        for i in m.nos:
            fila.dominar_pela_diagnostica(ana, i)
        NoAluno.objects.filter(aluno=ana).exclude(no__in=[i for i in m.nos if por_id[i]["camada"] == 1]).update(
            pela_diagnostica=False, evidencia="comprovado")
        NoAluno.objects.filter(aluno=ana).update(revisoes=4, revisao_sessao=None)
        MapaAluno.objects.filter(aluno=ana).update(niveis_fechados=sorted({por_id[i]["nivel"] for i in m.nos}))
        Diagnostica.objects.create(aluno=ana, alvo="area-bancos", tipo="simulado", escopo="final", versao=1,
                                   situacao="concluida", resultado=dict(passou=True))
        estados = {n.no: n for n in NoAluno.objects.filter(aluno=ana)}
        self.assertIsNone(simulado.proximo(ana, fila.mapa_do_aluno(ana), estados))
        self.assertEqual(sessao.montar(ana)["no"]["tipo"], "fim")
        p = previsao.pomodoros_que_faltam(ana)
        self.assertEqual((p["nos_faltam"], p["pomodoros_novo"], p["ciclos"]), (0, 0, 0))

    def test_nucleo_todo_pela_diagnostica_nao_soma_o_simulado_do_nucleo(self):
        from . import fila, previsao

        ana = User.objects.create_user("bia")
        fila.escolher_alvo(ana, "area-bancos")
        por_id = fila._por_id()
        nucleo = [i for i in fila.mapa_do_aluno(ana).nos if por_id[i]["camada"] == 1]
        fila.dominar_em_grupo(ana, nucleo)  # acertou as 43
        Diagnostica.objects.create(aluno=ana, alvo="area-bancos", tipo="inicial", situacao="concluida")
        # o teste de nível desse nível fica fora da conta nas duas medidas (só o simulado muda)
        MapaAluno.objects.filter(aluno=ana).update(niveis_fechados=[por_id[nucleo[0]]["nivel"]])
        sem = previsao.pomodoros_que_faltam(ana)["pomodoros_novo"]
        # um nó do núcleo vencido por folha: o simulado do núcleo pode vir, e volta para a conta
        NoAluno.objects.filter(aluno=ana, no=nucleo[0]).update(pela_diagnostica=False)
        com = previsao.pomodoros_que_faltam(ana)["pomodoros_novo"]
        self.assertEqual(com - sem, previsao.POMODOROS_SIMULADO)

    def test_antes_da_diagnostica_o_simulado_do_nucleo_conta(self):
        from . import fila, previsao

        ana = User.objects.create_user("caio")
        fila.escolher_alvo(ana, "area-bancos")
        p = previsao.pomodoros_que_faltam(ana)
        Diagnostica.objects.create(aluno=ana, alvo="area-bancos", tipo="simulado", escopo="camada1", versao=1,
                                   situacao="concluida", resultado=dict(passou=True))
        self.assertEqual(p["pomodoros_novo"] - previsao.pomodoros_que_faltam(ana)["pomodoros_novo"],
                         previsao.POMODOROS_SIMULADO)
