"""Treino livre por nó e folha (pedido do César, 26/12/2026, "Segue assim").

O aluno escolhe o assunto (um nível Kumon do mapa de nós do método Vortte; até 27/12 era o ramo), o tipo de folha (A, B ou C) e
quantas questões quer (até 20). O app traduz o assunto para os nós: os que o aluno escolher dentro
dele ou, se não escolher nenhum, até MAX_NOS nós do nível, primeiro os que ele já estuda no método,
depois os outros do mapa dele, na ordem do mapa. Saiu o nível de 0 a 10: a régua foi extinta em 26/12
("não tem como medir a dificuldade de uma questão com uma fórmula").

As folhas seguem o método (core/folhas.py): A guiada pelo erro típico do nó (dados limpos, 1 passo,
sem armadilha), B com distrator vindo dos erros típicos, C com cara de banca (contexto e dado
sobrando). No treino a C fica só nos nós escolhidos, sem os 30% de nós anteriores da montagem do método.

Reaproveitamento. Antes de chamar a IA, o app usa questões já guardadas do mesmo nó e folha que o aluno
nunca respondeu: primeiro as de outros treinos livres; depois as das folhas do método, mas só de nós que
o aluno já dominou, para não adiantar questão que ele ainda vai fazer no método (P2 e P1 antes da
original). Só o que faltar é gerado, com a mesma conferência das folhas (gabarito de novo, do zero, e as
marcas da folha). As questões novas ficam guardadas com nó, folha e etiquetas e servem a outros alunos.
Errou ou marcou "Não sei": a questão vai para o Banco de Dúvidas, como em qualquer treino.

O pedido antigo (matérias, assuntos e níveis) continua aparecendo na tela, mas não gera de novo: para
gerar outra vez, o aluno edita e escolhe assunto e folha.
"""

import os
from datetime import timedelta
from types import SimpleNamespace

from django.utils import timezone

from .conexao import fechar_conexoes_velhas

MAX_QUESTOES = 20
MAX_NOS = 5  # nós por treino (cada nó sem questão guardada custa ao menos 2 chamadas: gerar e conferir)
FOLHAS = ("A", "B", "C")
MAX_GERANDO = 2  # pedidos simultâneos por aluno
MAX_POR_DIA = 10
PRAZO = timedelta(minutes=15)  # depois disso um "gerando" parado vira erro
MSG_CONFERENCIA = "Algumas questões não passaram na conferência do gabarito. Peça o treino de novo."
MSG_DEMOROU = "A geração demorou demais. Tente de novo."
MSG_FALHOU = "Não deu para gerar este treino agora. Toque em Tentar de novo."
MSG_TETO = "A IA atingiu o limite de hoje. Tente de novo amanhã."
MSG_CANCELADO = "Excluído pelo aluno enquanto a IA preparava."  # o aluno não vê: o treino excluído some da tela


def erro_para_o_aluno(erro):
    """O aluno vê só as mensagens do app; o texto técnico (fornecedor da IA, banco) fica para a equipe
    (achado Q51 da auditoria de 30/12)."""
    if not erro:
        return ""
    return erro if erro in (MSG_CONFERENCIA, MSG_ANTIGO, MSG_DEMOROU, MSG_TETO) else MSG_FALHOU


MSG_ANTIGO = "Este treino é do formato antigo, por nível. Toque em Editar, escolha o assunto e a folha e gere de novo."
NOME_FOLHA = dict(
    A="Folha A: Base · erro típico, dados limpos, 1 passo",
    B="Folha B: Pegadinhas · alternativas com os erros típicos",
    C="Folha C: Cara de prova · enunciado de banca, com dado sobrando",
)


# Assuntos e nós -------------------------------------------------------------------------


def _por_id():
    from . import fila

    return fila._por_id()


def nos_do_aluno(aluno):
    """Nós do mapa do aluno, na ordem de estudo. Sem alvo escolhido no método, a área padrão (a primeira)."""
    from . import fila

    m = fila.mapa_do_aluno(aluno)
    if m and m.nos:
        return [i for i in m.nos if i in _por_id()]
    areas = [a for a in fila.alvos() if a["tipo"] == "area"]
    if areas:
        return fila.nos_do_alvo(areas[0]["id"])
    return [n["id"] for n in sorted(_por_id().values(), key=lambda n: (n["nivel"] or 999, n["sequencia"] or 9999))]


