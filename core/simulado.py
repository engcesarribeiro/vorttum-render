"""Simulado com cara da prova do aluno (pedido do César, 28/12: "Faz os dois", "Pode construir assim").

Quando aparece (no pomodoro de nó novo, em core/sessao.py, e ocupa a sessão inteira: as revisões do ciclo
ficam para o seguinte):
- Simulado do núcleo: ao fechar a camada 1 (todos os nós da camada 1 do mapa dominados, com pelo menos
  um vencido por folha), uma vez por alvo, só com nós da camada 1. Alvo que é só camada 1 não tem.
- Simulado final: no fim do mapa (todos os nós dominados, depois dos testes de nível). Abaixo da meta, os
  erros viram revisão extra (RX) e, feitas as RX, numa sessão seguinte, vem o simulado novo (versão 2, 3...).
  Bateu a meta: o mapa fecha.

Como é montado:
- Banca: a do edital do alvo; área = a banca mais comum dos editais dela; Núcleo comum fica sem banca.
- Questões: Cesgranrio 15, as outras 10 (FGV, Cebraspe e IBFC pela mediana das provas da base; Vunesp e FCC
  não têm prova na base). No máximo 2 por nó, misturadas.
- Nós sorteados pelo peso: questões das provas oficiais da mesma banca em que o nó é o principal
  (core/simulado_pesos.json, de metodo-vortte/provas), mais 0,2 por questão nas provas das outras bancas e
  0,5 para o nó que o edital do alvo cita direto. Banca sem prova na base: todas as provas contam igual.
  O sorteio é fixo por alvo, escopo e versão, para todos os alunos do alvo verem o mesmo simulado.
- Enunciado: receita da folha C (contexto, dado sobrando, mecanismos do nó) com o nome da banca.
  Cebraspe: itens Certo ou Errado; um errado anula um certo e em branco não conta. As outras: 5 alternativas.
- Tempo: soma dos tempos-alvo dos nós das questões, como no teste de nível. Meta: 80% da nota, no tempo.
- Gerado pelo worker (FolhaGerada tipo S, numero 1 = do núcleo, 2 = final), com a mesma conferência das
  folhas, e reaproveitado por todos os alunos do mesmo alvo. O app pede o simulado uma etapa antes: quando
  o aluno chega ao último nível do mapa (ou da camada 1) e, depois de um final abaixo da meta, a versão nova.

Resultado: nota, certas, erradas e em branco, tempo, acerto por nível Kumon e, em cada questão, a
resolução e o erro típico em que o aluno caiu. Nós errados: RX do nó dono da etiqueta da alternativa
marcada (o nó anterior, se o erro é dele); sem etiqueta ou em branco, RX do próprio nó; erro de distração
(S) não gera RX. RX só para nó dominado.
"""

import json
import random
from collections import Counter
from functools import lru_cache
from pathlib import Path

from django.db import transaction
from django.utils import timezone

from . import fila

META = 0.8
MAX_POR_NO = 2
TAMANHO = dict(Cesgranrio=15)
TAMANHO_PADRAO = 10
ESCOPOS = dict(camada1=1, final=2)
NOMES = dict(camada1="Simulado do núcleo", final="Simulado final")
BANCAS = {"IBFC/Consulplan": "IBFC"}
PESO_OUTRAS_BANCAS = 0.2
PESO_EDITAL = 0.5
CERTO_ERRADO = ["Certo", "Errado"]
ARQUIVO_PESOS = Path(__file__).with_name("simulado_pesos.json")


# Banca, tamanho e pesos ------------------------------------------------------------------


@lru_cache(maxsize=1)
def pesos():
    if not ARQUIVO_PESOS.exists():
        return dict(versao="", bancas={}, todas={})
    return json.loads(ARQUIVO_PESOS.read_text(encoding="utf-8"))


def _banca(nome):
    nome = str(nome or "").strip()
    return "" if nome in ("", "—", "-") else BANCAS.get(nome, nome)


