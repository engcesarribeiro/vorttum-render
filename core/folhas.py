"""Folhas do método Vortte geradas pela IA sob demanda (fila do aluno, passo 5). Decisões do César, 26/12.

Cada questão nasce com nó, folha, etiqueta de erro por alternativa e tempo-alvo. O banco antigo
não é marcado. A folha é guardada (FolhaGerada + Lote "metodo") e reaproveitada por todos os
alunos; a IA só gera de novo quando precisa de questões novas (P1, P2, outra rodada de revisão,
mini-folha, P3 sob medida). O app gera uma folha à frente: quando o aluno está na A, já pede a B.

Sem régua de dificuldade (o César extinguiu a régua em 26/12: "Não tem como medir a dificuldade de
uma questão com uma fórmula"). A folha é definida pelo que a questão tem, e a conferência confere
isso: outra chamada da IA resolve cada questão de novo, sem ver o gabarito, e marca o que a questão
tem; o app só confere a presença, sem nota. Gabarito que não bate ou marca que falta: a questão é
escrita de novo, até RODADAS vezes. Sobrou gabarito errado, a folha não sai; sobrou só marca
faltando, a questão fica e o caso é anotado na conferência do lote.
- A, guiada pelo erro típico do nó: movimento exposto, dados limpos, 1 passo, sem armadilha.
- B: o mesmo movimento, com distrator plausível; as alternativas erradas são os erros típicos.
- C: enunciado de banca, com contexto e dado sobrando (ou outra condição a filtrar), e 30% de
  questões dos nós anteriores. O pedido cita os 1 ou 2 mecanismos de dificuldade do nó de cada questão
  (coluna mecanismo_no do mapa 352k, César 28/12: "Faz isso na C"); A e B não levam mecanismo. O aluno
  não vê nem escolhe mecanismos.
- R segue o tipo de cada vaga; M e D seguem a A (erro típico); T segue a C; P1, P2 e P3, a folha delas.
O teto diário de gasto (core/gasto.py) vale aqui: estourou, a folha fica na fila e o worker tenta
de novo depois. Limite por aluno (achado M4 da auditoria): cada folha nova lembra quem a pôs na fila
(pedida_por) e o gasto dela conta no teto do dia desse aluno. Quem passou do teto dele ou já pôs
IA_FOLHAS_ALUNO_DIA folhas novas no dia (padrão 60) não põe outra na fila até a meia-noite; a
folha que já existe continua servindo. As questões do método ficam sem nível (Questao.nivel vazio).

No app as folhas A e B também têm alternativas (5, uma certa), porque é a alternativa marcada
que diz a etiqueta do erro e deixa a correção automática.

Etiquetas: próprias do nó (EtiquetasNo, 2 ou 3, o erro típico do mapa quebrado nas variantes,
códigos G01-a, G01-b...), herdadas (até 3, a primeira etiqueta de cada pré-requisito direto) e de
ferramenta (César, 27/12: código N05-f, F03-f..., uma por nó ferramenta do mapa 352j que o aluno já
passou: nível até o do nó, sem ser o próprio nó, sem depender dele e sem já estar nas herdadas). A
de ferramenta vale mesmo sem seta no mapa: errar a soma de frações numa probabilidade é F03-f, e a
regra de falha manda o aluno para a RX do F03. Sai do mapa, sem chamar a IA.
S = erro sem etiqueta (distração na conta), não entra no diagnóstico.
"""

import contextlib
import contextvars
import json
import math
import os
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from . import fila

POMODORO = 25 * 60
RODADAS = 2  # vezes que a IA reescreve as questões reprovadas na conferência
REGRA = dict(A="A", B="B", C="C", M="A", D="A", T="C")  # o que a conferência exige em cada folha
MARCAS = dict(
    erro_tipico="a questão é guiada pelo erro típico do nó: o movimento em que o aluno costuma errar fica exposto",
    um_passo="resolve-se com 1 passo do nó",
    dados_limpos="nenhum dado ou texto sobrando",
    armadilha="tem pegadinha no enunciado",
    distrator="pelo menos uma alternativa errada é plausível e vem de um erro típico",
    contexto="enunciado de banca: uma situação contextualizada, não a conta solta",
    dado_sobrando="tem dado sobrando ou outra condição que o aluno precisa filtrar",
)
EXIGE = dict(  # marca: valor exigido
    A=dict(erro_tipico=True, um_passo=True, dados_limpos=True, armadilha=False),
    B=dict(erro_tipico=True, distrator=True),
    C=dict(contexto=True, dado_sobrando=True),
)
POR_CHAMADA = 12  # questões por chamada à IA (folha A de 66 questões vira 6 chamadas)
PRAZO = timedelta(minutes=30)  # "gerando" parado há mais que isso volta para a fila
FATOR = dict(A=0.5, B=0.75, C=1.0, R=0.75, M=0.5, D=1.0, T=1.0, P3=1.0)
COMO = dict(
    A="Folha A, guiada pelo erro típico do nó: cada questão expõe o movimento em que o aluno costuma errar, com dados "
      "limpos (nada sobrando), 1 passo do nó e sem armadilha. Blocos de 4 a 6 questões, cada bloco com um elemento novo; "
      "a 1ª questão de cada bloco é semi-resolvida (o enunciado mostra o começo e pede o passo do meio); as marcadas "
      "como mistura juntam os blocos.",
    B="Folha B: o mesmo movimento da A, agora com distrator plausível. As alternativas erradas são os erros típicos do "
      "nó (pelo menos uma bem convincente). As marcadas como armadilha caçam uma etiqueta (a situação induz exatamente "
      "aquele erro).",
    C="Folha C, banca: enunciado com cara de prova de concurso, com contexto (uma situação, não a conta solta) e dado "
      "sobrando ou outra condição que o aluno precisa filtrar. 5 alternativas, cada errada vinda de um erro com "
      "etiqueta. As questões marcadas com outro nó são daquele pré-requisito, misturadas sem avisar.",
    R="Folha R, revisão: questões do tipo marcado (A mecânica, B contexto, C banca), misturadas e sem exemplo "
      "resolvido. Juntas, cobrem todas as etiquetas próprias do nó.",
    M="Mini-folha M: 5 questões de uma etiqueta só, para o aluno corrigir aquele erro. O exemplo resolvido vai na "
      "teoria.",
    D="Questões da prova diagnóstica e do teste de entrada: cada uma feita para pegar o erro típico do nó, no "
      "tempo-alvo: quem tem o erro cai numa alternativa errada.",
    T="Questões do teste de nível: tipo C (banca) só deste nó.",
    P3="P3 sob medida: folha nova do mesmo tipo da folha em que o aluno travou, mirando os erros que ele mais "
       "cometeu (etiquetas abaixo). Comece mais devagar e suba até o nível da folha.",
)


