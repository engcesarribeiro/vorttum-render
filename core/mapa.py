"""Mapa de nós do método Vortte de matemática, para a equipe ver no admin (/#admin/mapa).

Os nós ficam em core/mapa_nos.json, copiado do mapa do método (nos-NNN.json). Para trocar de
versão, substitua a lista "nos", o texto de "versao" e a lista "ramos" (ordem dos ramos na tela); o resto (tipos, quem depende de quem,
cadeias) é calculado aqui. O arquivo também aceita a lista pura, sem o envelope.
"""

import json
from functools import lru_cache
from pathlib import Path

ARQUIVO = Path(__file__).with_name("mapa_nos.json")

# Camada pela frequência nos editais, contando o nó e o que depende dele (mapa 352d).
# A camada 1 é o núcleo.
CAMADAS = {
    1: "Camada 1 (núcleo): 65% ou mais dos editais",
    2: "Camada 2: de 20% a 65% dos editais",
    3: "Camada 3: menos de 20% dos editais",
}

# Peso pelas provas reais: questões em que o nó é o principal (alto 4+, médio 2 ou 3, baixo 1).
PESOS = {
    "alto": "Peso alto: 4 questões ou mais nas provas",
    "medio": "Peso médio: 2 ou 3 questões",
    "baixo": "Peso baixo: 1 questão",
    "nenhum": "Sem questão nas provas classificadas",
}

# Nó ferramenta (mapa 352j, César 27/12): conta de base que aparece em quase todo assunto (decimais,
# sinais, potência, ordem das operações, frações, porcentagem). A etiqueta de erro de qualquer questão
# pode apontar para ele (core/folhas.py) e a regra de falha manda o aluno para a RX dele mesmo sem
# seta no mapa (core/sessao.py).

# Mecanismos do nó (mapa 352k, César 28/12: "Faz isso na C"): 1 ou 2 mecanismos do núcleo do catálogo v2 por nó,
# o movimento que o nó treina e que cria o erro típico (coluna mecanismo_no, atribuída no 352i). Só o pedido da
# folha C à IA usa (core/folhas.py); o aluno não vê nem escolhe. Nome e definição em core/mecanismos.json.

# Fontes = todas as origens em que o nó aparece (mapa 352m, César 30/12: "Faz as duas"): mapa de 24/12, Paiva,
# FME, BNCC/ENEM e questões ITA/IME. "fonte" e "fonte_detalhe" continuam dizendo por onde o nó entrou no mapa
# (mapa 352g). Nenhuma das duas diz o nível do conteúdo nem se cai em concurso: servem só para consulta
# (regra do César: fonte nunca é critério de camada, nível ou edital). O filtro do admin filtra por "contém".
FONTES = {
    "mapa de 24/12": "Mapa de 24/12",
    "Paiva": "Paiva",
    "FME": "FME (Fundamentos de Matemática Elementar)",
    "BNCC/ENEM": "BNCC e ENEM",
    "ITA/IME": "Questões ITA/IME",
}
# Mapa sem a coluna "fontes" (antes do 352m): a única origem vira a lista.
_FONTE_ANTIGA = {"mapa de 24/12": ["mapa de 24/12"], "questões ITA/IME": ["ITA/IME"]}


def _fontes(x):
    v = x.get("fontes")
    if isinstance(v, list):
        lista = [str(f).strip() for f in v if str(f).strip()]
    elif v:
        lista = [f.strip() for f in str(v).split(";") if f.strip()]
    else:
        lista = list(_FONTE_ANTIGA.get((x.get("fonte") or "").strip(), []))
    return [f for f in FONTES if f in lista] + [f for f in lista if f not in FONTES]


def _pct(v):
    try:
        return round(float(str(v).replace(",", ".").strip()), 1)
    except (TypeError, ValueError):
        return None


def _int(v):
    try:
        return int(str(v).strip())
    except (TypeError, ValueError):
        return None


def _lista(v):
    """Mecanismos do nó: "M039;M044" (CSV) ou ["M039", "M044"] (JSON)."""
    if isinstance(v, list):
        return [str(m).strip() for m in v if str(m).strip()]
    return [m.strip() for m in str(v or "").split(";") if m.strip()]


