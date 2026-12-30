"""Banco de Dúvidas (Metodologia Vortte, fases 1 e 2).

Toda questão que o aluno tenta e não resolve (errou ou marcou "Não sei") entra no
banco, numa lista, num treino ou no método (core/respostas_metodo.py; a escada daqui não mexe no nó). Em branco ou pulada não conta como tentativa: a questão continua inédita.
Acertar a questão sozinho (refazendo no banco ou numa lista) tira do banco como
resolvida. Errar de novo uma questão resolvida ou concluída devolve ao banco.

Escada de auxílio (fase 2). A 1ª tentativa é o erro na lista ou treino. No banco:
2ª tentativa sozinho; 3ª com a explicação guiada (core/explicacao.py), gerada pela IA na hora
em que o aluno abre essa tentativa (pedido do César, 27/12); 4ª em diante
lendo a resolução completa antes de tentar sozinho. Acertou sozinho em qualquer
degrau: sai do banco. O app não chama o aluno: ele vem ao banco na hora de estudo dele.

Reincidente (fase 3). A recuperada que o aluno erra de novo numa lista ou treino volta
ao banco e a escada recomeça. Depois de 2 recaídas, antes de refazer ele revisa a
teoria da lista de onde a questão veio. Sem prazo de revisão por enquanto: o jeito de
trazer a recuperada de volta ainda vai ser definido.

Histórico. Cada entrada e saída fica gravada com data e horário (MovimentoDuvida).
Tentativas contam a resposta numa lista ou treino (errada, certa ou "Não sei") e cada
refação no banco: desde a última entrada (o erro que trouxe a questão conta) e desde a
última saída. A tag aposentada é marcada à mão até a regra ser definida.
"""

import bisect
import json

from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from .entrada import ler_json

ESTADOS = ("inedita", "concluida", "duvida", "resolvida")
SOZINHO, GUIADA, RESOLUCAO = 0, 1, 2
RECAIDAS_TEORIA = 2  # recaídas para a questão virar reincidente e pedir a teoria


def degrau(d):
    """Número da próxima tentativa (2, 3 ou 4): a 1ª foi o erro na lista ou treino."""
    return d.auxilio + 2


def proximo_auxilio(atual, visto):
    """Depois de errar no banco: sobe um degrau se o aluno viu a ajuda do degrau atual.

    Sem a explicação pronta (a IA falhou ou ainda gerava) ele tentou sozinho: fica no
    mesmo degrau para receber a ajuda na próxima. Depois da resolução completa, fica nela.
    """
    return max(atual, min(visto + 1, RESOLUCAO)) if visto >= atual else atual


def tentou(alternativa, estado):
    """Questão tentada: marcou uma alternativa ou disse que não sabe resolver."""
    return alternativa is not None or estado == "Não sei"


def reincidente(d):
    return d.vezes - 1 >= RECAIDAS_TEORIA


def registrar(aluno, questao_id, certo, quando=None, origem=None):
    """Aplica uma resposta tentada ao banco. Devolve a dúvida (ou None)."""
    from .models import Duvida

    from .models import MovimentoDuvida

    quando = quando or timezone.now()
    d = Duvida.objects.select_for_update().filter(aluno=aluno, questao_id=questao_id).first()
    if certo:
        if d is None:
            return None
        if d.situacao == "aberta":
            d.situacao, d.resolvida_em = "resolvida", quando
            MovimentoDuvida.objects.create(duvida=d, tipo="saiu", em=quando)
        d.acertos_seguidos += 1
        d.save()
        return d
    if d is None:
        d = Duvida.objects.create(aluno=aluno, questao_id=questao_id, origem=origem, entrou_em=quando)
        MovimentoDuvida.objects.create(duvida=d, tipo="entrou", em=quando)
        return d
    if d.situacao == "resolvida":
        d.situacao, d.resolvida_em, d.vezes = "aberta", None, d.vezes + 1
        d.entrou_em, d.origem, d.auxilio = quando, origem, 0
        MovimentoDuvida.objects.create(duvida=d, tipo="entrou", em=quando)
    d.acertos_seguidos = 0
    d.save()
    return d