def _editais(alvo_id):
    a = fila.alvo(alvo_id)
    if not a:
        raise ValueError("alvo desconhecido")
    concursos = {c["id"]: c for c in fila._concursos()}
    return a, [concursos[e] for e in a["editais"] if e in concursos]


def banca_do_alvo(alvo_id):
    """A banca do edital do alvo; numa área, a mais comum dos editais dela (empate: a primeira). Sem edital: ""."""
    _, editais = _editais(alvo_id)
    bancas = [b for b in (_banca(c.get("banca")) for c in editais) if b]
    if not bancas:
        return ""
    cont = Counter(bancas)
    return max(bancas, key=lambda b: (cont[b], -bancas.index(b)))


def certo_errado(banca):
    return banca == "Cebraspe"


def tamanho(banca):
    return TAMANHO.get(banca, TAMANHO_PADRAO)


def diretos(alvo_id):
    """Nós que o edital do alvo cita direto. Sem edital (Núcleo comum): os que algum edital da base cita."""
    _, editais = _editais(alvo_id)
    if editais:
        return {x for c in editais for x in c.get("pedidos", [])}
    return {i for i, n in fila._por_id().items() if (n.get("editais_direto") or 0) > 0}


def peso(no, banca, citados):
    d = pesos()
    todas = d.get("todas", {}).get(no, 0)
    if banca in d.get("bancas", {}):
        propria = d["bancas"][banca].get(no, 0)
        w = propria + PESO_OUTRAS_BANCAS * (todas - propria)
    else:
        w = todas
    return w + (PESO_EDITAL if no in citados else 0)


def nos_do_escopo(nos, escopo):
    por_id = fila._por_id()
    nos = [i for i in nos if i in por_id]
    return [i for i in nos if por_id[i]["camada"] == 1] if escopo == "camada1" else nos


def plano(alvo_id, escopo, versao):
    """Vagas do simulado: [{posicao, no, papel, regra}], sorteio pelo peso, fixo por alvo, escopo e versão."""
    banca = banca_do_alvo(alvo_id)
    nos = nos_do_escopo(fila.nos_do_alvo(alvo_id), escopo)
    citados = diretos(alvo_id)
    w = {i: peso(i, banca, citados) for i in nos}
    if not any(w.values()):
        w = {i: 1.0 for i in nos}
    n = min(tamanho(banca), MAX_POR_NO * sum(1 for v in w.values() if v > 0))
    rnd = random.Random(f"simulado:{alvo_id}:{escopo}:{versao}")
    vagas, sobra = [], dict(w)
    while len(vagas) < n:
        ids = [i for i in nos if sobra.get(i, 0) > 0]
        i = rnd.choices(ids, weights=[sobra[i] for i in ids])[0]
        vagas.append(i)
        if vagas.count(i) >= MAX_POR_NO:
            sobra[i] = 0
    rnd.shuffle(vagas)
    # o mesmo nó nunca em duas questões seguidas, quando dá
    for k in range(1, len(vagas)):
        if vagas[k] == vagas[k - 1]:
            troca = next((j for j in range(k + 1, len(vagas)) if vagas[j] != vagas[k]), None)
            if troca is not None:
                vagas[k], vagas[troca] = vagas[troca], vagas[k]
    return [dict(posicao=k, no=i, papel="banca", regra="C") for k, i in enumerate(vagas, 1)]


def limite(nos):
    """Tempo da prova: soma dos tempos-alvo dos nós das questões (como no teste de nível)."""
    por_id = fila._por_id()
    return sum((por_id[i]["tempo"] or 60) for i in nos if i in por_id)


def item(alvo_id, escopo, versao):
    """O item do pomodoro de nó novo que pede o simulado."""
    banca = banca_do_alvo(alvo_id)
    vagas = plano(alvo_id, escopo, versao)
    return dict(tipo="simulado", escopo=escopo, versao=versao, nome=NOMES[escopo] + (f" {versao}" if versao > 1 else ""),
                banca=banca, certo_errado=certo_errado(banca), questoes=len(vagas),
                tempo=limite([v["no"] for v in vagas]), meta=META)