def _situacoes(aluno):
    from .models import NoAluno

    return dict(NoAluno.objects.filter(aluno=aluno).values_list("no", "situacao"))


ESCOPOS = dict(alvo="Do meu alvo", mapa="Todo o mapa")


def nos_do_escopo(aluno, escopo):
    """"alvo": os nós do mapa do aluno (ou da área padrão). "mapa": todos os nós do mapa mestre."""
    if escopo == "mapa":
        return list(_por_id())
    return nos_do_aluno(aluno)


def catalogo(aluno, escopo="alvo"):
    """[{assunto, numero, nos: [{id, nome, situacao}]}]: os níveis Kumon do mapa do aluno, em ordem de nível.

    O assunto do treino é o nível Kumon (pedido do César, 27/12, "Usar níveis Kumon"): cada nível tem de 6
    a 10 nós de um assunto, em ordem de pré-requisito, e nenhum depende de nível posterior. Entram só os
    níveis que têm nós no mapa do aluno, com os nós dele, na ordem do mapa. Nó sem nível vai para "Outros",
    no fim. Até 27/12 o assunto era o ramo do mapa; treino antigo com ramo continua com os nós que já tinha.

    Escopo (27/12, César: "treino livre é treino livre"; a escolha é antes de gerar): "alvo" (padrão) traz só
    os níveis e nós do alvo do aluno; "mapa" traz os níveis do mapa mestre inteiro, com todos os nós.
    """
    por_id, sit = _por_id(), _situacoes(aluno)
    ordem = lambda i: (por_id[i]["nivel"] or 9999, por_id[i]["sequencia"] or 9999, i)
    niveis = {}
    for i in sorted(nos_do_escopo(aluno, escopo), key=ordem):
        n = por_id[i]
        chave = (n["nivel"] or 9999, n["nivel_nome"] if n["nivel"] else "Outros")
        niveis.setdefault(chave, []).append(dict(id=i, nome=n["nome"], situacao=sit.get(i, "nao_feito")))
    return [dict(assunto=nome or f"Nível {nivel}", numero=None if nivel == 9999 else nivel, nos=nos)
            for (nivel, nome), nos in sorted(niveis.items())]


def escolher_nos(aluno, assuntos, escolhidos=(), escopo="alvo"):
    """Os nós do treino: os escolhidos pelo aluno ou, sem escolha, até MAX_NOS do assunto."""
    cat = {c["assunto"]: c["nos"] for c in catalogo(aluno, escopo)}
    do_assunto = [n for a in assuntos for n in cat.get(a, [])]
    ids = [n["id"] for n in do_assunto]
    if escolhidos:
        return [i for i in ids if i in set(escolhidos)][:MAX_NOS]
    estuda = [n["id"] for n in do_assunto if n["situacao"] in ("andamento", "dominado")]
    resto = [i for i in ids if i not in estuda]
    return (estuda + resto)[:MAX_NOS]