def tentativas_por_questao(aluno):
    """Quando o aluno tentou cada questão, em ordem: respostas tentadas em listas e
    treinos (errada, certa ou "Não sei") e refações no banco."""
    from .models import RefacaoDuvida, Resposta

    vezes = {}
    for qid, alt, estado, em in Resposta.objects.filter(tentativa__aluno=aluno).values_list(
        "posicao__questao_id", "alternativa_id", "estado", "tentativa__criada"
    ):
        if tentou(alt, estado):
            vezes.setdefault(qid, []).append(em)
    for qid, em in RefacaoDuvida.objects.filter(duvida__aluno=aluno).values_list("duvida__questao_id", "criada"):
        vezes.setdefault(qid, []).append(em)
    from .respostas_metodo import tentativas as do_metodo

    for qid, em in do_metodo(aluno):
        vezes.setdefault(qid, []).append(em)
    for v in vezes.values():
        v.sort()
    return vezes


def historico(d, vezes):
    """Entradas e saídas da questão e tentativas desde a última entrada e desde a última saída."""
    movs = list(d.movimentos.all())
    v = vezes.get(d.questao_id, [])
    entrada = max((m.em for m in movs if m.tipo == "entrou"), default=d.entrou_em)
    saida = max((m.em for m in movs if m.tipo == "saiu"), default=d.resolvida_em)
    return dict(
        historico=[dict(tipo=m.tipo, em=m.em.isoformat()) for m in movs],
        # O erro que trouxe a questão tem o mesmo horário da entrada e conta.
        tentativas_entrada=len(v) - bisect.bisect_left(v, entrada),
        # O acerto que tirou a questão tem o mesmo horário da saída e não conta.
        tentativas_saida=None if saida is None else len(v) - bisect.bisect_right(v, saida),
    )


def registrar_resposta(resposta):
    """Chamado na entrega de lista ou treino, para cada resposta gravada."""
    alt = resposta.alternativa
    if not tentou(alt, resposta.estado):
        return None
    return registrar(
        resposta.tentativa.aluno, resposta.posicao.questao_id, bool(alt and alt.correta),
        quando=resposta.tentativa.criada, origem=resposta,
    )


def _fora(aluno=None):
    from .reportes import fora

    return fora(aluno)


def resumo(aluno, ids_visiveis=()):
    """Quantas questões o aluno tem em cada estado.

    `ids_visiveis` são as questões das listas e treinos que ele enxerga hoje,
    para contar as inéditas.
    """
    from .models import Duvida, Resposta

    abertas = resolvidas = 0
    no_banco = set()
    for qid, sit in Duvida.objects.filter(aluno=aluno).exclude(questao_id__in=_fora(aluno)).values_list("questao_id", "situacao"):
        no_banco.add(qid)
        if sit == "aberta":
            abertas += 1
        else:
            resolvidas += 1
    tentadas = set()
    for qid, alt, estado in Resposta.objects.filter(tentativa__aluno=aluno).values_list(
        "posicao__questao_id", "alternativa_id", "estado"
    ):
        if tentou(alt, estado):
            tentadas.add(qid)
    from .respostas_metodo import tentativas as do_metodo

    tentadas |= {qid for qid, _ in do_metodo(aluno)}
    visiveis = set(ids_visiveis)
    return dict(
        duvida=abertas,
        resolvida=resolvidas,
        concluida=len(tentadas - no_banco),
        inedita=len(visiveis - tentadas - no_banco),
    )


def questao_para_aluno(q):
    """Questão sem gabarito, no formato que o app usa nas listas."""
    imagens = [m.dados() for m in q.imagens.all()]
    return dict(
        id=q.pk,
        enunciado=q.enunciado,
        # Com a figura original, a versão reconstruída não aparece.
        figura=None if imagens else q.figura,
        imagens=imagens,
        opcoes=[a.texto for a in sorted(q.alternativa_set.all(), key=lambda a: a.ordem)],
    )


def _origem(d, treinos):
    r = d.origem
    if not r:
        # Questão que veio do método (folha, revisão ou prova): o nó dela.
        if not d.questao.no:
            return ""
        from .fila import _por_id

        no = _por_id().get(d.questao.no)
        return f"Método · {d.questao.no}" + (f" {no['nome']}" if no else "")
    lista = r.tentativa.lista
    if lista.lote.trilha == "livre":
        return "Treino · " + treinos.get(lista.lote_id, lista.titulo)
    return "Lista · " + lista.titulo


