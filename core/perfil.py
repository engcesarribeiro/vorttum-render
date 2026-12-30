from .models import Referencia
import unicodedata, re


def normalizar(valor):
    return " ".join(
        re.findall("[a-z0-9]+", unicodedata.normalize("NFKD", valor.casefold()).encode("ascii","ignore").decode())
    )


def corresponde(p):
    return normalizar(p.get("prova", "")) in ("banco do brasil", "bb") and normalizar(
        p.get("cargo", "")
    ) in ("agente comercial", "escriturario agente comercial", "escriturario comercial")


BB, CAIXA, BNB = "Banco do Brasil", "Caixa Econômica Federal", "Banco do Nordeste"
BANRISUL, BASA, BANESE = "Banrisul", "Banco da Amazônia", "Banese"
ITA = "ITA"  # vestibular: está no banco e no admin, fora do menu de treino do aluno
VESTIBULARES = (ITA,)
CARGOS = {BB:"Agente Comercial", CAIXA:"Técnico Bancário Novo", BNB:"Analista Bancário 1",
          BANRISUL:"Escriturário", BASA:"Técnico Bancário", BANESE:"Técnico Bancário I",
          ITA:"Vestibular"}
# Provas de concurso público (core/concursos.json, migrações 0060/0061): ficam juntas numa opção do seletor
# do Banco de questões do admin, porque são 31 instituições (pedido do César, 30/12: "Sim").
CONCURSOS = "Concursos públicos"  # todas as provas de concurso juntas (links antigos; o seletor lista cada instituição)
TODAS = "Todas as provas"  # bancos, ITA e concursos (César, 30/12: "Também deveria ter a opção de Todas as provas")
COMPOSICAO = {
    BB: "5 itens de Matemática e 5 de Matemática Financeira",
    CAIXA: "5 itens de Matemática Financeira e 5 de Noções de Probabilidade e Estatística",
    BNB: "10 itens de Matemática/Raciocínio Lógico Quantitativo",
    BANRISUL: "5 itens de Matemática e 10 de Matemática Financeira",
    BASA: "5 itens de Matemática Financeira e 5 de Noções de Probabilidade e Estatística",
    BANESE: "itens Certo/Errado de Matemática, Matemática Financeira, Raciocínio Lógico e Estatística",
    ITA: "testes e questões discursivas de Matemática",
}


def destino(p):
    prova, cargo = [normalizar(p.get(k,"")) for k in ("prova","cargo")]
    if corresponde(p) or (prova in ("bb","banco do brasil") and cargo=="escriturario"):
        return BB
    if prova in ("caixa","cef","caixa economica federal") and cargo in ("tbn","tecnico bancario novo","tecnico bancario"):
        return CAIXA
    if prova in ("bnb","banco do nordeste","banco do nordeste do brasil") and cargo in ("ab1","analista bancario 1","analista bancario i","analista bancario"):
        return BNB
    if prova == "banrisul" and cargo == "escriturario":
        return BANRISUL
    if prova in ("basa","banco da amazonia") and cargo in ("tecnico bancario","tb"):
        return BASA
    if prova == "banese" and cargo in ("tecnico bancario i","tecnico bancario 1","tecnico bancario"):
        return BANESE


def data_da_edicao(e):
    """Data da prova para a tela: só o ano quando o dia não é conhecido (V31)."""
    return str(e.data.year) if getattr(e, "so_ano", False) else e.data.isoformat()


def referencias(banco=BB):
    return (
        Referencia.objects.filter(
            caderno__edicao__concurso__instituicao=banco,
            caderno__edicao__concurso__cargo__in=[CARGOS[banco]] + (["Escriturário • Agente Comercial","Escriturário"] if banco==BB else []),
            questao__origem="oficial",
        )
        .select_related("assunto", "questao", "caderno__edicao__concurso")
        .prefetch_related("questao__tags")
        .order_by("caderno__edicao__data", "caderno__codigo", "numero")
    )


def referencias_concursos():
    """Questões oficiais de instituições fora do seletor dos bancos e do ITA: as provas de concurso público."""
    return (
        Referencia.objects.filter(questao__origem="oficial")
        .exclude(caderno__edicao__concurso__instituicao__in=list(CARGOS))
        .select_related("assunto", "questao", "caderno__edicao__concurso")
        .order_by("caderno__edicao__data", "caderno__codigo", "numero")
    )