def validar_pedido(dados, aluno):
    """(titulo, pedido) com pedido = {escopo, assuntos, nos, escolhidos, folha, quantidade}. ValueError se faltar algo."""
    titulo = str(dados.get("titulo") or "").strip()[:120]
    escopo = str(dados.get("escopo") or "alvo").strip().lower()
    if escopo not in ESCOPOS:
        raise ValueError("Escolha entre o seu alvo e todo o mapa.")
    cat = {c["assunto"]: c["nos"] for c in catalogo(aluno, escopo)}
    assuntos = []
    for a in dados.get("assuntos") or []:
        a = a.get("assunto") if isinstance(a, dict) else a
        if isinstance(a, str) and a in cat and a not in assuntos:
            assuntos.append(a)
    validos = {n["id"] for a in assuntos for n in cat[a]}
    escolhidos = [i for i in dict.fromkeys(x for x in dados.get("nos") or [] if isinstance(x, str)) if i in validos]
    folha = str(dados.get("folha") or "").strip().upper()
    try:
        quantidade = int(dados.get("quantidade") or 10)
    except (TypeError, ValueError):
        quantidade = 10
    quantidade = min(max(quantidade, 1), MAX_QUESTOES)
    if not assuntos:
        raise ValueError("Escolha pelo menos um assunto.")
    if folha not in FOLHAS:
        raise ValueError("Escolha a folha: A, B ou C.")
    if not titulo:
        # Nome automático (auditoria de UX de 30/12, U8): o aluno não precisa inventar um nome; renomeia depois se quiser.
        # A folha vai com o nome comum, "Folha A: Base" (achado V33 da auditoria de 30/12).
        from django.utils import timezone

        titulo = f"{assuntos[0]} · {NOME_FOLHA[folha].split(' · ')[0]} · {timezone.localdate():%d/%m}"[:120]
    if len(escolhidos) > MAX_NOS:
        raise ValueError(f"Escolha até {MAX_NOS} nós por treino.")
    nos = escolher_nos(aluno, assuntos, escolhidos, escopo)
    if not nos:
        raise ValueError("Esse assunto não tem nós no seu mapa.")
    return titulo, dict(escopo=escopo, assuntos=assuntos, nos=nos, escolhidos=escolhidos, folha=folha, quantidade=quantidade)


def vagas(pedido):
    """Distribui as questões entre os nós, um de cada vez: [{posicao, no, folha}]."""
    nos, q = pedido["nos"], pedido["quantidade"]
    return [dict(posicao=k + 1, no=nos[k % len(nos)], folha=pedido["folha"]) for k in range(q)]


def formato_antigo(pedido):
    return "folha" not in (pedido or {})


# Reaproveitar ---------------------------------------------------------------------------


def _respondidas(aluno):
    from .models import Resposta

    return Resposta.objects.filter(tentativa__aluno=aluno).values("posicao__questao_id")


def _da_prova_aberta(aluno):
    """Questões da prova do Método em andamento do aluno: o treino mostra o gabarito na entrega, então
    nunca reaproveita uma delas (achado M9 da auditoria de 28/12)."""
    from .diagnostica import atual

    d = atual(aluno)
    return [it["questao"] for it in d.itens if it.get("questao")] if d else []


def candidatas(aluno, no, folha):
    """Ids de questões guardadas do nó e da folha que o aluno nunca respondeu, na ordem de preferência."""
    from .duvidas import _fora
    from .models import FolhaGerada, NoAluno, Questao

    base = (Questao.objects.filter(no=no, folha=folha, lote__aprovado=True)
            .exclude(pk__in=_respondidas(aluno)).exclude(pk__in=_fora()).exclude(pk__in=_da_prova_aberta(aluno)))
    livres = list(base.filter(lote__trilha="livre").order_by("pk").values_list("pk", flat=True))
    dominados = set(NoAluno.objects.filter(aluno=aluno, situacao="dominado").values_list("no", flat=True))
    metodo = []
    if no in dominados:
        lotes = (FolhaGerada.objects.filter(tipo=folha, situacao="pronta", aluno=None, no__in=dominados)
                 .order_by("-versao", "pk").values_list("lote_id", flat=True))
        for lote in lotes:
            metodo += list(base.filter(lote_id=lote).order_by("pk").values_list("pk", flat=True))
    return list(dict.fromkeys(livres + metodo))


def _questao_dict(q):
    """A questão guardada no formato do material, marcada para reaproveitar (Lote.save só cria a posição)."""
    alts = sorted(q.alternativa_set.all(), key=lambda a: a.ordem)
    tags = {t: [x.nome for x in q.tags.all() if x.tipo == t] for t in ("mecanismos", "dimensoes")}
    return dict(
        reuso=q.pk, no=q.no, folha=q.folha, conteudo=q.conteudo, enunciado=q.enunciado, figura=q.figura,
        opcoes=[a.texto for a in alts], correta=next(k for k, a in enumerate(alts) if a.correta),
        etiquetas=[a.etiqueta or None for a in alts], resolucao=q.resolucao, nivel=None,
        mecanismos=tags["mecanismos"] or ["reaproveitada"], dimensoes=tags["dimensoes"] or ["reaproveitada"],
    )