# Quando o simulado aparece ----------------------------------------------------------------


def _finais(aluno, alvo):
    from .models import Diagnostica

    return Diagnostica.objects.filter(aluno=aluno, tipo="simulado", alvo=alvo, escopo="final",
                                      situacao="concluida").order_by("-concluida_em", "-pk")


def proximo(aluno, m, estados):
    """O simulado que o aluno tem para fazer agora (item do pomodoro de nó novo) ou None.
    estados: {no: NoAluno} do aluno."""
    from .models import Diagnostica

    por_id = fila._por_id()
    sit = lambda i: estados[i].situacao if i in estados else "nao_feito"
    todos = [i for i in m.nos if i in por_id]
    if not todos:
        return None
    if all(sit(i) == "dominado" for i in todos):
        feitos = list(_finais(aluno, m.alvo))
        if not feitos:
            return item(m.alvo, "final", 1)
        ult = feitos[0]
        if (ult.resultado or {}).get("passou"):
            return None
        if any(estados[i].rx_pendente for i in todos):
            return None  # primeiro as revisões extras que o simulado pediu
        if ((ult.resultado or {}).get("sessao") or 0) >= fila.sessao_atual(aluno):
            return None  # a versão nova vem numa sessão seguinte
        return item(m.alvo, "final", len(feitos) + 1)
    nucleo = [i for i in todos if por_id[i]["camada"] == 1]
    if (nucleo and len(nucleo) < len(todos) and all(sit(i) == "dominado" for i in nucleo)
            and any(not estados[i].pela_diagnostica for i in nucleo)
            and not Diagnostica.objects.filter(aluno=aluno, tipo="simulado", alvo=m.alvo, escopo="camada1").exists()):
        return item(m.alvo, "camada1", 1)
    return None


def ultimo(aluno, m):
    """O último simulado final do alvo, para a tela do fim do mapa (ou None)."""
    d = _finais(aluno, m.alvo).first()
    if not d:
        return None
    r = d.resultado or {}
    return dict(versao=d.versao, nota=r.get("nota"), meta=r.get("meta", META), passou=bool(r.get("passou")),
                revisoes_extras=len(r.get("revisoes_extras") or []))


# Geração (worker) -----------------------------------------------------------------------


def garantir(alvo_id, escopo, versao, por=None, forcar=False):
    """O simulado pedido: o que já existe (pronto, na fila ou gerando) ou um novo na fila do worker.
    Quem passou do limite de folhas do dia recebe um simulado não gravado com situacao "limite".
    Mesmas regras das folhas (folhas.ativa_ou_nova): sem dois iguais ao mesmo tempo (achado B16), troca de
    quem pediu quando ele passou do teto (B17) e espera depois de um erro (M12)."""
    from .folhas import ativa_ou_nova
    from .models import FolhaGerada

    chave = dict(no="SIM", tipo="S", alvo=alvo_id, numero=ESCOPOS[escopo], versao=versao, etiqueta="", aluno=None)

    def criar():
        banca = banca_do_alvo(alvo_id)
        contexto = dict(escopo=escopo, banca=banca, certo_errado=certo_errado(banca), vagas=plano(alvo_id, escopo, versao),
                        alvo_nome=(fila.alvo(alvo_id) or {}).get("nome", alvo_id))
        return FolhaGerada.objects.create(**chave, contexto=contexto, pedida_por=por)

    return ativa_ou_nova(chave, criar, por, forcar)