@lru_cache(maxsize=1)
def mecanismos():
    """Catálogo dos mecanismos usados no mapa: {id: {nome, definicao}} (core/mecanismos.json, do catálogo v2)."""
    arq = Path(__file__).with_name("mecanismos.json")
    return json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else {}


def _ler(caminho):
    dados = json.loads(Path(caminho).read_text(encoding="utf-8"))
    if isinstance(dados, list):
        dados = dict(versao="", nos=dados)
    nos = []
    for x in dados.get("nos", []):
        nid = str(x.get("id") or "").strip()
        if not nid:
            continue
        nos.append(dict(
            id=nid,
            ramo=(x.get("ramo") or "").strip(),
            nome=(x.get("nome") or "").strip(),
            erro=(x.get("erro_tipico") or "").strip(),
            pre=[p for p in str(x.get("pre_requisitos") or "").split() if p],
            tempo=_int(x.get("tempo_alvo_s")),
            camada=_int(x.get("camada")),
            ancora=str(x.get("ancora") or "").strip().lower() == "sim",
            nucleo=str(x.get("nucleo") or "").strip().lower() == "sim",
            ferramenta=str(x.get("ferramenta") or "").strip().lower() == "sim",
            mecanismos=_lista(x.get("mecanismo_no")),
            profundidade=_int(x.get("profundidade")),
            fonte_detalhe=(x.get("fonte_detalhe") or x.get("origem") or "").strip(),
            fonte=(x.get("fonte") or "").strip(),
            fontes=_fontes(x),
            fontes_detalhe=(x.get("fontes_detalhe") or "").strip(),
            nivel=_int(x.get("nivel_kumon")),
            nivel_nome=(x.get("nivel_kumon_nome") or "").strip(),
            editais=_pct(x.get("pct_editais_com_dependentes")),
            editais_direto=_pct(x.get("pct_editais_direto")),
            questoes=[q.strip() for q in str(x.get("questoes_ita_ime") or "").split(";") if q.strip()],
            provas_questoes=_int(x.get("provas_questoes_principal")),
            provas_pct=_pct(x.get("provas_pct_questoes")),
            provas_usado=_int(x.get("provas_usado")),
            provas_dep=_pct(x.get("provas_pct_com_dependentes")),
            peso=(x.get("peso_prova") or "").strip(),
            sequencia=_int(x.get("sequencia")),
        ))
    ids = {n["id"] for n in nos}
    depois = {n["id"]: [] for n in nos}
    for n in nos:
        n["quebrados"] = [p for p in n["pre"] if p not in ids]
        n["pre"] = [p for p in n["pre"] if p in ids]
        for p in n["pre"]:
            depois[p].append(n["id"])
    for n in nos:
        n["depois"] = depois[n["id"]]
    niveis = [dict(nivel=_int(v.get("nivel")), nome=(v.get("nome") or "").strip()) for v in dados.get("niveis") or []]
    # Ordem dos ramos na tela (mapa 352l, 29/12): a lista "ramos" do arquivo; ramo fora dela vai para o fim,
    # na ordem em que aparece. Sem a lista, vale a ordem em que os ramos aparecem nos nós.
    ramos = [r for r in (str(x).strip() for x in dados.get("ramos") or []) if r]
    for n in nos:
        if n["ramo"] and n["ramo"] not in ramos:
            ramos.append(n["ramo"])
    ramos = [r for r in ramos if any(n["ramo"] == r for n in nos)]
    return dict(versao=dados.get("versao") or f"Mapa de {len(nos)} nós", nos=nos, niveis=niveis, ramos=ramos,
                nota_peso=dados.get("nota_peso") or "", nota_fonte=dados.get("nota_fonte") or "",
                nota_ferramenta=dados.get("nota_ferramenta") or "")


@lru_cache(maxsize=1)
def mapa():
    if not ARQUIVO.exists():
        return dict(versao="", nos=[], niveis=[], camadas=CAMADAS, fontes=FONTES, pesos=PESOS, nota_peso="", nota_fonte="",
                    nota_ferramenta="")
    d = _ler(ARQUIVO)
    d["camadas"] = CAMADAS
    d["fontes"] = FONTES
    d["pesos"] = PESOS
    return d
