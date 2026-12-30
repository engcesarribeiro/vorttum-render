"""Raio-x dos erros do aluno no método Vortte (César, 29/12: "Os 4", itens 1, 2 e 12 da análise juntos).

Um relatório só, sem IA e sem nota de dificuldade, feito com o que o app já guarda:
- Onde ele trava: nós do mapa dele que ainda não domina e em que já errou (na diagnóstica, num teste ou numa
  folha), do que mais atrapalha para o que menos. "Atrapalha" = quantos nós do mapa dele dependem daquele, pela
  cadeia toda de pré-requisitos; para nó ferramenta, também os nós em cujas folhas a etiqueta dele pode aparecer
  (folhas.ferramentas_do_no). O que ele marcou sai da etiqueta da alternativa errada.
- Por trás dos erros: etiqueta herdada (N02-a numa folha do G01) ou de ferramenta (F03-f) conta para o nó dono,
  e o relatório mostra o nó que está por trás de erros em assuntos diferentes.
- Sabe, mas demora: nós que ele acertou fora do tempo-alvo na diagnóstica ou num teste.
- Os erros que mais se repetem nas últimas 10 sessões (por sessão, nunca por dia) e os que ele já corrigiu.
- Por que agora: uma frase em cada item da sessão, com quantos nós dependem do nó e até 2 nós do edital.

Só lê: não muda nenhum estado. A ordem de estudo continua a do Método (por nível).
"""

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse

from . import fila

JANELA = 10  # sessões
NO_MAXIMO = 5


def _pedidos(alvo_id):
    """Nós que o edital (ou os editais da área) pedem direto."""
    a = fila.alvo(alvo_id) or {}
    concursos = {c["id"]: c for c in fila._concursos()}
    return {x for e in a.get("editais", []) for x in concursos.get(e, {}).get("pedidos", [])}


def contexto(aluno):
    """O que as contas do raio-x e do "por que agora" precisam, calculado uma vez."""
    from . import folhas

    m = fila.mapa_do_aluno(aluno)
    if not m:
        return None
    por_id = fila._por_id()
    nos = [i for i in m.nos if i in por_id]
    no_mapa = set(nos)
    filhos = {}
    for i in nos:
        for p in por_id[i]["pre"]:
            filhos.setdefault(p, set()).add(i)
    depende = {}
    for i in nos:  # cadeia toda, só dentro do mapa do aluno
        visto, pilha = set(), list(filhos.get(i, ()))
        while pilha:
            x = pilha.pop()
            if x in visto:
                continue
            visto.add(x)
            pilha += filhos.get(x, ())
        depende[i] = visto
    for x in nos:  # nó ferramenta: os nós em cujas folhas a etiqueta dele pode aparecer
        for t in folhas.ferramentas_do_no(x):
            if t in no_mapa:
                depende.setdefault(t, set()).add(x)
    return dict(mapa=m, por_id=por_id, nos=nos, depende=depende, pedidos=_pedidos(m.alvo) & no_mapa)


def _nome(ctx, i):
    return ctx["por_id"][i]["nome"]


def exemplos(ctx, i, k=2):
    """Até k nós do edital que dependem de i, na ordem do mapa."""
    dep = ctx["depende"].get(i, set())
    base = [x for x in ctx["nos"] if x in dep and x in ctx["pedidos"]] or [x for x in ctx["nos"] if x in dep]
    return [dict(no=x, nome=_nome(ctx, x)) for x in base[:k]]


def _descricao(codigo):
    from .simulado import descricao_etiqueta

    return descricao_etiqueta(codigo)


def _erradas(aluno):
    """Respostas erradas do método com a etiqueta da alternativa marcada: [(nó da questão, etiqueta, sessão)]."""
    from .models import RespostaMetodo

    return list(RespostaMetodo.objects.filter(aluno=aluno, certo=False).exclude(no="")
                .values_list("no", "alternativa__etiqueta", "sessao"))


def _provas(aluno):
    """Leituras e listas da diagnóstica e dos testes concluídos, da mais antiga para a mais nova."""
    from .models import Diagnostica

    return list(Diagnostica.objects.filter(aluno=aluno, tipo__in=["inicial", "entrada", "nivel"], situacao="concluida")
                .order_by("concluida_em", "pk"))