def adiantar(aluno, m, no_item):
    """Uma etapa antes: o aluno chegou ao último nível do mapa (ou da camada 1) e o simulado já vai para a fila."""
    por_id = fila._por_id()
    i = no_item.get("no")
    if no_item.get("tipo") != "folha" or i not in por_id:
        return None
    todos = [x for x in m.nos if x in por_id]
    nivel = por_id[i]["nivel"] or 0
    if nivel >= max((por_id[x]["nivel"] or 0) for x in todos) and not _finais(aluno, m.alvo).exists():
        return garantir(m.alvo, "final", 1, por=aluno)
    nucleo = [x for x in todos if por_id[x]["camada"] == 1]
    if (por_id[i]["camada"] == 1 and nucleo and len(nucleo) < len(todos)
            and nivel >= max((por_id[x]["nivel"] or 0) for x in nucleo)):
        from .models import Diagnostica

        if not Diagnostica.objects.filter(aluno=aluno, tipo="simulado", alvo=m.alvo, escopo="camada1").exists():
            return garantir(m.alvo, "camada1", 1, por=aluno)
    return None


def _etiquetas_dos_nos(nos):
    """{no: (próprias, herdadas)} e a lista de códigos que o pedido aceita."""
    from .folhas import etiquetas_da_folha

    por_no, codigos = {}, []
    for i in dict.fromkeys(nos):
        p, h = etiquetas_da_folha(i)
        por_no[i] = (p, h)
        codigos += [e["codigo"] for e in p + h if e["codigo"] not in codigos]
    return por_no, codigos


def prompt(f, lote_vagas, por_no, trocas=None):
    from .folhas import mecanismos_banca
    from .ia import ESCRITA, FORMATO_RESOLUCAO

    por_id = fila._por_id()
    ctx = f.contexto
    banca = ctx.get("banca") or ""
    ce = ctx.get("certo_errado")
    nos = list(dict.fromkeys(v["no"] for v in lote_vagas))
    info = "\n".join(f"- {i}: {por_id[i]['nome']} (erro típico: {por_id[i]['erro']}; tempo-alvo {por_id[i]['tempo'] or 60} s)"
                     for i in nos)
    vistas, linhas = set(), []
    for i in nos:
        for e in por_no[i][0] + por_no[i][1]:
            if e["codigo"] not in vistas:
                vistas.add(e["codigo"])
                linhas.append(f"- {e['codigo']}: {e['descricao']}")
    quem = f"da banca {banca}" if banca else "de banca de concurso de nível médio"
    if ce:
        estilo = ("Itens de Certo ou Errado, como a Cebraspe cobra: um texto-base curto com a situação e uma afirmação "
                  "para o candidato julgar. opcoes é sempre [\"Certo\",\"Errado\"]; correta 0 se a afirmação está certa e 1 "
                  "se está errada. Misture itens certos e errados, sem padrão. A afirmação errada nasce de um erro com "
                  "etiqueta (o erro que faz o candidato julgar certo o que está errado ou o contrário): a etiqueta vai na "
                  "posição que o candidato com esse erro marcaria.")
        formato = '"opcoes":["Certo","Errado"],"correta":1,"etiquetas":["' + (linhas[0][2:].split(":")[0] if linhas else "S") + '",null]'
    else:
        estilo = "5 alternativas distintas, exatamente uma certa; cada alternativa errada é o resultado de um erro com etiqueta."
        formato = '"opcoes":["a","b","c","d","e"],"correta":0,"etiquetas":[null,"S","S","S","S"]'
    extra = mecanismos_banca(lote_vagas)
    if trocas:
        extra += "\nEstas vagas substituem questões reprovadas na conferência. Escreva questões NOVAS, sem repetir o problema:\n" + \
            "\n".join(f"Vaga {v['posicao']}: {m}" for v, m in zip(lote_vagas, trocas))
    return f"""Você é professor da Vortte e escreve em português do Brasil questões de um simulado de matemática com a cara
da prova {quem}, para o concurso {ctx.get('alvo_nome') or f.alvo}. O aluno já estudou todos os nós abaixo; o simulado
mostra se ele está pronto para a prova.
Cada questão: enunciado de banca, com contexto (uma situação, não a conta solta) e dado sobrando ou outra condição que o
candidato precisa filtrar, no jeito de escrever {quem}. {estilo}
Cada questão tem que caber no tempo-alvo do nó dela para quem domina o nó.
Nós das questões:
{info}
Etiquetas de erro que você pode usar:
{chr(10).join(linhas)}
- S: erro de distração na conta ou outro erro sem etiqueta{extra}

Regras de cada questão: autoral e inédita. Resolva primeiro e só depois escreva as opções. Em "etiquetas", uma por opção,
na mesma ordem: null na certa e, nas erradas, o código do erro que leva a ela (da lista acima ou S). "no" é o nó da vaga.
"mecanismos" e "dimensoes" são listas curtas do que a questão exige. Não dê nível de dificuldade.
{ESCRITA}{FORMATO_RESOLUCAO}
"teoria" é uma linha dizendo o que o simulado cobre.
Retorne somente JSON válido, sem markdown, com exatamente {len(lote_vagas)} questões na ordem das vagas:
{{"teoria":"...","questoes":[{{"posicao":1,"no":"{lote_vagas[0]['no']}","conteudo":"...","enunciado":"...",{formato},"resolucao":"...","mecanismos":["..."],"dimensoes":["..."],"figura":null}}]}}
Vagas: {json.dumps(lote_vagas, ensure_ascii=False)}"""


