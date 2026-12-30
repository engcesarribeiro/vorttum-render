from django.db.models import Q, Count, Avg, Prefetch, BooleanField, Case, Value, When
from django.http import JsonResponse, HttpResponseForbidden
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET
from .models import Caderno, Questao, Tag, Alternativa, Referencia
from .perfil import fonte, perfil_bb, BB, CARGOS, CONCURSOS, TODAS, referencias, referencias_concursos, rotulo_caderno, sigla_instituicao
import uuid


def autorizado(user):
    return user.is_active and user.is_staff and user.has_perm("core.view_questao")


@never_cache
@login_required
@require_GET
def catalogo(request):
    if not autorizado(request.user):
        return HttpResponseForbidden()
    qs = Questao.objects.select_related(
        "lote__pedido", "referencia__caderno__edicao__concurso", "referencia__assunto"
    ).prefetch_related(
        "tags",
        "imagens",
        "posicao_set__lista",
        Prefetch("alternativa_set", queryset=Alternativa.objects.order_by("ordem")),
    )
    recorte = request.GET.get("recorte", "")
    banco = request.GET.get("banco") or BB
    # Seletor "Histórico de provas" (César, 30/12: "O ideal não seria por instituição?"): "Todas as provas",
    # os bancos e o ITA, e cada instituição dos concursos públicos (Petrobras, PM-SP...). As provas de cada
    # instituição ficam no filtro Acervo, como nos bancos.
    instituicoes = {}
    for inst in referencias_concursos().values_list("caderno__edicao__concurso__instituicao", flat=True).distinct():
        instituicoes.setdefault(sigla_instituicao(inst), []).append(inst)
    if banco in CARGOS:
        refs = referencias(banco)
    elif banco == TODAS:
        refs = Referencia.objects.filter(questao__origem="oficial")
    elif banco == CONCURSOS:
        refs = referencias_concursos()
    elif banco in instituicoes:
        refs = referencias_concursos().filter(caderno__edicao__concurso__instituicao__in=instituicoes[banco])
    else:
        return JsonResponse({"erro":"Banco desconhecido"},status=400)
    do_banco = Q(referencia__in=refs) | Q(referencia__isnull=True)
    qs = qs.filter(do_banco)
    # Rótulo do caderno -> ids (um rótulo pode juntar mais de um caderno com o mesmo ano e código).
    cadernos = {}
    for c in Caderno.objects.filter(pk__in=refs.values("caderno_id")).select_related("edicao__concurso"):
        cadernos.setdefault(rotulo_caderno(c, completo=banco == TODAS), []).append(c.pk)
    if recorte:
        qs = _recorte(qs, recorte, cadernos)
    text = request.GET.get("q", "").strip()[:150]
    if text:
        qs = _texto(qs, text)
    for tipo in ("mecanismos", "dimensoes"):
        if request.GET.get(tipo):
            qs = qs.filter(tags__tipo=tipo, tags__nome=request.GET[tipo])
    page = Paginator(qs.order_by("pk"), 20).get_page(request.GET.get("pagina", 1))
    items = list(page)
    stats = {s["questao_id"]: s for s in estatisticas(items)}
    rows = []
    for q in items:
        choices = list(q.alternativa_set.all())
        tags = list(q.tags.all())
        rows.append(
            dict(
                id=q.pk,
                referencia=fonte(q),
                conteudo=q.conteudo,
                enunciado=q.enunciado,
                figura=q.figura,
                imagens=[m.dados() for m in q.imagens.all()],
                resolucao=q.resolucao,
                opcoes=[a.texto for a in choices],
                correta=next((i for i, a in enumerate(choices) if a.correta), None),
                origem=q.get_origem_display(),
                modelo=q.lote.modelo if q.lote else "",
                listas=[f"{p.lista.titulo} · Q{p.ordem}" for p in q.posicao_set.all()],
                mecanismos=[t.nome for t in tags if t.tipo == "mecanismos"],
                dimensoes=[t.nome for t in tags if t.tipo == "dimensoes"],
                stats=stats.get(q.pk),
            )
        )
    filters = {
        tipo: list(
            Tag.objects.filter(tipo=tipo)
            .order_by("nome")
            .values_list("nome", flat=True)
        )
        for tipo in ["mecanismos", "dimensoes"]
    }
    filters["recorte"] = [
        "Históricas", "Com figura",
        "Autorais",
        "Anuladas",
        "Matemática",
        "Matemática Financeira",
        "Probabilidade e Estatística", "Raciocínio Lógico",
        *sorted(cadernos),
    ]
    contagens = _contagens(
        Questao.objects.filter(do_banco), cadernos, filters,
        dict(recorte=recorte, q=text,
             mecanismos=request.GET.get("mecanismos", ""), dimensoes=request.GET.get("dimensoes", "")),
    )
    return JsonResponse(
        dict(
            rows=rows,
            perfil=perfil_bb(banco) if banco in CARGOS else None,
            instituicoes=sorted(instituicoes, key=str.casefold),
            total=page.paginator.count,
            pages=page.paginator.num_pages,
            page=page.number,
            filters=filters,
            contagens=contagens,
        )
    )


def _recorte(qs, recorte, cadernos):
    if recorte == "Históricas":
        return qs.filter(referencia__isnull=False)
    if recorte == "Com figura":
        return qs.filter(Q(figura__isnull=False) | Q(imagens__isnull=False)).distinct()
    if recorte == "Anuladas":
        return qs.filter(referencia__anulada=True)
    if recorte == "Autorais":
        return qs.filter(origem="ia")
    if recorte in cadernos:
        return qs.filter(referencia__caderno_id__in=cadernos[recorte])
    return qs.filter(referencia__assunto__disciplina=recorte)