def _item(d, treinos, vezes, teorias=frozenset()):
    from .explicacao import para_aluno

    q = d.questao
    extra = {}
    if q.no and q.no in teorias:
        extra["teoria_no"] = q.no  # botão "Teoria do nó" (core/teoria.py, César, 29/12)
    if d.situacao == "aberta" and d.auxilio == GUIADA:
        # Só a 3ª tentativa: "faltando" até o aluno abrir, e aí a tela pede a geração.
        extra["explicacao"] = para_aluno(next((e for e in d.explicacoes.all() if e.rodada == d.entrou_em), None))
    if d.situacao == "aberta" and d.auxilio >= RESOLUCAO:
        extra["resolucao"] = q.resolucao
    if d.situacao == "aberta" and reincidente(d) and d.origem:
        # Recaiu de novo: antes de refazer, o aluno volta à teoria da lista de onde a questão veio.
        lista = d.origem.tentativa.lista
        if lista.teoria.strip():
            extra["teoria"] = dict(titulo=lista.titulo, texto=lista.teoria)
    return dict(
        id=d.pk,
        situacao=d.situacao,
        assunto=q.conteudo,
        origem=_origem(d, treinos),
        entrou_em=d.entrou_em.isoformat(),
        resolvida_em=d.resolvida_em.isoformat() if d.resolvida_em else None,
        vezes=d.vezes,
        reincidente=reincidente(d),
        aposentada=d.aposentada,
        tentativas=d.tentativas,
        auxilio=d.auxilio,
        degrau=degrau(d),
        questao=questao_para_aluno(q),
        **historico(d, vezes),
        **extra,
    )


def itens(aluno):
    from django.db.models import Prefetch

    from .models import Duvida, ExplicacaoGuiada, TreinoLivre

    treinos = dict(TreinoLivre.objects.filter(aluno=aluno, lote__isnull=False).values_list("lote_id", "titulo"))
    qs = (
        Duvida.objects.filter(aluno=aluno)
        .exclude(questao_id__in=_fora(aluno))
        .select_related("questao", "origem__tentativa__lista__lote")
        .prefetch_related("questao__imagens", "questao__alternativa_set", "movimentos",
                          Prefetch("explicacoes", queryset=ExplicacaoGuiada.objects.order_by("-criada")))
    )
    vezes = tentativas_por_questao(aluno)
    from .teoria import nos_publicados

    teorias = nos_publicados()
    # Abertas primeiro, da que está há mais tempo no banco; depois as resolvidas mais recentes.
    abertas = [_item(d, treinos, vezes, teorias) for d in qs if d.situacao == "aberta"]
    resolvidas = sorted(
        (_item(d, treinos, vezes, teorias) for d in qs if d.situacao == "resolvida"), key=lambda x: x["resolvida_em"] or "", reverse=True
    )
    return abertas + resolvidas[:50]


@login_required
def banco(r):
    """GET: o Banco de Dúvidas do aluno."""
    if r.method != "GET":
        return HttpResponseBadRequest()
    return JsonResponse(dict(itens=itens(r.user), resumo=resumo(r.user, _ids_visiveis(r.user))))


def _ids_visiveis(aluno):
    """Questões das listas e treinos que o aluno enxerga hoje (para contar as inéditas)."""
    from django.db.models import Q

    from .models import Pedido, Posicao, TreinoLivre

    p = Pedido.objects.filter(aluno=aluno).last()
    if not p:
        return set()
    from .listas_antigas import feitas

    listas = [l.pk for l, _ in feitas(aluno)]
    treinos = TreinoLivre.objects.filter(aluno=aluno, excluido=False, status="pronto", lote__isnull=False)
    qs = Posicao.objects.filter(
        Q(lista_id__in=listas)
        | Q(lista__lote__pedido=p, lista__lote__aprovado=True) & ~Q(lista__lote__trilha="livre")
        | Q(lista__lote__in=treinos.values("lote_id"))
    ).exclude(questao_id__in=_fora(aluno))
    return set(qs.values_list("questao_id", flat=True))


def _da_vez(r, pk):
    from .models import Duvida

    return get_object_or_404(Duvida.objects.exclude(questao_id__in=_fora(r.user)), pk=pk, aluno=r.user)