def _validador(f, lote_vagas, codigos):
    from .folhas import _validador_folha

    base = _validador_folha(lote_vagas, codigos)
    ce = f.contexto.get("certo_errado")

    def checar(d):
        qs = d.get("questoes") if isinstance(d, dict) else None
        if isinstance(qs, list):
            for q in qs:
                if not isinstance(q, dict):
                    raise ValueError("questão fora do formato")
                op = q.get("opcoes")
                if ce:
                    if not isinstance(op, list) or [str(x).strip().lower() for x in op] != ["certo", "errado"]:
                        raise ValueError("item de Certo ou Errado devia ter opcoes [\"Certo\",\"Errado\"]")
                    q["opcoes"] = list(CERTO_ERRADO)
                    if q.get("correta") not in (0, 1):
                        raise ValueError("correta devia ser 0 (Certo) ou 1 (Errado)")
                elif not isinstance(op, list) or len(op) != 5:
                    raise ValueError("cada questão devia ter 5 alternativas")
        base(d)

    return checar


def gerar(f):
    """Gera, confere e guarda o simulado (chamado por folhas.gerar no worker)."""
    import os

    from .folhas import POR_CHAMADA, _conferir_ligada, _marcar, conferir_folha
    from .ia import gerar_material
    from .models import Lote

    todas = f.contexto["vagas"]
    por_no, codigos = _etiquetas_dos_nos([v["no"] for v in todas])
    listas, teoria, resumo = [], "", dict(conferidas=0, refeitas=0, sem_marca=[])
    for k in range(0, len(todas), POR_CHAMADA):
        pedaco = todas[k:k + POR_CHAMADA]
        d = gerar_material(prompt(f, pedaco, por_no), validador=_validador(f, pedaco, codigos))
        teoria = teoria or str(d.get("teoria") or "").strip()

        def reescrever(sub, motivos):
            return gerar_material(prompt(f, sub, por_no, trocas=motivos), validador=_validador(f, sub, codigos))["questoes"]

        # As etiquetas dos nós do pedaço vão para a conferência, que confere de que erro vem cada alternativa (Q19).
        ets = list({e["codigo"]: e for v in pedaco for e in sum(por_no[v["no"]], [])}.values())
        qs = conferir_folha(f, pedaco, d["questoes"], ets, [], codigos, resumo, reescrever=reescrever)
        listas.append(dict(titulo=f"{f.nome()} · parte {k // POR_CHAMADA + 1}", teoria=teoria or "Simulado do método Vortte.",
                           questoes=qs))
    material = dict(plano=f.nome(), listas=listas,
                    conferencia=dict(resumo, em=timezone.now().isoformat(), ligada=_conferir_ligada()))
    with transaction.atomic():
        lote = Lote.objects.create(trilha="metodo", modelo=os.getenv("OPENAI_MODEL", "")[:120] or "IA",
                                   material=material, aprovado=True)
        _marcar(lote, "S")
        f.lote, f.situacao, f.erro = lote, "pronta", ""
        f.save()
    return f