def _teoria_de(questao_id):
    from .models import Posicao

    p = Posicao.objects.filter(questao_id=questao_id).select_related("lista").order_by("pk").first()
    return p.lista.teoria if p else ""


# Gerar o que falta ----------------------------------------------------------------------


def _papel(folha, k):
    if folha == "B":
        return "armadilha" if k % 3 == 1 else "direta"  # cerca de 30% caçam uma etiqueta, como no método
    return dict(A="bloco", C="banca")[folha]


def gerar_do_no(no, folha, n, resumo):
    """n questões novas do nó na folha, geradas e conferidas como nas folhas do método. Devolve (teoria, questões)."""
    from . import folhas
    from .ia import gerar_material

    f = SimpleNamespace(no=no, tipo=folha, versao=0, numero=0, etiqueta="", contexto={})
    proprias, herdadas = folhas.etiquetas_da_folha(no)
    codigos = [e["codigo"] for e in proprias + herdadas]
    teoria, saida = "", []
    for k0 in range(0, n, folhas.POR_CHAMADA):
        pedaco = [dict(posicao=k + 1, no=no, papel=_papel(folha, k), regra=folha)
                  for k in range(k0, min(n, k0 + folhas.POR_CHAMADA))]
        d = gerar_material(folhas.prompt_folha(f, pedaco, proprias, herdadas),
                           validador=folhas._validador_folha(pedaco, codigos))
        teoria = teoria or str(d.get("teoria") or "").strip()
        qs = folhas.conferir_folha(f, pedaco, d["questoes"], proprias, herdadas, codigos, resumo)
        for q in qs:
            q["folha"] = folha
            q.pop("regra", None)
            q.pop("marcas", None)
        saida += qs
    return teoria, saida


def _modelo():
    if os.getenv("OPENAI_BASE_URL"):
        return f"OpenRouter · {os.getenv('OPENAI_MODEL', 'openrouter/free')}"
    return f"OpenAI · {os.getenv('OPENAI_MODEL', 'gpt-4o-mini')}"


def montar(t):
    """Material do treino: questões reaproveitadas e, onde faltar, novas da IA."""
    from .models import Questao

    por_id = _por_id()
    vs = vagas(t.pedido)
    usadas, por_vaga, faltam, teorias = set(), {}, {}, {}
    for v in vs:
        cands = [i for i in candidatas(t.aluno, v["no"], v["folha"]) if i not in usadas]
        if cands:
            usadas.add(cands[0])
            por_vaga[v["posicao"]] = cands[0]
        else:
            faltam.setdefault(v["no"], []).append(v["posicao"])
    reusadas = {q.pk: q for q in Questao.objects.filter(pk__in=usadas).prefetch_related("alternativa_set", "tags")}
    questoes = {p: _questao_dict(reusadas[i]) for p, i in por_vaga.items()}
    resumo = dict(conferidas=0, refeitas=0, sem_marca=[])
    for no, posicoes in faltam.items():
        teoria, novas = gerar_do_no(no, t.pedido["folha"], len(posicoes), resumo)
        teorias[no] = teoria
        questoes.update(zip(posicoes, novas))
    for v in vs:
        if v["no"] not in teorias:
            teorias[v["no"]] = _teoria_de(questoes[v["posicao"]]["reuso"])
    nos = list(dict.fromkeys(v["no"] for v in vs))
    teoria = "\n\n".join(
        f"**{i} · {por_id[i]['nome']}**\n\n{teorias[i]}" for i in nos if teorias.get(i)
    )[:19000] or f"{NOME_FOLHA[t.pedido['folha']]}."
    return dict(
        plano=f"Treino livre: {t.titulo}",
        listas=[dict(titulo=t.titulo, teoria=teoria, questoes=[questoes[v["posicao"]] for v in vs])],
        conferencia=dict(resumo, em=timezone.now().isoformat(), reaproveitadas=len(por_vaga),
                         novas=sum(len(p) for p in faltam.values())),
    )