def rotulo_caderno(c, completo=False):
    """Nome do caderno no filtro Acervo, na lista e no seletor. Nos bancos e no ITA, "ano código", como sempre foi.
    Nas provas de concurso (e em "Todas as provas", completo=True), a sigla da instituição vem antes,
    porque o código se repete ("CNM001 Tipo 1")."""
    inst = c.edicao.concurso.instituicao
    if inst in CARGOS and not completo:
        return f"{c.edicao.data.year} {c.codigo}"
    return f"{sigla_instituicao(inst)} {c.edicao.data.year} · {c.codigo}"


# Nome mais conhecido onde a sigla do nome oficial não é a que se usa (ou falta), e EBSERH num nome só.
SIGLAS = {
    "Polícia Federal (MJSP)": "PF",
    "Fundação IBGE": "IBGE",
    "EBSERH / HU-UNIFAP": "EBSERH",
    "Receita Federal do Brasil": "Receita Federal",
    "Câmara Municipal de Fortaleza": "Câmara de Fortaleza",
    "Polícia Militar e Corpo de Bombeiros Militar da Paraíba (SESDS-PB)": "PM-PB e CBM-PB",
}


def sigla_instituicao(inst):
    """Nome curto da instituição no seletor: a sigla entre parênteses no fim, ou o nome antes de " – "."""
    if inst in CARGOS:
        return inst
    if inst in SIGLAS:
        return SIGLAS[inst]
    sigla = re.search(r"\(([^()]*)\)\s*$", inst)
    return sigla.group(1) if sigla else inst.split(" – ")[0]


def perfil_bb(banco=BB):
    """Resumo das provas de um banco ou do ITA para o topo do Banco de questões: cadernos, bancas e anos.
    Sem nada da régua de dificuldade (níveis, percentis, calibração), extinta em 26/12; o César pediu em 30/12
    para tirar do app tudo o que era consequência dela ("Não faz sentido tirar a régua e deixar algo que é
    consequência da régua")."""
    refs = list(referencias(banco))
    if not refs:
        return None
    docs = {r.caderno_id: r.caderno for r in refs}
    return dict(
        instituicao=banco, cargo=CARGOS[banco], composicao=COMPOSICAO[banco],
        aplicacoes=len({c.edicao.data for c in docs.values()}),
        documentos=[dict(data=data_da_edicao(c.edicao), banca=c.edicao.banca,
            codigo=f"{c.edicao.data.year} {c.codigo}", edital=c.edicao.edital,
            total=sum(r.caderno_id==i for r in refs),
            anuladas=sum(r.anulada for r in refs if r.caderno_id==i),
            situacao=next(r.situacao for r in refs if r.caderno_id==i),
            prova=c.prova, gabarito=c.gabarito) for i,c in docs.items()],
        bancas=sorted({c.edicao.banca for c in docs.values()}),
        edicoes=sorted({c.edicao.data.year for c in docs.values()}),
        cadernos=len(docs),
        total=len(refs),
        anuladas=sum(r.anulada for r in refs),
        disciplinas=sorted({r.assunto.disciplina for r in refs}),
    )


def fonte(q):
    r = getattr(q, "referencia", None)
    if not r:
        return None
    c = r.caderno
    return dict(
        uuid=str(r.pk),
        disciplina=r.assunto.disciplina,
        caderno=rotulo_caderno(c),
        edital=c.edicao.edital,
        banca=c.edicao.banca,
        numero=r.numero,
        pagina=r.pagina,
        versao=c.versao,
        pontos=float(r.pontos) if r.pontos is not None else None,
        banco=c.edicao.concurso.instituicao, cargo=c.edicao.concurso.cargo,
        data=data_da_edicao(c.edicao), bloco=r.bloco, resposta=r.resposta,
        formato=r.formato, situacao=r.situacao, ficha=r.ficha,
        hash_prova=c.hash_prova, hash_gabarito=c.hash_gabarito, consultado=c.consultado.isoformat(),
        tarefa=r.tarefa, parecer=r.parecer, obtida=r.obtida, fonte_extra=r.fonte_extra,
        anulada=r.anulada,
        prova=f"{c.prova}#page={r.pagina}" if r.pagina else c.prova,
        gabarito=c.gabarito,
        fonte=c.fonte,
    )


def simulado():
    import json
    from pathlib import Path

    return json.loads(
        Path(__file__).with_name("simulado_bb.json").read_text(encoding="utf-8")
    )