# A prova do aluno ----------------------------------------------------------------------


class _SemFolha(Exception):
    def __init__(self, alvo, escopo, versao):
        super().__init__()
        self.alvo, self.escopo, self.versao = alvo, escopo, versao


def iniciar(aluno):
    """Abre o simulado da sessão (só um prova aberta por vez). ValueError se não há simulado agora ou se as
    questões ainda estão sendo preparadas. O pedido da folha à fila fica fora da transação da prova, para
    não ser desfeito junto com o ValueError."""
    try:
        return _abrir(aluno)
    except _SemFolha as e:
        f = garantir(e.alvo, e.escopo, e.versao, por=aluno, forcar=True)  # o toque em Começar refaz a com erro
    if f.situacao == "limite":
        raise ValueError("você chegou ao limite de folhas novas de hoje. O simulado fica pronto a partir de amanhã")
    if f.situacao == "erro":
        raise ValueError("a IA não conseguiu preparar o simulado agora. Tente de novo mais tarde")
    if f.situacao == "pronta":  # ficou pronto entre as duas consultas
        try:
            return _abrir(aluno)
        except _SemFolha:
            pass
    raise ValueError("as questões do simulado ainda estão sendo preparadas")


@transaction.atomic
def _abrir(aluno):
    from .diagnostica import atual
    from .duvidas import _fora
    from .folhas import questoes
    from .models import Diagnostica, FolhaGerada, MapaAluno, NoAluno, Questao

    # Trava o mapa do aluno: dois toques em Começar ao mesmo tempo não abrem duas provas (achado B18).
    MapaAluno.objects.select_for_update().filter(aluno=aluno).first()
    d = atual(aluno)
    if d:
        if d.tipo != "simulado":
            raise ValueError("termine a prova que está aberta")
        return d
    m = fila.mapa_do_aluno(aluno)
    if not m:
        raise ValueError("escolha o alvo antes")
    p = proximo(aluno, m, {n.no: n for n in NoAluno.objects.filter(aluno=aluno)})
    if not p:
        raise ValueError("não há simulado para fazer agora")
    f = (FolhaGerada.objects.filter(no="SIM", tipo="S", alvo=m.alvo, numero=ESCOPOS[p["escopo"]], versao=p["versao"],
                                    situacao="pronta").first())
    fora = set(_fora())
    ids = questoes(f) if f else []
    nos = dict(Questao.objects.filter(pk__in=ids).values_list("pk", "no"))
    ids = [q for q in ids if q in nos and q not in fora]
    if not ids:
        raise _SemFolha(m.alvo, p["escopo"], p["versao"])
    itens = [dict(no=nos[q], questao=q, certo=None, segundos=None) for q in ids]
    plano_ = dict(nome=p["nome"], banca=p["banca"], certo_errado=p["certo_errado"], meta=META,
                  limite=limite([it["no"] for it in itens]))
    return Diagnostica.objects.create(aluno=aluno, alvo=m.alvo, tipo="simulado", escopo=p["escopo"], versao=p["versao"],
                                      itens=itens, resultado=dict(plano=plano_))


def nota(itens, ce):
    """(pontos, nota de 0 a 1, certas, erradas, em branco). Cebraspe: um errado anula um certo."""
    total = len(itens)
    certas = sum(bool(it.get("certo")) for it in itens)
    brancos = sum(bool(it.get("branco")) and not it.get("certo") for it in itens)
    erradas = total - certas - brancos
    pontos = certas - erradas if ce else certas
    return pontos, (max(pontos, 0) / total if total else 0.0), certas, erradas, brancos