@login_required
@transaction.atomic
def refazer(r, pk):
    """POST {pick: índice ou null, nao_sei: bool, segundos, auxilio: ajuda que o aluno viu}.

    Corrige sem mostrar o gabarito se errar e sobe a escada de auxílio.
    """
    from .explicacao import atual
    from .models import Duvida, RefacaoDuvida

    if r.method != "POST":
        return HttpResponseBadRequest()
    d = _da_vez(r, pk)
    d = Duvida.objects.select_for_update().get(pk=d.pk)
    if d.situacao != "aberta":
        return JsonResponse(dict(erro="Essa questão já saiu do seu Banco de Dúvidas."), status=400)
    try:
        dados = ler_json(r.body)
        pick = dados.get("pick")
        nao_sei = bool(dados.get("nao_sei"))
        segundos = max(0, min(int(dados.get("segundos") or 0), 6 * 3600))
        visto = max(0, min(int(dados.get("auxilio") or 0), d.auxilio))
    except (ValueError, TypeError, AttributeError):
        return HttpResponseBadRequest()
    alts = list(d.questao.alternativa_set.order_by("ordem"))
    if nao_sei:
        alt = None
    elif type(pick) is int and 0 <= pick < len(alts):
        alt = alts[pick]
    else:
        return JsonResponse(dict(erro="Escolha uma alternativa ou toque em Não sei resolver."), status=400)
    if visto == GUIADA:
        # Só conta como vista a explicação que estava pronta na tela.
        e = atual(d)
        if not (e and e.situacao == "pronta"):
            visto = SOZINHO
    acertou = bool(alt and alt.correta)
    RefacaoDuvida.objects.create(duvida=d, alternativa=alt, acertou=acertou, nao_sei=nao_sei,
                                 segundos=segundos, auxilio=visto, viu_resolucao=visto == RESOLUCAO)
    d.tentativas += 1
    if not acertou:
        d.auxilio = proximo_auxilio(d.auxilio, visto)
    d.save(update_fields=["tentativas", "auxilio", "atualizada"])
    d = registrar(r.user, d.questao_id, acertou, origem=d.origem)
    out = dict(acertou=acertou, situacao=d.situacao, degrau=degrau(d), auxilio=d.auxilio,
               reincidente=reincidente(d), resumo=resumo(r.user, _ids_visiveis(r.user)))
    if acertou:
        out.update(correta=[a.ordem for a in alts if a.correta][0], resolucao=d.questao.resolucao)
    return JsonResponse(out)


@login_required
def explicacao(r, pk):
    """Explicação guiada da 3ª tentativa, gerada na hora em que o aluno abre essa tentativa.

    GET: como está (a tela confere enquanto a IA prepara). POST: o aluno abriu a 3ª tentativa
    (ou tocou em "Tentar de novo"): gera se ainda não existe ou se a anterior deu erro.
    """
    from .explicacao import abrir, atual, para_aluno, vencer_paradas
    from .models import Duvida

    if r.method not in ("GET", "POST"):
        return HttpResponseBadRequest()
    d = _da_vez(r, pk)
    if d.situacao != "aberta" or d.auxilio != GUIADA:
        return JsonResponse(dict(erro="A explicação guiada é só da 3ª tentativa."), status=400)
    if r.method == "GET":
        vencer_paradas()
        return JsonResponse(dict(explicacao=para_aluno(atual(d))))
    with transaction.atomic():  # dois toques ao mesmo tempo não geram duas explicações
        e = abrir(Duvida.objects.select_for_update().get(pk=d.pk))
    return JsonResponse(dict(explicacao=para_aluno(e)))


def exportar(aluno):
    """Parte do Banco de Dúvidas no "Baixar meus dados" (LGPD)."""
    from .models import Duvida

    return [
        dict(questao=d.questao_id, situacao=d.situacao, entrou_em=d.entrou_em.isoformat(),
             resolvida_em=d.resolvida_em.isoformat() if d.resolvida_em else None, vezes=d.vezes,
             proxima_tentativa=degrau(d), aposentada=d.aposentada,
             entradas_e_saidas=[dict(tipo=m.tipo, em=m.em.isoformat()) for m in d.movimentos.all()],
             refacoes=[dict(em=x.criada.isoformat(), acertou=x.acertou, nao_sei=x.nao_sei,
                            segundos=x.segundos, ajuda=x.auxilio, viu_resolucao=x.viu_resolucao) for x in d.refacoes.all()])
        for d in Duvida.objects.filter(aluno=aluno).prefetch_related("refacoes", "movimentos")
    ]
