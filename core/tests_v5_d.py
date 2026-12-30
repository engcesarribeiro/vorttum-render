"""Quinta auditoria (30/12/2026), grupo D: telas do aluno e do admin (V11, V12, V20 a V26, V29 em parte, V33).

Os testes de tela rodam os dist/*.js de verdade no node, com um DOM mínimo e sem rede (core/v5_d_js/)."""
import re
import shutil
import subprocess
import unittest
from pathlib import Path

from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase, override_settings

from .models import Diagnostica, NoAluno

RAIZ = Path(__file__).resolve().parent.parent
JS = RAIZ / "core" / "v5_d_js"


def js(nome):
    return (RAIZ / "dist" / nome).read_text()


def rodar(script):
    r = subprocess.run(["node", str(JS / script), str(RAIZ)], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise AssertionError(r.stderr)
    saida, chave = {}, None
    for linha in r.stdout.splitlines():  # cada valor começa com "CHAVE:" e pode seguir nas linhas de baixo
        m = re.match(r"([A-Z0-9]+):(.*)$", linha)
        if m:
            chave = m.group(1)
            saida[chave] = m.group(2)
        elif chave:
            saida[chave] += "\n" + linha
    return saida


@unittest.skipUnless(shutil.which("node"), "precisa do node")
class TelasDoAluno(SimpleTestCase):
    def test_v11_troca_de_alvo_rele_os_dados_e_redesenha(self):
        s = rodar("alvo.js")
        self.assertEqual(s["TOPO"], "Caixa · Técnico Bancário")  # topo da Hoje
        self.assertEqual(s["PERFIL"], "Caixa · Técnico Bancário")  # Perfil > Concurso
        self.assertEqual(s["ASSUNTOS"], '[{"assunto":"Novo","nos":[]}]')  # treino "do meu alvo"
        self.assertEqual(s["LOCAIS"], '[{"id":"local"}]')  # o que é só do aparelho fica
        self.assertEqual(s["CARTAO"], "Caixa · Técnico Bancário")

    def test_v12_continuar_diz_o_motivo_de_verdade(self):
        s = rodar("continuar.js")
        preparando = "A IA está preparando o que vem agora"
        self.assertNotIn(preparando, s["LIMITE"])
        self.assertIn("fica para amanhã", s["LIMITE"])
        self.assertIn("Sim, fechar o ciclo", s["LIMITE"])
        self.assertNotIn(preparando, s["PARADA"])
        self.assertIn('data-ao-click="tentarFolha(this)">Tentar de novo', s["PARADA"])
        self.assertIn(preparando, s["PREPARANDO"])  # só quando a tela vai consultar de novo

    def test_v20_tela_usa_o_nome_que_vem_no_item_e_nunca_o_codigo(self):
        s = rodar("nomes.js")
        for k in ("CONTINUAR", "SESSAO", "ITEM", "SEMNOME"):
            self.assertNotIn("X38", s[k], k)
            self.assertNotIn("Q77", s[k], k)
        self.assertIn("revisão de Juros compostos", s["CONTINUAR"])
        self.assertIn("<small>Juros compostos · 10 min</small>", s["SESSAO"])
        self.assertIn("dependem de Juros compostos", s["SESSAO"])
        self.assertEqual(s["ITEM"], "Revisão · Juros compostos")
        self.assertEqual(s["SEMNOME"], "um nó já estudado")

    def test_v21_comemoracao_fica_ao_fechar_pela_ficha(self):
        s = rodar("ciclo.js")
        self.assertEqual(s["FICA"], "com")
        self.assertEqual(s["VOLTANDO"], "sem")  # saiu da Hoje e voltou: não repete

    def test_v22_v29_sair_nao_grava_de_novo_e_apaga_o_tema(self):
        s = rodar("sair.js")
        self.assertIn("vortte3-7runs", s["ANTES"])
        self.assertEqual(s["DEPOIS"], "[]")

    def test_v23_desfazer_nao_duplica_o_treino(self):
        s = rodar("desfazer.js")
        self.assertEqual(s["CONSULTA"], "[1]")  # a consulta de 8 s não traz de volta o que está sendo excluído
        self.assertEqual(s["DESFEITO"], "[2,1]")
        self.assertEqual(s["CARTOES"], "1")

    def test_v24_aviso_dos_5_minutos_uma_vez_por_simulado(self):
        s = rodar("aviso5.js")
        self.assertEqual(s["PROVA1"], "1")
        self.assertEqual(s["PROVA2"], "2")

    def test_v25_hash_perfil_abre_o_perfil_com_a_senha(self):
        s = rodar("perfil.js")
        self.assertEqual(s["TELA"], "Perfil")
        self.assertEqual(s["SENHA"], "aberta")
        self.assertIn('RedirectView.as_view(url="/#perfil"', (RAIZ / "urls.py").read_text())


@override_settings(EXIGIR_ACEITE=False)
class NomeDoNoNaSessao(TestCase):
    """V20: a revisão de um nó que ficou fora do alvo vem com o nome do nó (a tela não o acha no mapa do alvo)."""

    def test_revisao_de_no_fora_do_alvo_vem_com_o_nome(self):
        from . import fila

        ana = User.objects.create_user("ana")
        self.client.force_login(ana)
        fila.escolher_alvo(ana, "area-bancos")
        nos_alvo = set(fila.mapa_do_aluno(ana).nos)
        por_id = fila._por_id()
        fora = next(i for i in por_id if i not in nos_alvo)
        NoAluno.objects.create(aluno=ana, no=fora, situacao="dominado", revisoes=0, revisao_sessao=1)
        Diagnostica.objects.create(aluno=ana, alvo="area-bancos", tipo="inicial", situacao="concluida")
        sessao = self.client.get("/fila/sessao/").json()
        item = next(it for it in sessao["revisao"]["itens"] if it.get("no") == fora)
        self.assertEqual(item["nome"], por_id[fora]["nome"])
        self.assertTrue(item["nome"])
        if sessao["no"].get("no"):
            self.assertEqual(sessao["no"]["nome"], por_id[sessao["no"]["no"]]["nome"])
        # o nome a mais não atrapalha abrir a revisão: o servidor acha o item pela chave
        r = self.client.post("/fila/sessao/", dict(acao="abrir", modo="revisao", item=item), content_type="application/json")
        self.assertNotEqual(r.json().get("erro"), "essa revisão não está pendente")


class Sobras(SimpleTestCase):
    def test_v26_nome_do_aluno_sem_formula_nos_reportes_e_lotes(self):
        g = js("gestao.js")
        self.assertIn("${x.aluno?' · '+escA(x.aluno):''}", g)
        self.assertNotIn("esc(x.aluno", g)
        self.assertNotIn("esc(l.aluno", g)
        self.assertEqual(g.count("escA(l.aluno?l.aluno+' · '+l.trilha"), 2)

    def test_v33_textos_sem_aba_metodo(self):
        todo = "".join(p.read_text() for p in (RAIZ / "dist").glob("*.js") if "katex" not in p.name)
        for velho in ("aba Método", "Abrir o Método", "Seu estudo segue pela", "As listas fixas saíram"):
            self.assertNotIn(velho, todo)
        self.assertIn("Para trocar, use o cartão do seu alvo na tela Hoje.", js("app.js"))
        self.assertIn("O concurso se troca na tela Hoje", js("perfil.js"))
        d = js("desempenho.js")
        self.assertIn("nós dominados.", d)
        self.assertNotIn("assuntos dominados", d)
        self.assertIn("btn('Ir para a Hoje','go(6)','cta')", d)
        self.assertIn("btn('Ir para a Hoje','go(6)','cta')", js("duvidas.js"))

    def test_v33_telas_mortas_e_cadastroAluno_fora_do_acoes(self):
        app = js("app.js")
        self.assertIn("if(server&&(i===0||i===1))i=6", app)
        acoes = re.search(r"acoes\(\{([^}]*)\}\)\s*$", app.strip()).group(1).split(",")
        self.assertNotIn("cadastroAluno", acoes)
        todo = "".join(p.read_text() for p in (RAIZ / "dist").glob("*.js") if "katex" not in p.name)
        self.assertNotIn("cadastroAluno(", re.sub(r"function cadastroAluno|return cadastroAluno\(\)", "", todo))

    def test_v33_css_sem_uso_saiu(self):
        css = (RAIZ / "dist" / "style.css").read_text()
        for classe in ("nivelSelo", "docsLegais", "gDuas", "dropList", "dropItem", "grupoAssunto", "linkBtn"):
            self.assertNotIn("." + classe, css)
        self.assertIsNone(re.search(r"\.drop[{ \[:]", css))
        self.assertEqual(css.count("{"), css.count("}"))

    def test_v33_titulo_automatico_com_nome_da_folha(self):
        self.assertIn("como: Porcentagem · Folha A: Base · 30/12", js("app.js"))