def relatorio(aluno):
    from .models import NoAluno
    from .sessao import dono

    ctx = contexto(aluno)
    if not ctx:
        return dict(alvo=None)
    por_id, nos = ctx["por_id"], ctx["nos"]
    estados = {n.no: n for n in NoAluno.objects.filter(aluno=aluno, no__in=nos)}
    sit = lambda i: estados[i].situacao if i in estados else "nao_feito"  # noqa: E731
    erradas = _erradas(aluno)
    provas = _provas(aluno)

    # Por nó: quantas vezes errou e a etiqueta própria mais marcada.
    vezes, proprias, por_tras = {}, {}, {}
    for q_no, etq, _ in erradas:
        vezes[q_no] = vezes.get(q_no, 0) + 1
        etq = (etq or "").strip()
        if not etq or etq.upper() == "S":
            continue
        d = dono(etq)
        if d == q_no:
            proprias.setdefault(q_no, {}).setdefault(etq, 0)
            proprias[q_no][etq] += 1
        elif d in por_id:
            x = por_tras.setdefault(d, dict(vezes=0, assuntos=set(), etiquetas={}))
            x["vezes"] += 1
            x["assuntos"].add(q_no)
            x["etiquetas"][etq] = x["etiquetas"].get(etq, 0) + 1
    errou_na_prova, lentos_prova, leituras = set(), set(), {}
    for d in provas:
        r = d.resultado or {}
        errou_na_prova |= set(r.get("fila") or []) | set(r.get("errados") or [])
        lentos_prova |= set(r.get("lentos") or [])
        leituras.update(r.get("leituras") or {})

    def linha(i, extra=None):
        x = por_id[i]
        etq = max(proprias.get(i, {}).items(), key=lambda kv: kv[1])[0] if proprias.get(i) else ""
        return dict(no=i, nome=x["nome"], ramo=x["ramo"], nivel=x["nivel"], erro=_descricao(etq) if etq else x["erro"],
                    etiqueta=etq, vezes=vezes.get(i, 0), atrapalha=len(ctx["depende"].get(i, ())),
                    exemplos=exemplos(ctx, i), ferramenta=bool(x.get("ferramenta")), **(extra or {}))

    def lento(i):
        n = estados.get(i)
        return sit(i) != "dominado" and (i in lentos_prova or bool(n and any(
            p.get("tipo") == "V" and str(p.get("motivo", "")).startswith("lento") for p in (n.passos or []))))

    abertos = [i for i in nos if sit(i) != "dominado" and not lento(i)
               and (vezes.get(i) or i in errou_na_prova or sit(i) == "travado")]
    abertos.sort(key=lambda i: (-len(ctx["depende"].get(i, ())), -vezes.get(i, 0), nos.index(i)))
    trava = [linha(i, dict(situacao=sit(i), leitura=leituras.get(i, ""))) for i in abertos]

    tras = []
    for i, x in por_tras.items():
        if len(x["assuntos"]) < 2:
            continue
        etq = max(x["etiquetas"].items(), key=lambda kv: kv[1])[0]
        tras.append(dict(no=i, nome=por_id[i]["nome"], erro=_descricao(etq), vezes=x["vezes"], assuntos=len(x["assuntos"]),
                         dominado=sit(i) == "dominado"))
    tras.sort(key=lambda t: (-t["assuntos"], -t["vezes"], t["no"]))

    sessao = fila.sessao_atual(aluno)
    recentes = {}
    for q_no, etq, s in erradas:
        etq = (etq or "").strip()
        if s is None or s <= sessao - 1 - JANELA or not etq or etq.upper() == "S":
            continue
        recentes[etq] = recentes.get(etq, 0) + 1
    repetidos = [dict(etiqueta=e, no=dono(e), nome=por_id.get(dono(e), {}).get("nome", ""), erro=_descricao(e), vezes=n)
                 for e, n in sorted(recentes.items(), key=lambda kv: (-kv[1], kv[0]))[:NO_MAXIMO] if n >= 2]

    corrigidos = [i for i in nos if sit(i) == "dominado" and (vezes.get(i) or i in errou_na_prova or i in lentos_prova)]
    selos = dict(diagnostica=0, comprovado=0, fixado=0)
    for i in nos:
        if sit(i) == "dominado":
            selos[estados[i].evidencia or "diagnostica"] += 1
    inicial = next((d for d in reversed(provas) if d.tipo == "inicial"), None)
    diag = None
    if inicial:
        r = inicial.resultado or {}
        diag = dict(total=len(inicial.itens), acertou=len(r.get("dominados") or []), lentos=len(r.get("lentos") or []),
                    errou=len(r.get("fila") or []) - len(r.get("lentos") or []))
    contagem = dict(nao_feito=0, andamento=0, travado=0, dominado=0)
    for i in nos:
        contagem[sit(i)] += 1
    return dict(
        alvo=dict(id=ctx["mapa"].alvo, nome=ctx["mapa"].alvo_nome), total=len(nos), sessao=sessao, janela=JANELA,
        diagnostica=diag, selos=selos, contagem=contagem,
        trava=trava, por_tras=tras[:NO_MAXIMO],
        lentos=[linha(i) for i in nos if lento(i)],
        repetidos=repetidos,
        corrigidos=dict(total=len(corrigidos), nos=[dict(no=i, nome=por_id[i]["nome"]) for i in corrigidos[:NO_MAXIMO]]),
    )