def concluir(d):
    """Corrige o simulado (chamado quando a última questão é respondida) e pede as RX dos nós errados."""
    import math

    from .models import NoAluno
    from .sessao import dono

    por_id = fila._por_id()
    plano_ = (d.resultado or {}).get("plano") or {}
    ce = bool(plano_.get("certo_errado"))
    pontos, n, certas, erradas, brancos = nota(d.itens, ce)
    tempo = sum(int(it.get("segundos") or 0) for it in d.itens)
    lim = int(plano_.get("limite") or limite([it["no"] for it in d.itens]))
    passou = n >= META - 1e-9 and tempo <= lim
    niveis = {}
    for it in d.itens:
        x = por_id.get(it["no"]) or {}
        nv = niveis.setdefault(x.get("nivel") or 0, dict(nivel=x.get("nivel") or 0, nome=x.get("nivel_nome", ""), certas=0, total=0))
        nv["total"] += 1
        nv["certas"] += bool(it.get("certo"))
    estados = {x.no: x for x in NoAluno.objects.filter(aluno=d.aluno)}
    rx = []
    for it in d.itens:
        if it.get("certo"):
            continue
        e = (it.get("etiqueta") or "").strip()
        if e.upper() == "S":
            continue  # distração na conta: não é falta de base
        alvos = [dono(e), it["no"]] if e else [it["no"]]
        for i in alvos:
            if i in por_id and i in estados and estados[i].situacao == "dominado":
                if i not in rx:
                    fila.pedir_rx(d.aluno, i, pedida_por="simulado")
                    rx.append(i)
                break
    d.resultado = dict(plano=plano_, pontos=pontos, nota=round(n, 4), meta=META, meta_pontos=math.ceil(META * len(d.itens) - 1e-9),
                       certas=certas, erradas=erradas, brancos=brancos, total=len(d.itens), tempo=tempo, limite=lim,
                       passou=passou, por_nivel=[niveis[k] for k in sorted(niveis)], revisoes_extras=rx,
                       sessao=fila.sessao_atual(d.aluno))
    d.situacao, d.concluida_em = "concluida", timezone.now()
    # Selo (César, 29/12): nó que ele acertou inteiro no simulado, e que não ganhou RX, fica comprovado.
    acertos = {}
    for it in d.itens:
        acertos[it["no"]] = acertos.get(it["no"], True) and bool(it.get("certo"))
    fila.comprovar(d.aluno, [i for i, ok in acertos.items() if ok and i not in rx])
    fila._registrar(d.aluno, "", "simulado", escopo=d.escopo, versao=d.versao, passou=passou, nota=round(n, 4), rx=rx)


def descricao_etiqueta(codigo):
    from .folhas import etiqueta_ferramenta
    from .models import EtiquetasNo
    from .sessao import dono

    codigo = (codigo or "").strip()
    if not codigo:
        return ""
    if codigo.upper() == "S":
        return "distração na conta"
    i = dono(codigo)
    if codigo.endswith("-f") and i in fila._por_id():
        return etiqueta_ferramenta(i)["descricao"]
    e = EtiquetasNo.objects.filter(no=i).first()
    return next((x["descricao"] for x in (e.etiquetas if e else []) if x.get("codigo") == codigo), "")


def gabarito(d):
    """Depois de entregue: certa, marcada, resolução e o erro em que o aluno caiu, questão por questão."""
    from .models import Questao

    if d.situacao != "concluida":
        return []
    qs = {q.pk: q for q in Questao.objects.filter(pk__in=[it["questao"] for it in d.itens]).prefetch_related("alternativa_set")}
    saida = []
    for it in d.itens:
        q = qs.get(it["questao"])
        if not q:
            continue
        alts = sorted(q.alternativa_set.all(), key=lambda a: a.ordem)
        saida.append(dict(questao=q.pk, no=it["no"], certo=bool(it.get("certo")), branco=bool(it.get("branco")),
                          marcada=it.get("marcada"), correta=next((k for k, a in enumerate(alts) if a.correta), None),
                          resolucao=q.resolucao, erro=descricao_etiqueta(it.get("etiqueta")) if not it.get("certo") else ""))
    return saida