def _texto(qs, text):
    cond = (
        Q(conteudo__icontains=text)
        | Q(enunciado__icontains=text)
        | Q(tags__nome__icontains=text)
        | Q(posicao__lista__titulo__icontains=text)
    )
    try:
        cond |= Q(referencia__id=uuid.UUID(text))
    except ValueError:
        pass
    if text.isascii() and text.isdigit() and len(text) < 18:
        cond |= Q(pk=int(text))
    return qs.filter(cond).distinct()


def _chave(v):
    # Mesma escrita do String() do navegador: 3.0 vira "3", 3.5 fica "3.5".
    return str(int(v)) if isinstance(v, float) and v.is_integer() else str(v)


def _contagens(base, cadernos, filters, ativos):
    """Filtros que dependem uns dos outros (pedido do César, 30/12/2026): para cada filtro,
    quantas questões cada opção teria com a busca e os OUTROS filtros que estão valendo.
    A conta de um filtro ignora a escolha dele mesmo, para dar para trocar sem limpar.
    "" é a contagem de "Todos". Mesmos filtros da lista (`_recorte`), montados em conjuntos de ids.

    Achado V30 da auditoria de 30/12: o Acervo fazia uma consulta por prova (114 com 91 cadernos). Agora são
    4 consultas fixas (questões, figuras, referências e etiquetas), com qualquer número de provas; só a busca
    por texto soma uma."""
    from .models import Imagem

    todos, autorais, com_figura = set(), set(), set()
    for pk, origem, fig in base.annotate(
        _fig=Case(When(figura__isnull=False, then=Value(True)), default=Value(False), output_field=BooleanField())
    ).values_list("pk", "origem", "_fig"):
        todos.add(pk)
        if origem == "ia":
            autorais.add(pk)
        if fig:
            com_figura.add(pk)
    com_figura |= set(Imagem.objects.filter(questao__in=base).values_list("questao_id", flat=True))
    historicas, anuladas, por_caderno, por_disciplina = set(), set(), {}, {}
    for qid, caderno, anulada, disciplina in Referencia.objects.filter(questao__in=base).values_list(
        "questao_id", "caderno_id", "anulada", "assunto__disciplina"
    ):
        historicas.add(qid)
        if anulada:
            anuladas.add(qid)
        por_caderno.setdefault(caderno, set()).add(qid)
        por_disciplina.setdefault(disciplina, set()).add(qid)
    fixos = {"Históricas": historicas, "Com figura": com_figura, "Anuladas": anuladas, "Autorais": autorais}

    def recorte(r):  # mesma ordem de `_recorte`: fixos, cadernos, disciplina
        if r in fixos:
            return fixos[r]
        if r in cadernos:
            return set().union(*(por_caderno.get(c, set()) for c in cadernos[r]))
        return por_disciplina.get(r, set())

    por_tag = {"mecanismos": {}, "dimensoes": {}}
    for qid, tipo, nome in Questao.tags.through.objects.filter(
        tag__tipo__in=por_tag, questao_id__in=base.values("pk")
    ).values_list("questao_id", "tag__tipo", "tag__nome"):
        por_tag[tipo].setdefault(nome, set()).add(qid)
    opcoes = {
        "recorte": {r: recorte(r) for r in filters["recorte"]},
        "mecanismos": {n: por_tag["mecanismos"].get(n, set()) for n in filters["mecanismos"]},
        "dimensoes": {n: por_tag["dimensoes"].get(n, set()) for n in filters["dimensoes"]},
    }
    valendo = {}
    if ativos["recorte"]:
        valendo["recorte"] = recorte(ativos["recorte"])
    if ativos["q"]:
        valendo["q"] = set(_texto(base, ativos["q"]).values_list("pk", flat=True))
    for tipo in ("mecanismos", "dimensoes"):
        if ativos[tipo]:
            valendo[tipo] = por_tag[tipo].get(ativos[tipo], set())
    saida = {}
    for campo, ops in opcoes.items():
        resto = set(todos)
        for outro, conj in valendo.items():
            if outro != campo:
                resto &= conj
        saida[campo] = {"": len(resto), **{_chave(o): len(resto & c) for o, c in ops.items()}}
    return saida


def estatisticas(items):
    from .models import Resposta, Posicao
    from django.db.models import Min

    from .aluno_teste import ids

    # Cada aluno conta uma vez por questão, mesmo que apareça em várias listas.
    # O aluno de teste do admin fica de fora.
    teste = ids()
    primeiras = (
        Resposta.objects.filter(posicao__questao__in=items)
        .exclude(tentativa__aluno_id__in=teste)
        .values("posicao__questao_id", "tentativa__aluno_id")
        .annotate(inicial=Min("pk"))
        .values("inicial")
    )
    reais = Q(
        resposta__in=Resposta.objects.filter(posicao__questao__in=items).exclude(tentativa__aluno_id__in=teste)
    )
    return (
        Posicao.objects.filter(questao__in=items)
        .values("questao_id")
        .annotate(
            total=Count("resposta", filter=reais),
            media=Avg("resposta__segundos", filter=reais),
            amostra=Count("resposta", filter=Q(resposta__in=primeiras)),
            acertos=Count(
                "resposta",
                filter=Q(resposta__in=primeiras, resposta__alternativa__correta=True),
            ),
            brancos=Count(
                "resposta",
                filter=Q(resposta__in=primeiras, resposta__alternativa__isnull=True),
            ),
        )
    )