# Plano da folha ------------------------------------------------------------------------


def _t(no):
    return fila._por_id()[no]["tempo"] or 60


def quantas(no, tipo, base=None):
    """Quantas questões a folha tem (25 min ÷ tempo por questão, arredondado para baixo)."""
    if tipo == "R":
        return 5 if _t(no) >= fila.NO_LONGO else 10
    if tipo == "M":
        return 5
    if tipo in ("D", "T"):
        return 2
    return int(POMODORO // (FATOR[base or tipo] * _t(no)))


def _do_nivel_anterior(por_id, no):
    """Nós do nível Kumon anterior ao do nó, na ordem do mapa (vazio no nível 1)."""
    nivel = por_id[no].get("nivel") or 0
    return [i for i, x in por_id.items() if nivel > 1 and x.get("nivel") == nivel - 1]


def vagas(no, tipo, versao=0, base=None):
    """Uma vaga por questão: {posicao, no, papel}."""
    por_id = fila._por_id()
    n = quantas(no, tipo, base)
    folha = base or tipo
    pres = por_id[no]["pre"]
    saida = []
    if folha == "A":
        corte = n - math.ceil(0.2 * n)
        saida = [dict(no=no, papel="bloco" if i < corte else "mistura") for i in range(n)]
    elif folha == "B":
        armadilhas = round(0.3 * n)
        posicoes = {int(k * n / armadilhas + n / (2 * armadilhas)) for k in range(armadilhas)} if armadilhas else set()
        saida = [dict(no=no, papel="armadilha" if i in posicoes else "direta") for i in range(n)]
    elif folha == "C":
        # 30% de nós já dominados: os pré-requisitos diretos; nó sem pré-requisito tira dos nós do nível
        # Kumon anterior (V16, César: "Aplico as 5"), que o aluno fecha antes de chegar a este nível.
        fonte = pres or _do_nivel_anterior(por_id, no)
        de_pre = round(0.3 * n) if fonte else 0
        outros = [fonte[k % len(fonte)] for k in range(de_pre)]
        passo = n / de_pre if de_pre else 0
        posicoes = {int(k * passo + passo / 2) for k in range(de_pre)}
        it = iter(outros)
        saida = [dict(no=next(it) if i in posicoes else no, papel="banca") for i in range(n)]
    elif folha == "R":
        # 3 do tipo A, 4 do B e 3 do C no nó curto; 1, 2 e 2 no longo; misturadas
        tipos = "ABCBACBACB" if n == 10 else "ABCBC"
        saida = [dict(no=no, papel=f"tipo {x}") for x in tipos]
    else:
        saida = [dict(no=no, papel=tipo) for _ in range(n)]
    for i, v in enumerate(saida, 1):
        v["posicao"] = i
        v["regra"] = v["papel"][-1] if folha == "R" else REGRA.get(folha, "A")
    return saida


# Etiquetas ------------------------------------------------------------------------------


def prompt_etiquetas(no):
    x = fila._por_id()[no]
    return f"""Você monta o método Vortte de matemática para concursos (nível médio). Para o nó abaixo, quebre o erro típico
em 2 ou 3 variantes de erro, distintas e reconhecíveis pela resposta errada que o aluno dá.
Nó {no}: {x['nome']}
Erro típico do mapa: {x['erro']}
Retorne somente JSON válido, sem markdown, com códigos {no}-a, {no}-b e, se houver, {no}-c:
{{"etiquetas":[{{"codigo":"{no}-a","descricao":"frase curta: o que o aluno faz de errado"}}]}}"""


def _validador_etiquetas(no):
    def validar(d):
        e = d.get("etiquetas") if isinstance(d, dict) else None
        if not isinstance(e, list) or not 2 <= len(e) <= 3:
            raise ValueError("devia ter 2 ou 3 etiquetas")
        for k, x in enumerate(e):
            if x.get("codigo") != f"{no}-{'abc'[k]}" or not str(x.get("descricao") or "").strip():
                raise ValueError("etiqueta fora do formato")

    return validar


def etiquetas(no):
    """Etiquetas próprias do nó; gera uma vez com a IA e guarda."""
    from .ia import gerar_material
    from .models import EtiquetasNo

    e = EtiquetasNo.objects.filter(no=no).first()
    if e:
        return e.etiquetas
    d = gerar_material(prompt_etiquetas(no), validador=_validador_etiquetas(no))
    lista = [dict(codigo=x["codigo"], descricao=str(x["descricao"]).strip()[:300]) for x in d["etiquetas"]]
    EtiquetasNo.objects.get_or_create(no=no, defaults=dict(etiquetas=lista))
    return lista


def _depois(por_id, no):
    """Todos os nós que dependem deste, direta ou indiretamente."""
    visto, pilha = set(), list(por_id[no]["depois"])
    while pilha:
        i = pilha.pop()
        if i not in visto:
            visto.add(i)
            pilha += por_id[i]["depois"]
    return visto


def ferramentas_do_no(no):
    """Nós ferramenta que podem aparecer como erro numa folha do nó, na ordem do mapa: nível até o do nó,
    sem ser o próprio nó, sem depender dele e sem já ter etiqueta herdada (pré-requisito direto)."""
    por_id = fila._por_id()
    x = por_id[no]
    fora = {no, *x["pre"][:3], *_depois(por_id, no)}
    return [i for i, n in por_id.items() if n.get("ferramenta") and i not in fora and (n["nivel"] or 0) <= (x["nivel"] or 0)]


def etiqueta_ferramenta(i):
    n = fila._por_id()[i]
    return dict(codigo=f"{i}-f", descricao=f"erro na conta de base do nó ferramenta {i} ({n['nome']}): {n['erro']}")


def etiquetas_da_folha(no):
    """(próprias, herdadas): herdadas = a primeira etiqueta de cada pré-requisito direto, até 3, mais as
    de ferramenta (ferramentas_do_no)."""
    proprias = etiquetas(no)
    herdadas = [etiquetas(p)[0] for p in fila._por_id()[no]["pre"][:3]]
    herdadas += [etiqueta_ferramenta(i) for i in ferramentas_do_no(no)]
    return proprias, herdadas


# Prompt da folha --------------------------------------------------------------------------


def _base(f):
    """Tipo de folha que define o tempo por questão (P3 segue a folha em que travou)."""
    return f.contexto.get("folha") if f.tipo == "P3" else None


def mecanismos_banca(lote_vagas):
    """Trecho do pedido com os mecanismos do nó de cada questão tipo C (C, T, P3 da C e vagas tipo C da R).
    Vazio se o pedaço não tem questão tipo C."""
    from .mapa import mecanismos

    por_id, cat = fila._por_id(), mecanismos()
    nos = []
    for v in lote_vagas:
        if v.get("regra") == "C" and v["no"] not in nos:
            nos.append(v["no"])
    linhas = []
    for i in nos:
        ms = [m for m in por_id[i].get("mecanismos") or [] if m in cat]
        if ms:
            linhas.append(f"- {i}: " + "; ".join(f"{cat[m]['nome']} ({cat[m]['definicao'].rstrip('.')})" for m in ms))
    if not linhas:
        return ""
    return ("\nMecanismos de dificuldade das questões de banca: é com eles que a banca dificulta este assunto. Em cada "
            "questão de banca, monte a situação para que resolver exija o mecanismo do nó da questão (um, ou os dois "
            "juntos, se couber no tempo), além do contexto e do dado sobrando. Não diga o nome do mecanismo no "
            "enunciado nem na resolução.\n" + "\n".join(linhas))


def prompt_folha(f, lote_vagas, proprias, herdadas, original=None, trocas=None):
    from .ia import ESCRITA, FORMATO_RESOLUCAO

    por_id = fila._por_id()
    x = por_id[f.no]
    base = _base(f) or f.tipo
    t = _t(f.no)
    seg = round(FATOR.get(base, 1.0) * t)
    nos = sorted({v["no"] for v in lote_vagas})
    info = "\n".join(f"- {i}: {por_id[i]['nome']} (erro típico: {por_id[i]['erro']})" for i in nos)
    codigos = [e["codigo"] for e in proprias + herdadas]
    lista_et = "\n".join(f"- {e['codigo']}: {e['descricao']}" for e in proprias + herdadas)
    ferramenta = ""
    if any(c.endswith("-f") for c in codigos):
        ferramenta = ("\nAs etiquetas terminadas em -f são de nós ferramenta, contas de base que aparecem em todo assunto. Use "
                      "quando a alternativa errada nasce de errar a regra dessa conta dentro da questão (somar frações sem "
                      "igualar os denominadores numa probabilidade, trocar o sinal, calcular mal a porcentagem), mesmo que o "
                      "assunto da questão seja outro. Distração na conta continua S.")
    extra = mecanismos_banca(lote_vagas)
    if f.tipo == "M":
        extra += f"\nTodas as questões caçam a etiqueta {f.etiqueta}: as alternativas erradas vêm desse erro (as que não couberem nele, S)."
    if f.tipo == "P3":
        extra += f"\nErros do aluno, da folha em que travou: {json.dumps(f.contexto.get('erros', {}), ensure_ascii=False)}."
    if trocas:
        extra += "\nEstas vagas substituem questões reprovadas na conferência. Escreva questões NOVAS, sem repetir o problema:\n" + \
            "\n".join(f"Vaga {v['posicao']}: {m}" for v, m in zip(lote_vagas, trocas))
    if original:
        nome = f"P{f.versao}" if f.versao <= 2 else f"versão nova {f.versao}"
        extra += ("\nEsta é a paralela %s: mesmos tipos na mesma ordem das questões originais abaixo, com números e situações "
                  "trocados (não copie nenhuma).\n" % nome) + "\n".join(f"Original {k}: {q}" for k, q in enumerate(original, 1))
    return f"""Você é professor da Vortte e escreve em português do Brasil uma folha do método Vortte de matemática para
concursos de nível médio. Nó principal {f.no}: {x['nome']}.
{COMO[f.tipo if f.tipo in COMO else base]}
Tempo por questão: {seg} s (tempo-alvo do nó: {t} s). Cada questão tem que caber nesse tempo para quem domina o nó.
Nós desta folha:
{info}
Etiquetas de erro que você pode usar:
{lista_et}
- S: erro de distração na conta ou outro erro sem etiqueta{ferramenta}{extra}

Regras de cada questão: autoral e inédita; 5 alternativas distintas, exatamente uma certa. Resolva primeiro, escreva a
alternativa certa com o valor exato e só depois as erradas. Cada alternativa errada é o resultado de um erro: em
"etiquetas", uma por alternativa na mesma ordem, null na certa e, nas erradas, o código do erro que leva a ela
({', '.join(codigos)} ou S). "no" é o nó que a questão testa. "mecanismos" e "dimensoes" são listas curtas do que a
questão exige. Não dê nível de dificuldade.
{ESCRITA}{FORMATO_RESOLUCAO}
"teoria" é {'o exemplo resolvido que abre a folha, curto' if f.tipo in ('A', 'M') else 'uma linha dizendo o que a folha treina'}.
Retorne somente JSON válido, sem markdown, com exatamente {len(lote_vagas)} questões na ordem das vagas; correta é índice de 0 a 4:
{{"teoria":"...","questoes":[{{"posicao":1,"no":"{f.no}","conteudo":"{x['nome']}","enunciado":"...","opcoes":["a","b","c","d","e"],"correta":0,"etiquetas":[null,"{codigos[0] if codigos else 'S'}","S","S","S"],"resolucao":"...","mecanismos":["..."],"dimensoes":["..."],"figura":null}}]}}
Vagas: {json.dumps(lote_vagas, ensure_ascii=False)}"""


def _validador_folha(lote_vagas, codigos):
    from .models import validar

    def checar(d):
        qs = d.get("questoes") if isinstance(d, dict) else None
        if not isinstance(qs, list) or len(qs) != len(lote_vagas):
            raise ValueError(f"a IA devia escrever {len(lote_vagas)} questões")
        for q, v in zip(qs, lote_vagas):
            q["no"] = v["no"]  # o nó da vaga é do plano, não da IA
            q["nivel"], q["regra"] = None, v["regra"]  # sem régua: questão do método fica sem nível
            # Nem nível pedido nem notas da régua (achado V32 da quinta auditoria): com notas a questão era gravada
            # como "medida" pela régua extinta.
            q.pop("nivel_solicitado", None)
            q.pop("notas", None)
            q.pop("justificativa", None)
            q.setdefault("conteudo", fila._por_id()[v["no"]]["nome"])
            q.setdefault("figura", None)
            limpar_etiquetas(q, codigos)
        teoria = str(d.get("teoria") or "").strip() or "Folha do método Vortte."
        validar(dict(plano="-", listas=[dict(titulo="-", teoria=teoria, questoes=qs)]))

    return checar


def limpar_etiquetas(q, codigos):
    """Uma etiqueta por alternativa, vazia na certa; código fora da lista vira S."""
    e = q.get("etiquetas")
    if not isinstance(e, list) or len(e) != len(q.get("opcoes") or []):
        raise ValueError("etiquetas fora do formato")
    q["etiquetas"] = [None if k == q["correta"] else (x if x in codigos else "S") for k, x in enumerate(e)]


# Conferência sem régua ----------------------------------------------------------------


def _conferir_ligada():
    from .conferencia import ligada

    return ligada()


def prompt_conferir_folha(qs, etiquetas=()):
    from .ia import ESCRITA

    blocos = []
    for n, q in enumerate(qs, 1):
        opcoes = "\n".join(f"{'ABCDE'[i]}) {t}" for i, t in enumerate(q["opcoes"]))
        x = fila._por_id()[q["no"]]
        blocos.append(f"Questão {n} (nó {q['no']}: {x['nome']}; erro típico: {x['erro']})\n{q['enunciado']}\n{opcoes}")
    marcas = "\n".join(f'- "{k}": {v}' for k, v in MARCAS.items())
    exemplo = json.dumps({k: False for k in MARCAS})
    lista_et = "\n".join(f"  - {e['codigo']}: {e['descricao']}" for e in etiquetas)
    erros = ""
    if lista_et:
        # Achado Q19 da auditoria de 30/12: a etiqueta de cada alternativa errada decide a regra de falha (mini-folha,
        # RX do nó anterior), e só a letra era conferida. O revisor diz, sem ver as do autor, de que erro vem cada uma.
        erros = f"""- em "erros", uma por alternativa, na mesma ordem: null na correta e, em cada errada, o código do erro que leva
  àquele valor, desta lista, ou "S" se ela não vem de nenhum deles (distração ou valor sem erro reconhecível):
{lista_et}
"""
    return f"""Você é revisor de questões de matemática de concursos. Antes de as questões abaixo irem para os alunos,
resolva cada uma do zero, refazendo as contas, sem confiar no autor.
Para cada questão:
- em "letra", a única alternativa correta (A a E); se nenhuma ou mais de uma estiver certa, ou faltar dado, use null e
  explique em "problema", numa frase;
- em "marcas", diga true ou false para cada item, olhando só a questão como ela está:
{marcas}
{erros}{ESCRITA}
Retorne somente JSON válido, sem markdown, uma resposta por questão, na mesma ordem:
{{"respostas":[{{"questao":1,"valor":"...","letra":"A","problema":"","marcas":{exemplo}{', "erros":[null,"S","S","S","S"]' if lista_et else ''}}}]}}

""" + "\n\n".join(blocos)


def _validador_conferir(qs):
    def validar(d):
        r = d.get("respostas") if isinstance(d, dict) else None
        if not isinstance(r, list) or len(r) != len(qs):
            raise ValueError("a conferência não respondeu todas as questões")
        for x, q in zip(r, qs):
            letra = x.get("letra") if isinstance(x, dict) else 0
            if letra is not None and (not isinstance(letra, str) or letra.strip().upper() not in "ABCDE"[: len(q["opcoes"])]):
                raise ValueError(f"letra inválida na conferência: {letra!r}")
            m = x.get("marcas")
            if not isinstance(m, dict) or any(not isinstance(m.get(k), bool) for k in MARCAS):
                raise ValueError("marcas fora do formato")

    return validar


def motivo(q, resposta):
    """None se a questão passou; senão o que falhou (gabarito ou marca que falta)."""
    letra = (resposta.get("letra") or "").strip().upper()
    certa = "ABCDE"[q["correta"]]
    if not letra:
        return "gabarito", "nenhuma alternativa certa ou mais de uma: " + str(resposta.get("problema") or "sem detalhe")[:300]
    if letra != certa:
        return "gabarito", f"a conferência chegou em {letra} ({str(resposta.get('valor') or '')[:120]}), o gabarito dizia {certa}"
    faltam = [k for k, v in EXIGE[q["regra"]].items() if resposta["marcas"].get(k) is not v]
    if faltam:
        return "marca", "faltou: " + "; ".join(MARCAS[k] if EXIGE[q["regra"]][k] else "não pode ter: " + MARCAS[k] for k in faltam)
    return None


def conferir_etiquetas(q, erros):
    """A etiqueta do autor só fica quando o revisor chegou no mesmo erro; senão a alternativa vira S, que não manda o
    aluno para mini-folha nem RX (achado Q19). Devolve quantas trocou. Sem a lista do revisor, não mexe."""
    e = q.get("etiquetas")
    if not isinstance(erros, list) or not isinstance(e, list) or len(erros) != len(e):
        return 0
    trocadas = 0
    for k, (autor, revisor) in enumerate(zip(e, erros)):
        if autor and autor != "S" and revisor != autor:
            e[k] = "S"
            trocadas += 1
    return trocadas


def conferir_folha(f, vagas_, qs, proprias, herdadas, codigos, resumo, reescrever=None):
    """Confere gabarito e marcas de um pedaço da folha e troca as reprovadas, até RODADAS vezes.
    reescrever(vagas, motivos) escreve as questões novas (o simulado tem pedido próprio); sem ele, o da folha."""
    from .ia import gerar_material

    resumo["conferidas"] += len(qs)
    if not _conferir_ligada():
        return qs
    pendentes = list(range(len(qs)))
    for rodada in range(RODADAS + 1):
        r = gerar_material(prompt_conferir_folha([qs[i] for i in pendentes], proprias + herdadas),
                           validador=_validador_conferir([qs[i] for i in pendentes]), esforco=_esforco())
        falhas = {}
        for i, x in zip(pendentes, r["respostas"]):
            m = motivo(qs[i], x)
            if m:
                falhas[i] = m
            qs[i]["marcas"] = x["marcas"]
            resumo["etiquetas_trocadas"] = resumo.get("etiquetas_trocadas", 0) + conferir_etiquetas(qs[i], x.get("erros"))
        if not falhas:
            break
        if rodada == RODADAS:
            erradas = {i: m for i, (t, m) in falhas.items() if t == "gabarito"}
            # Questão que continua com o gabarito reprovado sai da folha, e o resto fica (achado Q15 da auditoria de
            # 30/12: antes uma questão jogava fora a folha inteira, até 66 questões e 18 chamadas). A folha só cai
            # quando não sobra nada ou quando sai mais de 1 em cada 10 do pedaço; o simulado tem tamanho fixo e cai.
            descarta = bool(erradas) and not reescrever and len(erradas) < len(qs) and len(erradas) <= max(1, len(qs) // 10)
            if erradas and not descarta:
                from .conferencia import ConferenciaReprovada

                raise ConferenciaReprovada("; ".join(f"vaga {vagas_[i]['posicao']}: {m}" for i, m in sorted(erradas.items()))[:1500])
            resumo["sem_marca"] += [dict(vaga=vagas_[i]["posicao"], motivo=m) for i, (t, m) in sorted(falhas.items()) if t != "gabarito"]
            if erradas:
                resumo.setdefault("descartadas", [])
                resumo["descartadas"] += [dict(vaga=vagas_[i]["posicao"], motivo=m) for i, m in sorted(erradas.items())]
                qs = [q for i, q in enumerate(qs) if i not in erradas]
            break
        pendentes = sorted(falhas)
        sub = [vagas_[i] for i in pendentes]
        motivos = [falhas[i][1] for i in pendentes]
        if reescrever:
            novas = reescrever(sub, motivos)
        else:
            novas = gerar_material(prompt_folha(f, sub, proprias, herdadas, trocas=motivos),
                                   validador=_validador_folha(sub, codigos))["questoes"]
        for i, nova in zip(pendentes, novas):
            qs[i] = nova
        resumo["refeitas"] += len(pendentes)
    return qs


def _esforco():
    import os

    return os.getenv("IA_CONFERENCIA_ESFORCO", "high")


# Fila de geração -----------------------------------------------------------------------


FOLHAS_POR_DIA = 60


def folhas_por_dia():
    """Folhas novas que um aluno pode pôr na fila por dia (IA_FOLHAS_ALUNO_DIA; 0 desliga o limite)."""
    try:
        return max(int(os.getenv("IA_FOLHAS_ALUNO_DIA", "") or FOLHAS_POR_DIA), 0)
    except ValueError:
        return FOLHAS_POR_DIA


def pode_pedir_folha(aluno):
    """O aluno ainda pode pôr folha nova na fila hoje?"""
    from .gasto import aluno_atingiu
    from .models import FolhaGerada

    if aluno_atingiu(aluno):
        return False
    limite = folhas_por_dia()
    if not limite:
        return True
    inicio = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
    return FolhaGerada.objects.filter(pedida_por=aluno, criada__gte=inicio).count() < limite


ESPERA_ERRO = timedelta(minutes=10)  # folha que deu erro só volta para a fila depois disso
ERROS_POR_DIA = 3  # folhas com erro da mesma chave em 24 h: depois disso, só no dia seguinte
PREFIXO_QUEDA = "[queda da IA] "  # erro de rede do provedor: não conta nos 3 por dia (achado Q14)
# Quedas têm limite próprio (achado V6 da quinta auditoria, 30/12): um pedaço que sempre estoura o tempo refazia a folha
# a cada 10 min o dia todo. Com QUEDAS_ESPERA quedas da mesma chave em 24 h, a próxima folha espera ESPERA_QUEDA depois
# da última (nem o "Tentar de novo" passa na frente); com QUEDAS_POR_DIA, só no dia seguinte.
QUEDAS_ESPERA = 3
ESPERA_QUEDA = timedelta(hours=1)
QUEDAS_POR_DIA = 6


def assumir(f, por):
    """Folha na fila de quem passou do teto dele: o worker não gera. Outro aluno que precisa dela assume."""
    from .gasto import aluno_atingiu
    from .models import FolhaGerada

    pk = getattr(por, "pk", por)
    if (pk and f.situacao == "pendente" and f.pedida_por_id and f.pedida_por_id != pk
            and aluno_atingiu(f.pedida_por_id) and not aluno_atingiu(pk)):
        FolhaGerada.objects.filter(pk=f.pk).update(pedida_por_id=pk)
        f.pedida_por_id = pk
    return f


def _viva(chave):
    from .models import FolhaGerada

    return FolhaGerada.objects.filter(**chave).exclude(situacao="erro").first()


def ativa_ou_nova(chave, criar, por=None, forcar=False):
    """A folha da chave que já existe (pronta, na fila ou gerando) ou a nova que `criar()` põe na fila.

    Folha com erro não volta para a fila a cada consulta da tela (achado M12 da auditoria de 28/12): a
    seguinte só entra ESPERA_ERRO depois do último erro (com `forcar`, o toque em Começar, na hora) e no
    máximo ERROS_POR_DIA por chave em 24 h. Até lá volta a própria folha com erro (situacao "erro").
    Dois pedidos ao mesmo tempo não criam duas folhas (achado B16): a restrição folha_ativa_unica barra a
    segunda e quem perdeu usa a do outro."""
    from django.db import IntegrityError

    from .models import FolhaGerada

    f = _viva(chave)
    if f:
        return assumir(f, por)
    agora = timezone.now()
    erros = FolhaGerada.objects.filter(**chave, situacao="erro", atualizada__gte=agora - timedelta(days=1))
    ultima = erros.order_by("-atualizada", "-pk").first()
    de_conteudo = erros.exclude(erro__startswith=PREFIXO_QUEDA).count()
    quedas = erros.filter(erro__startswith=PREFIXO_QUEDA).count()
    if ultima and (de_conteudo >= ERROS_POR_DIA or quedas >= QUEDAS_POR_DIA
                   or (quedas >= QUEDAS_ESPERA and ultima.atualizada > agora - ESPERA_QUEDA)
                   or (not forcar and ultima.atualizada > agora - ESPERA_ERRO)):
        return ultima
    from .limites import travar_aluno

    try:
        with transaction.atomic():
            if por is not None:
                travar_aluno(por)  # conta as folhas do dia e cria sem outro pedido do aluno no meio (achado B6)
                if not pode_pedir_folha(por):
                    return FolhaGerada(**chave, situacao="limite")
            return criar()
    except IntegrityError:
        f = _viva(chave)
        if f is None:
            raise
        return f


_URGENTE = contextvars.ContextVar("folha_urgente", default=False)
_FORCAR = contextvars.ContextVar("folha_forcar", default=False)


@contextlib.contextmanager
def forcando():
    """O aluno tocou em "Tentar de novo" na folha que a IA não conseguiu preparar: a folha com erro volta para a fila
    na hora, sem esperar (achado Q68 da auditoria de 30/12). O limite de erros por dia continua valendo."""
    token = _FORCAR.set(True)
    try:
        yield
    finally:
        _FORCAR.reset(token)


@contextlib.contextmanager
def urgentes():
    """As folhas pedidas dentro do bloco são esperadas na tela agora: o worker gera antes das que vão uma à frente
    (achado Q17 da auditoria de 30/12: a fila era só por ordem de chegada)."""
    token = _URGENTE.set(True)
    try:
        yield
    finally:
        _URGENTE.reset(token)


@contextlib.contextmanager
def _a_frente():
    token = _URGENTE.set(False)
    try:
        yield
    finally:
        _URGENTE.reset(token)


def garantir(no, tipo, versao=0, numero=0, etiqueta="", aluno=None, contexto=None, por=None, forcar=False):
    """A folha pedida: a que já existe (pronta, na fila ou gerando) ou uma nova na fila do worker.

    `por` é o aluno que pede (o gasto da geração conta no teto dele). Se ele já chegou no limite do
    dia, a folha nova não entra na fila: volta uma folha não gravada com situacao "limite". Folha que
    deu erro há pouco volta como está (situacao "erro"), ver ativa_ou_nova."""
    from .models import FolhaGerada

    chave = dict(no=no, tipo=tipo, versao=versao, numero=numero, etiqueta=etiqueta, alvo="", aluno=aluno if tipo == "P3" else None)
    urgente = _URGENTE.get()
    f = ativa_ou_nova(chave, lambda: FolhaGerada.objects.create(
        **chave, contexto=contexto or {}, pedida_por=por if por is not None else None, urgente=urgente), por,
        forcar or _FORCAR.get())
    if urgente and f.pk and f.situacao == "pendente" and not f.urgente:
        FolhaGerada.objects.filter(pk=f.pk).update(urgente=True)
        f.urgente = True
    return f


def questoes(f):
    """Ids das questões da folha pronta, na ordem."""
    from .models import Posicao

    if not f or f.situacao != "pronta":
        return []
    return list(Posicao.objects.filter(lista__lote=f.lote).order_by("lista__ordem", "ordem").values_list("questao_id", flat=True))


def _proxima(so_urgentes=False):
    from .gasto import alunos_no_teto
    from .models import FolhaGerada

    FolhaGerada.objects.filter(situacao="gerando", atualizada__lt=timezone.now() - PRAZO).update(
        situacao="pendente", atualizada=timezone.now())
    # P3 de quem passou do teto dele espera a meia-noite. As outras folhas servem a todos os alunos e não contam no
    # teto de quem pediu (achado Q13 da auditoria de 30/12: as 43 folhas D da diagnóstica do 1º aluno paravam no meio).
    qs = FolhaGerada.objects.filter(situacao="pendente").exclude(tipo="P3", pedida_por__in=alunos_no_teto())
    if so_urgentes:
        qs = qs.filter(urgente=True)
    return qs.order_by("-urgente", "criada").first()


def passo(so_urgentes=False):
    """Gera a próxima folha da fila (worker). Devolve a folha ou None se a fila está vazia. Com so_urgentes, só as que
    um aluno espera na tela agora."""
    from .gasto import TetoIAAtingido, atingido
    from .models import FolhaGerada

    if atingido(metodo=True):  # teto do dia batido: nada a fazer até a meia-noite (achado Q3 da auditoria de 30/12)
        return None
    f = _proxima(so_urgentes)
    if not f:
        return None
    from .gasto import para_metodo, por_aluno

    # Só um worker pega cada folha (achado N22): quem não conseguiu marcar "gerando" deixa para o outro.
    if not FolhaGerada.objects.filter(pk=f.pk, situacao="pendente").update(situacao="gerando", atualizada=timezone.now()):
        return f
    try:
        with por_aluno(f.pedida_por_id if f.tipo == "P3" else None, barrar=True), para_metodo():
            gerar(f)
    except TetoIAAtingido:
        # Volta para a fila e tenta de novo quando o teto baixar. Não relança: o worker girava sem pausa até a
        # meia-noite, com um erro e um alerta por volta (achado Q3).
        FolhaGerada.objects.filter(pk=f.pk).update(situacao="pendente", atualizada=timezone.now())
        return None
    except Exception as exc:
        from .ia import FalhaPassageira

        # Queda do provedor não conta no limite de 3 erros por dia da folha (achado Q14): marcada com o prefixo.
        erro = (PREFIXO_QUEDA if isinstance(exc, FalhaPassageira) else "") + str(exc)
        FolhaGerada.objects.filter(pk=f.pk).update(situacao="erro", erro=erro[:1500], atualizada=timezone.now())
    f.refresh_from_db()
    return f


def gerar(f):
    """Gera, confere e guarda a folha. Levanta erro se a IA falhar ou a conferência reprovar."""
    import os

    if f.tipo == "S":
        from . import simulado

        return simulado.gerar(f)

    from .models import Lote

    material = montar(f)
    with transaction.atomic():
        lote = Lote.objects.create(trilha="metodo", modelo=os.getenv("OPENAI_MODEL", "")[:120] or "IA",
                                   material=material, aprovado=True)
        _marcar(lote, f.tipo)
        f.lote, f.situacao, f.erro = lote, "pronta", ""
        f.contexto = {k: v for k, v in (f.contexto or {}).items() if k != "parcial"}  # o material já guarda tudo
        f.save()
    return f


def montar(f):
    """O material da folha (pedidos à IA, conferência e troca das reprovadas), sem guardar nada.
    `f` precisa de no, tipo, versao, etiqueta e contexto (e nome() para o título); o teste de custo
    do admin (core/teste_custo.py) usa este mesmo caminho."""
    from .ia import gerar_material

    base = _base(f) or f.tipo
    todas = vagas(f.no, f.tipo, f.versao, base if f.tipo == "P3" else None)
    proprias, herdadas = etiquetas_da_folha(f.no)
    codigos = [e["codigo"] for e in proprias + herdadas]
    # D e T também ganham versão nova quando o aluno já viu as questões das anteriores (core/diagnostica.py)
    original = _originais(f) if f.tipo in ("A", "B", "C", "D", "T") and f.versao else None
    listas, teoria, resumo = [], "", dict(conferidas=0, refeitas=0, sem_marca=[])
    # Pedaços que já ficaram prontos numa volta anterior desta chave (achado V6): não são gerados nem pagos de novo.
    prontos = {p.get("k"): p for p in (_parcial_anterior(f).get("pedacos") or []) if isinstance(p, dict)}
    guardados = []
    for k in range(0, len(todas), POR_CHAMADA):
        pedaco = todas[k:k + POR_CHAMADA]
        orig = original[k:k + POR_CHAMADA] if original else None
        p = prontos.get(k)
        if p and p.get("vagas") == pedaco and isinstance(p.get("questoes"), list):
            qs, teoria_d, delta = p["questoes"], p.get("teoria") or "", p.get("resumo") or {}
            _somar_resumo(resumo, delta)
        else:
            d = gerar_material(prompt_folha(f, pedaco, proprias, herdadas, orig), validador=_validador_folha(pedaco, codigos))
            teoria_d = str(d.get("teoria") or "").strip()
            antes = json.loads(json.dumps(resumo))
            qs = conferir_folha(f, pedaco, d["questoes"], proprias, herdadas, codigos, resumo)
            delta = _diferenca_resumo(antes, resumo)
        teoria = teoria or teoria_d
        guardados.append(dict(k=k, vagas=pedaco, questoes=qs, teoria=teoria_d, resumo=delta))
        _guardar_parcial(f, guardados)
        listas.append(dict(titulo=f"{f.nome()} · parte {k // POR_CHAMADA + 1}", teoria=teoria or "Folha do método Vortte.",
                           questoes=qs))
    return dict(plano=f"Folha {f.nome()} do método Vortte", listas=listas,
                conferencia=dict(resumo, em=timezone.now().isoformat(), ligada=_conferir_ligada()))


PARCIAL_VALE = timedelta(days=7)


def _chave_de(f):
    return dict(no=f.no, tipo=f.tipo, versao=f.versao, numero=f.numero, etiqueta=f.etiqueta, alvo=f.alvo,
                aluno_id=f.aluno_id)


def _parcial_anterior(f):
    """Os pedaços prontos para continuar de onde parou (achado V6 da quinta auditoria, 30/12): os da própria folha
    (voltou para a fila no teto do dia ou num reinício do worker) ou os da última folha da mesma chave que deu erro
    nos últimos PARCIAL_VALE (a folha que parou por quedas volta no dia seguinte). Antes, uma queda no 3º pedaço fazia a folha seguinte gerar e pagar de novo os pedaços 1 e 2."""
    from .models import FolhaGerada

    if not getattr(f, "pk", None):  # teste de custo do admin: folha que não fica guardada
        return {}
    proprio = (f.contexto or {}).get("parcial")
    if proprio:
        return proprio
    ant = (FolhaGerada.objects.filter(**_chave_de(f), situacao="erro",
                                      atualizada__gte=timezone.now() - PARCIAL_VALE)
           .exclude(pk=f.pk).order_by("-atualizada", "-pk").first())
    return ((ant.contexto or {}).get("parcial") or {}) if ant else {}


def _guardar_parcial(f, pedacos):
    from .models import FolhaGerada

    if not getattr(f, "pk", None):
        return
    f.contexto = {**(f.contexto or {}), "parcial": dict(pedacos=pedacos)}
    FolhaGerada.objects.filter(pk=f.pk).update(contexto=f.contexto)


def _diferenca_resumo(antes, depois):
    """O que um pedaço somou no resumo da conferência (contagens e listas)."""
    delta = {}
    for k, v in depois.items():
        if isinstance(v, list):
            delta[k] = v[len(antes.get(k) or []):]
        elif isinstance(v, (int, float)):
            delta[k] = v - (antes.get(k) or 0)
    return delta


def _somar_resumo(resumo, delta):
    for k, v in delta.items():
        if isinstance(v, list):
            resumo[k] = list(resumo.get(k) or []) + v
        elif isinstance(v, (int, float)):
            resumo[k] = (resumo.get(k) or 0) + v


def _originais(f):
    """Enunciados da folha original, para a paralela manter os tipos na mesma ordem."""
    from .models import FolhaGerada, Questao

    o = FolhaGerada.objects.filter(no=f.no, tipo=f.tipo, versao=0, situacao="pronta").first()
    if not o:
        return None
    ids = questoes(o)
    textos = dict(Questao.objects.filter(pk__in=ids).values_list("pk", "enunciado"))
    return [textos[i][:400] for i in ids]


def _marcar(lote, tipo):
    """Põe nó, folha e etiquetas nas questões que o lote criou."""
    from .models import Alternativa, Posicao, Questao

    posicoes = Posicao.objects.filter(lista__lote=lote).order_by("lista__ordem", "ordem").select_related("questao")
    qs = [q for l in lote.material["listas"] for q in l["questoes"]]
    for p, q in zip(posicoes, qs):
        Questao.objects.filter(pk=p.questao_id).update(no=q["no"], folha=tipo)
        for a in Alternativa.objects.filter(questao_id=p.questao_id).order_by("ordem"):
            e = q["etiquetas"][a.ordem] if a.ordem < len(q["etiquetas"]) else None
            if e:
                Alternativa.objects.filter(pk=a.pk).update(etiqueta=e)


# Uma folha à frente --------------------------------------------------------------------


def numero_da_revisao(aluno, no):
    """Rodada da próxima revisão do aluno neste nó (cada rodada tem questões novas)."""
    from .models import MovimentoNo

    # As folhas R que o nó já viu na revisão do nível contam (achado Q34 da auditoria de 30/12: o nó que saía do
    # grupo repetia na revisão dele a R número 1, já vista na R1 do nível).
    do_nivel = 0
    for d in MovimentoNo.objects.filter(aluno=aluno, no="", tipo="revisao_nivel").values_list("detalhe", flat=True):
        if no in (d.get("nos") or []):
            do_nivel = max(do_nivel, int(str(d.get("revisao") or "R0").lstrip("R") or 0))
    return MovimentoNo.objects.filter(aluno=aluno, no=no, tipo="ficha_revisao").count() + do_nivel + 1


def rodada_p3(aluno, no):
    """Quantas vezes o nó já voltou com a P3 (depois de travar ou da ajuda)."""
    from .models import MovimentoNo

    return MovimentoNo.objects.filter(aluno=aluno, no=no, tipo__in=["destravou", "voltou_da_ajuda"]).count()


def folha_do_item(aluno, item):
    """A FolhaGerada que serve o item da sessão (pomodoro de nó ou de revisão), ou None se não precisa."""
    t = item.get("tipo")
    if t == "folha":
        n = fila._no(aluno, item["no"])
        if n.falhas >= 3:
            erros = {}
            from .models import MovimentoNo

            ult = MovimentoNo.objects.filter(aluno=aluno, no=n.no, tipo="ficha").order_by("-em").first()
            if ult:
                erros = ult.detalhe.get("ficha", {}).get("erros_por_etiqueta", {})
            # P3 nova a cada volta, feita para a folha em que travou (achado Q8 da auditoria de 30/12, César: "Pode
            # seguir"): a chave leva a folha e a rodada (quantas vezes o nó voltou com a P3).
            return garantir(n.no, "P3", aluno=aluno, etiqueta=n.folha, numero=rodada_p3(aluno, n.no),
                            contexto=dict(folha=n.folha, erros=erros), por=aluno)
        return garantir(item["no"], item["folha"], versao=fila.versao_da_folha(n), por=aluno)
    if t in ("R", "RX", "RX_proprio"):
        return garantir(item["no"], "R", numero=numero_da_revisao(aluno, item["no"]), por=aluno)
    if t == "M":
        return garantir(item["no"], "M", etiqueta=item.get("etiqueta", ""), por=aluno)
    return None


def giro_do_nivel(item):
    return int(str(item["revisao"]).lstrip("R") or 1) - 1


def folhas_do_nivel(aluno, item):
    """Revisão do nível: as folhas R de cada nó do grupo, da rodada do nível."""
    rodada = int(str(item["revisao"]).lstrip("R") or 1)
    return {i: garantir(i, "R", numero=rodada, por=aluno) for i in item["nos"]}


@transaction.atomic  # _no trava o nó (select_for_update): no PostgreSQL só dentro de transação
def preparar(aluno, sessao):
    """Põe na fila as folhas da sessão e uma à frente (A pede a B, B pede a C, C pede a R1 e a A do
    próximo nó). Devolve a sessão com, em cada item, a situação da folha (pronta) e os ids das questões (ids)."""
    # As folhas desta sessão são urgentes para o worker; as de uma à frente, não (achado Q17).
    with urgentes():
        return _preparar(aluno, sessao, fila._por_id())


def _preparar(aluno, sessao, por_id):
    for it in (sessao.get("revisao") or {}).get("itens", []):
        if it["tipo"] == "R_nivel":
            fs = folhas_do_nivel(aluno, it)
            it["pronta"] = all(f.situacao == "pronta" for f in fs.values())
            it["limite"] = any(f.situacao == "limite" for f in fs.values())
            it["parada"] = any(f.situacao == "erro" for f in fs.values())
            it["ids"] = _misturar([questoes(f) for f in fs.values()], 10, giro_do_nivel(it)) if it["pronta"] else []
            continue
        if it["tipo"] == "V":
            # 2ª falha: a versão que ele acabou de fazer. Lento na prova (falhas 0): a folha original.
            n_ = fila._no(aluno, it["no"])
            f = garantir(it["no"], it.get("folha", "C"), versao=fila.versao_da_folha(n_, max(n_.falhas - 1, 0)), por=aluno)
            it["pronta"], it["ids"] = f.situacao == "pronta", questoes(f)[:10]
            it["limite"], it["parada"] = f.situacao == "limite", f.situacao == "erro"
            continue
        f = folha_do_item(aluno, it)
        if f:
            it["folha_id"], it["pronta"], it["ids"] = f.pk, f.situacao == "pronta", questoes(f)
            it["limite"], it["parada"] = f.situacao == "limite", f.situacao == "erro"
    if sessao.get("falta") == "diagnostica":
        # A diagnóstica não depende da tela aberta: as folhas D ficam na fila do worker e a situação
        # vem daqui, para a tela mostrar o andamento ao voltar ao app (pedido do César, 28/12).
        from .diagnostica import preparo

        sessao["preparo"] = preparo(aluno, "inicial")
    no = sessao.get("no") or {}
    if no.get("tipo") == "folha":
        f = folha_do_item(aluno, no)
        no["folha_id"], no["pronta"], no["ids"] = f.pk, f.situacao == "pronta", questoes(f)
        no["limite"], no["parada"] = f.situacao == "limite", f.situacao == "erro"
        if no["pronta"]:
            # O card mostra quantas questões vêm de fato (sem as reportadas), e o "pode errar até" sai delas
            # (achado Q29 da auditoria de 30/12: com uma reportada, o card prometia um erro que reprovava).
            from .reportes import fora

            tirar = set(fora(aluno).values_list("questao_id", flat=True))
            no["questoes"] = len([i for i in no["ids"] if i not in tirar]) or no.get("questoes")
        # uma à frente
        with _a_frente():
            if no["folha"] in ("A", "B") and not f.tipo == "P3":
                garantir(no["no"], "BC"[("A", "B").index(no["folha"])], por=aluno)
            elif no["folha"] == "C":
                garantir(no["no"], "R", numero=1, por=aluno)
                m = fila.mapa_do_aluno(aluno)
                depois = [i for i in m.nos if no["no"] in por_id[i]["pre"]]
                if depois:
                    garantir(depois[0], "A", por=aluno)
            from . import simulado

            simulado.adiantar(aluno, fila.mapa_do_aluno(aluno), no)
    elif no.get("tipo") == "desvio":
        # A P2 espera o desvio da revisão, mas já vai para a fila para estar pronta quando ele for entregue.
        with _a_frente():
            folha_do_item(aluno, dict(no, tipo="folha"))
    elif no.get("tipo") == "simulado":
        from . import simulado

        f = simulado.garantir(fila.mapa_do_aluno(aluno).alvo, no["escopo"], no["versao"], por=aluno)
        no["pronta"], no["limite"], no["parada"] = f.situacao == "pronta", f.situacao == "limite", f.situacao == "erro"
    elif no.get("tipo") == "fim" and no.get("simulado") and not no["simulado"]["passou"]:
        from . import simulado  # simulado final abaixo da meta: a versão nova já vai para a fila durante as RX

        with _a_frente():
            simulado.garantir(fila.mapa_do_aluno(aluno).alvo, "final", no["simulado"]["versao"] + 1, por=aluno)
    elif no.get("tipo") in ("teste_nivel",):
        for i in no["nos"]:
            garantir(i, "T", por=aluno)
    elif no.get("tipo") == "teste_entrada":
        m = fila.mapa_do_aluno(aluno)
        for i in m.nos:
            if por_id[i]["nivel"] == no["nivel"]:
                garantir(i, "D", por=aluno)
    if no.get("tipo") in ("teste_nivel", "teste_entrada"):
        from .diagnostica import preparo

        no["preparo"] = preparo(aluno, "nivel" if no["tipo"] == "teste_nivel" else "entrada", no["nivel"])
    return sessao


def _misturar(listas, total, giro=0):
    """Pega das folhas de cada nó, alternando, até total questões. Cada nó começa numa vaga diferente da folha
    dele (giro muda a cada rodada), para a revisão do nível ter questões A, B e C (achado Q33 da auditoria de
    30/12: pegava sempre a 1ª vaga, que é A, e grupos grandes só viam questões de um passo)."""
    listas = [l[(j + giro) % len(l):] + l[:(j + giro) % len(l)] if l else l for j, l in enumerate(listas)]
    saida, k = [], 0
    while len(saida) < total and any(k < len(l) for l in listas):
        for l in listas:
            if k < len(l) and len(saida) < total:
                saida.append(l[k])
        k += 1
    return saida


def preparar_diagnostica(aluno):
    """Questões da diagnóstica inicial (folha D) de cada nó do núcleo do aluno, na fila."""
    m = fila.mapa_do_aluno(aluno)
    por_id = fila._por_id()
    with urgentes():  # o aluno espera a diagnóstica na tela
        return [garantir(i, "D", por=aluno) for i in m.nos if por_id[i]["camada"] == 1]


def situacao():
    from django.db.models import Count

    from .models import FolhaGerada

    return dict(FolhaGerada.objects.values_list("situacao").annotate(n=Count("pk")))