def gerar(treino_id):
    """Monta o treino e grava o resultado (worker)."""
    from .conferencia import ConferenciaReprovada
    from .gasto import TetoIAAtingido
    from .models import Lote, Pedido, TreinoLivre

    fechar_conexoes_velhas()
    t = TreinoLivre.objects.get(pk=treino_id)
    if t.status != "gerando" or t.excluido:
        return
    try:
        if formato_antigo(t.pedido):
            raise ValueError(MSG_ANTIGO)
        from .gasto import por_aluno

        with por_aluno(t.aluno_id, barrar=True):
            material = montar(t)
        pedido = Pedido.objects.filter(aluno=t.aluno).last()
        t.lote = Lote.objects.create(pedido=pedido, trilha="livre", modelo=_modelo()[:120], material=material, aprovado=True)
        t.status, t.erro = "pronto", ""
    except ConferenciaReprovada:
        t.status, t.erro = "erro", MSG_CONFERENCIA
    except TetoIAAtingido:
        t.status, t.erro = "erro", MSG_TETO
    except Exception as exc:
        t.status, t.erro = "erro", str(exc)[:500]
    # Só grava se o aluno não excluiu no meio (achado V19): o save inteiro trazia o treino de volta para a tela. As
    # questões novas do lote ficam guardadas e servem a outros treinos.
    TreinoLivre.objects.filter(pk=t.pk, status="gerando", excluido=False).update(
        status=t.status, erro=t.erro, lote=t.lote, atualizado=timezone.now())
    fechar_conexoes_velhas()


def disparar(treino_id):
    """O processo vortte-worker pega o pedido na fila. Em teste, gera na hora."""
    if os.getenv("TREINO_LIVRE_SINCRONO") == "1":
        return gerar(treino_id)


FILA_MAX = timedelta(hours=2)  # na fila sem o worker pegar: o worker parou


def vencer_parados(aluno):
    from .models import TreinoLivre

    from django.db.models import Q
    from django.db.models.functions import Coalesce

    # O prazo conta de quando o worker pegou o treino (pego_em), não de quando o treino entrou na fila (achado Q16 da
    # auditoria de 30/12). Na fila há mais de 2 h: o worker parou. A fila conta da hora em que o treino voltou para ela
    # no "Tentar de novo" (na_fila_em; vazia, a da criação): antes o toque num treino de mais de 2 h vencia na hora,
    # na própria resposta, e gastava uma das tentativas do dia (achado V7 da quinta auditoria).
    agora = timezone.now()
    pego = Q(pego_em__lt=agora - PRAZO)
    parado = Q(pego_em__isnull=True, fila_desde__lt=agora - FILA_MAX)
    (TreinoLivre.objects.filter(aluno=aluno, status="gerando").annotate(fila_desde=Coalesce("na_fila_em", "criado"))
     .filter(pego | parado).update(status="erro", erro=MSG_DEMOROU))


def pode_pedir(aluno):
    """Mensagem de por que o aluno não pode gerar agora, ou None. Chame dentro de transaction.atomic, logo
    antes de criar ou pôr o treino para gerar: a trava no aluno faz dois pedidos ao mesmo tempo contarem um
    depois do outro (achado B6). "Tentar de novo" também conta no limite do dia (achado B19)."""
    from .gasto import MSG_ALUNO, aluno_atingiu, atingido
    from .limites import contagem, travar_aluno
    from .models import TreinoLivre

    travar_aluno(aluno)
    vencer_parados(aluno)
    if atingido() or aluno_atingiu(aluno):
        return MSG_ALUNO
    # Só os que o aluno vê (achado V19): o excluído enquanto gerava é cancelado no DELETE e não ocupa a vaga.
    if TreinoLivre.objects.filter(aluno=aluno, status="gerando", excluido=False).count() >= MAX_GERANDO:
        return "Espere um dos treinos terminar de gerar antes de pedir outro."
    novos = TreinoLivre.objects.filter(aluno=aluno, criado__gte=timezone.now() - timedelta(days=1)).count()
    if novos + contagem("treino-tentar", aluno.pk, timedelta(days=1)) >= MAX_POR_DIA:
        return f"Limite de {MAX_POR_DIA} treinos por dia atingido. Tente amanhã."
    return None


def contar_tentativa(aluno):
    """Gerar de novo um treino que deu erro conta como um pedido do dia (achado B19)."""
    from .limites import contar

    contar("treino-tentar", aluno.pk, timedelta(days=1))