# Por que agora -------------------------------------------------------------------------


def _base_de(ctx, i):
    n = len(ctx["depende"].get(i, ()))
    if not n:
        if i in ctx["pedidos"]:
            return f"{_nome(ctx, i)} cai direto no seu edital."
        return f"{_nome(ctx, i)} faz parte do núcleo que cai em quase toda prova." if ctx["por_id"][i]["camada"] == 1 else ""
    ex = exemplos(ctx, i)
    nomes = " e ".join(x["nome"] for x in ex)
    return f"{_nome(ctx, i)} é base de {n} nó{'s' if n > 1 else ''} do seu mapa" + (f", entre eles {nomes}." if nomes else ".")


def por_que(ctx, it):
    """A frase "por que agora" de um item da sessão (pomodoro de revisão ou de nó novo)."""
    t, i = it.get("tipo"), it.get("no")
    if t == "V" and str(it.get("motivo", "")).startswith("lento"):
        return "Você acertou este nó na prova, mas passou do tempo. Este treino vem antes da folha C."
    if t == "V":
        return "Você bateu os acertos, mas passou do tempo na última folha. Este treino vem antes da próxima."
    if t == "M":
        return "Reforço do erro que mais apareceu na sua última folha deste nó."
    if t in ("RX", "RX_proprio"):
        return "Revisão extra: um erro seu veio deste nó. Passou, ele volta ao calendário de revisões."
    if t == "R":
        return f"Revisão {it.get('revisao', '')} para não perder o que você já domina.".replace("  ", " ")
    if t == "R_nivel":
        return f"Revisão do nível {it.get('nivel')}: os nós que você acertou na diagnóstica, misturados."
    if t == "desvio" and str(it.get("motivo", "")).startswith("lento"):
        return "Primeiro o treino de velocidade no pomodoro 1. " + _base_de(ctx, i) if i in ctx["por_id"] else ""
    if t in ("folha", "desvio") and i in ctx["por_id"]:
        refaz = it.get("versao") not in (None, "", "original")
        return (("Folha nova do mesmo nó, com questões diferentes. " if refaz else "") + _base_de(ctx, i)).strip()
    if t == "teste_nivel":
        return f"Você dominou todos os nós do nível {it.get('nivel')}. O teste confere tudo junto, misturado."
    if t == "teste_entrada":
        return f"Antes do nível {it.get('nivel')}: o que você já souber entra dominado e você não perde tempo com ele."
    return ""


def explicar(aluno, sessao):
    """Põe o "por que agora" nos itens da sessão que vai para a tela (só leitura)."""
    if sessao.get("falta"):
        return sessao
    ctx = contexto(aluno)
    if not ctx:
        return sessao
    from .teoria import nos_publicados

    publicados = nos_publicados()
    for it in (sessao.get("revisao") or {}).get("itens", []):
        it["por_que"] = por_que(ctx, it)
    no = sessao.get("no")
    if no:
        no["por_que"] = por_que(ctx, no)
        no["teoria"] = no.get("no") in publicados  # botão "Ver a teoria" (core/teoria.py)
    return sessao


@login_required
def rota(r):
    if r.method != "GET":
        return JsonResponse(dict(erro="só leitura"), status=405)
    return JsonResponse(relatorio(r.user))
