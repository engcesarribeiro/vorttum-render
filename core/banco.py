"""Banco de questões compartilhado: as aplicações pedem questões por assunto.

Pedido do César (20/12): o banco é uma parte à parte, com todas as questões, sem separar por
aplicação. A Vortte Concursos usa o banco por dentro; Vortte Militares e o que vier depois pedem por
aqui, com uma chave por aplicação. O filtro por nível de 0 a 10 saiu em 30/12 com o resto da régua
(extinta em 26/12; César: "Não faz sentido tirar a régua e deixar algo que é consequência da régua").
Filtrar por nó e folha ficou para depois (decisão dele).

Chaves: BANCO_TOKENS no .env do droplet, no formato "militares:chave1,outra:chave2". Sem a variável,
as rotas respondem 404 (desligadas). A chave vai no cabeçalho Authorization: Bearer <chave>.

Rotas:
- GET /banco/resumo/      quantas questões há por assunto.
- GET /banco/questoes/    conteudo (parte do nome do assunto), quantidade
                          (1 a 50, padrão 10), excluir (ids separados por vírgula). Ordem aleatória.
                          Só questões em circulação (sem reporte pendente ou confirmado).
"""

import hmac
import os

from django.db.models import Count, Prefetch
from django.http import Http404, JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

MAX_QUANTIDADE = 50


def _apps():
    apps = {}
    for par in (os.getenv("BANCO_TOKENS") or "").split(","):
        nome, _, chave = par.strip().partition(":")
        if nome and len(chave) >= 16:
            apps[nome.strip()] = chave.strip()
    return apps


def _app(r):
    """Nome da aplicação dona da chave, ou None. Sem chaves configuradas, a rota não existe."""
    apps = _apps()
    if not apps:
        raise Http404()
    dado = r.headers.get("Authorization", "")
    if not dado.startswith("Bearer "):
        return None
    chave = dado[7:].strip()
    for nome, certa in apps.items():
        if hmac.compare_digest(chave.encode(), certa.encode()):
            return nome
    return None


def _negado():
    return JsonResponse(dict(erro="Chave inválida."), status=401)


def disponiveis():
    """Questões que podem sair do banco: com gabarito e em circulação."""
    from .models import Questao
    from .reportes import fora

    return (
        Questao.objects.filter(alternativa__correta=True)
        .exclude(pk__in=fora())
        .distinct()
    )


def _numero(v, tipo=float):
    try:
        return tipo(v)
    except (TypeError, ValueError):
        return None


@never_cache
@require_GET
def resumo(r):
    if not _app(r):
        return _negado()
    qs = disponiveis()
    assuntos = qs.values_list("conteudo").annotate(n=Count("pk", distinct=True)).order_by("conteudo")
    return JsonResponse(dict(
        total=qs.count(),
        assuntos=[dict(conteudo=c, quantidade=q) for c, q in assuntos],
    ))


@never_cache
@require_GET
def questoes(r):
    from .models import Alternativa

    if not _app(r):
        return _negado()
    g = r.GET
    qs = disponiveis()
    if g.get("conteudo"):
        qs = qs.filter(conteudo__icontains=g["conteudo"].strip()[:150])
    excluir = [x for x in (_numero(p, int) for p in (g.get("excluir") or "").split(",")[:500]) if x]
    if excluir:
        qs = qs.exclude(pk__in=excluir)
    n = _numero(g.get("quantidade"), int) or 10
    n = max(1, min(MAX_QUANTIDADE, n))
    ids = list(qs.order_by("?").values_list("pk", flat=True)[:n])
    from .models import Questao

    itens = (
        Questao.objects.filter(pk__in=ids)
        .prefetch_related("tags", "imagens", Prefetch("alternativa_set", queryset=Alternativa.objects.order_by("ordem")))
    )
    por_id = {q.pk: q for q in itens}
    saida = []
    for pk in ids:
        q = por_id[pk]
        alts = list(q.alternativa_set.all())
        imagens = []
        for m in q.imagens.all():
            d = m.dados()
            d["src"] = r.build_absolute_uri(d["src"])
            imagens.append(d)
        saida.append(dict(
            id=q.pk, origem=q.origem, conteudo=q.conteudo, enunciado=q.enunciado, figura=q.figura,
            imagens=imagens, opcoes=[a.texto for a in alts],
            correta=next(i for i, a in enumerate(alts) if a.correta),
            resolucao=q.resolucao,
            mecanismos=[t.nome for t in q.tags.all() if t.tipo == "mecanismos"],
            dimensoes=[t.nome for t in q.tags.all() if t.tipo == "dimensoes"],
        ))
    return JsonResponse(dict(questoes=saida, total=qs.count()))
