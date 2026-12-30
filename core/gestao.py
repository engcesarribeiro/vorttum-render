"""Admin do app (/#admin): as rotinas que antes só existiam no /painel/ do Django.

Tudo aqui devolve JSON para o dist/admin.js. Só entra quem passa em catalogo.autorizado
(equipe com acesso ao acervo); cada ação ainda confere a permissão do Django
correspondente, igual ao /painel/.
"""

import json
from datetime import timedelta
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Count, Q
from django.http import HttpResponseBadRequest, HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.cache import never_cache

from .catalogo import autorizado
from .models import Lote, Pedido, ReporteErro, TreinoLivre
from .entrada import ler_json

POR_PAGINA = 30


def equipe(view):
    @wraps(view)
    @never_cache
    @login_required
    def dentro(r, *a, **k):
        if not autorizado(r.user):
            return HttpResponseForbidden()
        if r.method not in ("GET", "POST"):
            return HttpResponseBadRequest()
        return view(r, *a, **k)

    return dentro


def _corpo(r):
    try:
        d = ler_json(r.body or b"{}")
    except ValueError:
        return {}
    return d if isinstance(d, dict) else {}


def ve_alunos(u):
    """Ver nome, e-mail, WhatsApp, cidade e preparação dos alunos (achado M8 da auditoria).

    Ser da equipe do acervo não basta: precisa poder ver ou mudar usuários (auth.view_user ou
    auth.change_user). Revisor de questões trabalha sem os dados de contato dos alunos."""
    return u.has_perm("auth.view_user") or u.has_perm("auth.change_user")


def _negado(msg="Seu usuário não tem permissão para isso."):
    return JsonResponse(dict(erro=msg), status=403)


def _quando(d):
    return timezone.localtime(d).isoformat() if d else None


def _nome(u):
    if not u:
        return "Conta excluída"
    return u.get_full_name() or u.username


# Início ---------------------------------------------------------------------------


def _gasto():
    from .gasto import hoje, teto

    from .conversa import gasto_hoje

    g = hoje()
    # estimadas: chamadas que caíram antes da resposta, com custo estimado por cima (achado V5 da quinta auditoria)
    return dict(custo=round(g["custo"], 4), chamadas=g["chamadas"], teto=teto(), conversas=gasto_hoje(),
                estimadas=g["estimadas"], custo_estimado=round(g["custo_estimado"], 4))


def _editais_abertos():
    from .models import PedidoEdital

    c = dict(PedidoEdital.objects.values_list("situacao").annotate(n=Count("pk")))
    return dict(conferir=c.get("pronto", 0) + c.get("nao_achou", 0) + c.get("erro", 0), buscando=c.get("pesquisando", 0))


def _teorias_abertas():
    """Teorias que esperam a equipe, para o "Esperando você" do Início (auditoria de UX de 30/12, A1)."""
    from .models import TeoriaNo

    c = dict(TeoriaNo.objects.values_list("situacao").annotate(n=Count("pk")))
    return dict(conferir=c.get("conferir", 0), erro=c.get("erro", 0))


@equipe
def resumo(r):
    from . import cadastro
    from .aluno_teste import ids, situacao
    from .treino_livre import MSG_CANCELADO

    semana = timezone.now() - timedelta(days=7)
    # O aluno de teste do admin não entra nos números.
    teste = ids()
    alunos_reais = User.objects.exclude(pk__in=teste)
    treinos_reais = TreinoLivre.objects.exclude(aluno_id__in=teste)
    erros = (
        treinos_reais.filter(status="erro", criado__gte=semana)
        .exclude(erro=MSG_CANCELADO)  # excluído pelo aluno enquanto gerava não é falha (achado V19)
        .select_related("aluno")
        .order_by("-criado")[:5]
    )
    from .saldo import situacao as saldo

    ver = ve_alunos(r.user)
    return JsonResponse(
        dict(
            gasto=dict(_gasto(), saldo=saldo()),
            reportes=ReporteErro.objects.filter(situacao="pendente").count(),
            rascunhos=Lote.objects.filter(aprovado=False).count(),
            alunos=alunos_reais.filter(is_active=True, is_staff=False).count(),
            novos=alunos_reais.filter(date_joined__gte=semana, is_staff=False).count(),
            treinos=treinos_reais.filter(criado__gte=semana).count(),
            editais=_editais_abertos(),
            teorias=_teorias_abertas(),
            teste=situacao(),
            custo_ia=_custo_ia_curto(),
            # o link de cadastro só para quem pode criar contas (achado N15)
            cadastro=cadastro.situacao(r) if r.user.has_perm("auth.add_user") else None,
            treinos_erro=[
                dict(id=t.pk, titulo=t.titulo, aluno=_nome(t.aluno) if ver else "", aluno_id=t.aluno_id if ver else None,
                     erro=t.erro[:200], criado=_quando(t.criado))
                for t in erros
            ],
            permissoes=dict(
                ver_alunos=ver,
                lotes=r.user.has_perm("core.change_lote"),
                reportes=r.user.has_perm("core.change_reporteerro"),
                alunos=r.user.has_perm("auth.change_user"),
                cadastro=r.user.has_perm("auth.add_user"),
            ),
        )
    )


def _custo_ia_curto():
    """O último teste de custo da IA, para o card do Início (a tela do teste traz o resto)."""
    from .teste_custo import resumo

    return resumo()


# Reportes de erro --------------------------------------------------------------------

SITUACOES = dict(ReporteErro.SITUACOES)


def _reporte(x, ver=True):
    q = x.questao
    alts = sorted(q.alternativa_set.all(), key=lambda a: a.ordem)
    return dict(
        id=x.pk,
        situacao=x.situacao,
        situacao_nome=SITUACOES.get(x.situacao, x.situacao),
        criado=_quando(x.criado),
        revisado_em=_quando(x.revisado_em),
        revisado_por=_nome(x.revisado_por) if x.revisado_por_id else "",
        comentario=x.comentario,
        aluno=_nome(x.aluno) if ver else "",
        questao=dict(
            id=q.pk,
            conteudo=q.conteudo,
            enunciado=q.enunciado,
            opcoes=[a.texto for a in alts],
            correta=next((i for i, a in enumerate(alts) if a.correta), None),
            resolucao=q.resolucao,
            reportes=q._reportes,
        ),
    )


@equipe
def reportes(r):
    situacao = r.GET.get("situacao") or "pendente"
    qs = ReporteErro.objects.select_related("questao", "aluno", "revisado_por").prefetch_related(
        "questao__alternativa_set"
    )
    if situacao in SITUACOES:
        qs = qs.filter(situacao=situacao)
    elif situacao != "todos":
        return HttpResponseBadRequest()
    total = qs.count()
    itens = list(qs.order_by("-criado")[:POR_PAGINA])
    contagem = dict(
        ReporteErro.objects.filter(questao_id__in=[x.questao_id for x in itens])
        .values_list("questao_id")
        .annotate(n=Count("pk"))
    )
    for x in itens:
        x.questao._reportes = contagem.get(x.questao_id, 1)
    contas = dict(ReporteErro.objects.values_list("situacao").annotate(n=Count("pk")))
    return JsonResponse(
        dict(
            itens=[_reporte(x, ve_alunos(r.user)) for x in itens],
            total=total,
            contas={k: contas.get(k, 0) for k in SITUACOES},
            gasto=_gasto(),
        )
    )


@equipe
def reporte(r, pk):
    from .reportes import decidir

    if r.method != "POST":
        return HttpResponseBadRequest()
    if not r.user.has_perm("core.change_reporteerro"):
        return _negado()
    decisao = _corpo(r).get("decisao")
    if decisao not in ("descartado", "confirmado"):
        return HttpResponseBadRequest()
    x = get_object_or_404(ReporteErro, pk=pk)
    n = decidir(ReporteErro.objects.filter(pk=x.pk), decisao, r.user)
    return JsonResponse(dict(ok=True, fechados=n))


# Lotes ------------------------------------------------------------------------------


def _lote(l, completo=False, ver=True):
    m = l.material if isinstance(l.material, dict) else {}
    listas = m.get("listas") or []
    d = dict(
        id=l.pk,
        # O título do lote de um pedido leva o usuário (e-mail) e o concurso do aluno (Pedido.__str__): para quem não
        # vê alunos, só o modelo (achado V14 da quinta auditoria; resto do N15/M8).
        titulo=str(l) if ver or l.trilha or not l.pedido_id else f"Pedido do aluno · {l.modelo}",
        trilha=l.get_trilha_display() if l.trilha else "Pedido do aluno",
        etapa=l.etapa,
        modelo=l.modelo,
        # nome do aluno só para quem pode ver alunos (achado N15 da auditoria de 28/12, noite; resto do M8)
        aluno=_nome(l.pedido.aluno) if l.pedido_id and ver else "",
        aluno_id=l.pedido.aluno_id if l.pedido_id and ver else None,
        criado=_quando(l.criado),
        aprovado=l.aprovado,
        n_listas=len(listas),
        n_questoes=sum(len(x.get("questoes") or []) for x in listas if isinstance(x, dict)),
    )
    if completo:
        d["plano"] = m.get("plano", "")
        d["listas"] = [
            dict(
                titulo=x.get("titulo", ""),
                teoria=x.get("teoria", ""),
                questoes=[
                    dict(
                        conteudo=q.get("conteudo", ""),
                        enunciado=q.get("enunciado", ""),
                        figura=q.get("figura"),
                        opcoes=q.get("opcoes", []),
                        correta=q.get("correta"),
                        resolucao=q.get("resolucao", ""),
                    )
                    for q in x.get("questoes") or []
                    if isinstance(q, dict)
                ],
            )
            for x in listas
            if isinstance(x, dict)
        ]
    return d


@equipe
def lotes(r):
    from .aluno_teste import ids

    situacao = r.GET.get("situacao") or "rascunho"
    # Treinos do aluno de teste do admin ficam de fora.
    reais = Lote.objects.exclude(pedido__aluno_id__in=ids())
    qs = reais.select_related("pedido__aluno")
    if situacao == "rascunho":
        qs = qs.filter(aprovado=False)
    elif situacao == "publicado":
        qs = qs.filter(aprovado=True)
    elif situacao != "todos":
        return HttpResponseBadRequest()
    if r.GET.get("trilha") in ("plano", "diagnostico", "livre", "pedido", "metodo"):
        t = r.GET["trilha"]
        qs = qs.filter(trilha="") if t == "pedido" else qs.filter(trilha=t)
    total = qs.count()
    itens = qs.order_by("-criado")[:POR_PAGINA]
    return JsonResponse(
        dict(
            itens=[_lote(l, ver=ve_alunos(r.user)) for l in itens],
            total=total,
            contas=dict(
                rascunho=reais.filter(aprovado=False).count(),
                publicado=reais.filter(aprovado=True).count(),
            ),
        )
    )


@equipe
def lote(r, pk):
    l = get_object_or_404(Lote.objects.select_related("pedido__aluno"), pk=pk)
    if r.method == "GET":
        return JsonResponse(dict(lote=_lote(l, completo=True, ver=ve_alunos(r.user))))
    acao = _corpo(r).get("acao")
    if l.aprovado:
        return JsonResponse(dict(erro="Este lote já foi publicado e não muda mais."), status=400)
    if acao == "aprovar":
        if not r.user.has_perm("core.change_lote"):
            return _negado()
        from django.core.exceptions import ValidationError

        l.aprovado = True
        try:
            l.save()
        except ValidationError as exc:
            return JsonResponse(dict(erro=" ".join(exc.messages)), status=400)
        return JsonResponse(dict(lote=_lote(l, ver=ve_alunos(r.user))))
    if acao == "descartar":
        if not r.user.has_perm("core.delete_lote"):
            return _negado()
        with transaction.atomic():
            TreinoLivre.objects.filter(lote=l).update(lote=None)
            l.delete()
        return JsonResponse(dict(ok=True))
    return HttpResponseBadRequest()


# Mapa de nós ------------------------------------------------------------------------------


@equipe
def mapa_nos(r):
    """Mapa de nós do método Vortte (core/mapa.py), só para leitura."""
    from . import mapa

    if r.method != "GET":
        return HttpResponseBadRequest()
    return JsonResponse(mapa.mapa())


# Link de cadastro ------------------------------------------------------------------------


@equipe
def link_cadastro(r):
    """Liga, desliga ou troca o link de cadastro (core/cadastro.py)."""
    from . import cadastro

    if r.method == "POST":
        if not r.user.has_perm("auth.add_user"):
            return _negado()
        try:
            cadastro.acao(_corpo(r).get("acao"), r.user)
        except ValueError:
            return HttpResponseBadRequest()
    if not r.user.has_perm("auth.add_user"):
        return _negado()
    return JsonResponse(dict(cadastro=cadastro.situacao(r)))


# Alunos -----------------------------------------------------------------------------


def _usuario(u):
    return dict(
        id=u.pk,
        usuario=u.username,
        nome=u.get_full_name(),
        email=u.email,
        ativo=u.is_active,
        equipe=u.is_staff,
        senha=u.has_usable_password(),
        pelo_link=bool(getattr(getattr(u, "aluno", None), "convite_id", None)),
        entrou=_quando(u.date_joined),
        ultimo=_quando(u.last_login),
        pedidos=getattr(u, "_pedidos", None),
        treinos=getattr(u, "_treinos", None),
    )


# Opções do "Mostrar" na lista de pessoas do admin.
FILTROS_ALUNOS = {
    "alunos": Q(is_staff=False, is_active=True),
    "sem_senha": Q(password__startswith="!", is_active=True),
    "equipe": Q(is_staff=True),
    "inativos": Q(is_active=False),
    "todos": Q(),
}


@equipe
def alunos(r):
    if r.method == "POST":
        return _criar_aluno(r)
    if not ve_alunos(r.user):
        return _negado()
    from .aluno_teste import ids

    # O aluno de teste do admin não aparece na lista.
    qs = User.objects.exclude(pk__in=ids()).annotate(
        _pedidos=Count("pedido", distinct=True), _treinos=Count("treinolivre", distinct=True)
    )
    filtro = r.GET.get("filtro") or "alunos"
    if filtro not in FILTROS_ALUNOS:
        return HttpResponseBadRequest()
    texto = r.GET.get("q", "").strip()[:150]
    if texto:
        cond = Q(username__icontains=texto) | Q(email__icontains=texto) | Q(first_name__icontains=texto)
        cond |= Q(last_name__icontains=texto)
        qs = qs.filter(cond)
    # Quantas pessoas cada opção do "Mostrar" teria com a busca (filtros que dependem uns dos
    # outros, pedido do César em 30/12/2026); a tela esconde a opção sem ninguém.
    base = User.objects.exclude(pk__in=ids()).filter(cond) if texto else User.objects.exclude(pk__in=ids())
    contas = base.aggregate(**{k: Count("pk", filter=c or None) for k, c in FILTROS_ALUNOS.items()})
    qs = qs.filter(FILTROS_ALUNOS[filtro])
    from .entrada import inteiro

    pagina = inteiro(r.GET.get("pagina", 1), 1, 100000, padrao=1)  # 30 dígitos davam 500 (achado Q46)
    total = qs.count()
    itens = qs.select_related("aluno").order_by("-date_joined")[(pagina - 1) * POR_PAGINA : pagina * POR_PAGINA]
    return JsonResponse(
        dict(
            itens=[_usuario(u) for u in itens],
            total=total,
            pagina=pagina,
            paginas=max(1, -(-total // POR_PAGINA)),
            contas=contas,
        )
    )


def _criar_aluno(r):
    from django.core.validators import validate_email
    from django.core.exceptions import ValidationError

    if not r.user.has_perm("auth.add_user"):
        return _negado()
    d = _corpo(r)
    nome = str(d.get("nome") or "").strip()[:150]
    email = str(d.get("email") or "").strip().lower()[:254]
    try:
        if len(email) > 150:  # vira o usuário, que tem 150 (achado Q48)
            raise ValidationError("longo")
        validate_email(email)
    except ValidationError:
        return JsonResponse(dict(erro="Confira o e-mail."), status=400)
    if User.objects.filter(Q(email__iexact=email) | Q(username__iexact=email)).exists():
        return JsonResponse(dict(erro="Já existe uma conta com esse e-mail."), status=400)
    partes = nome.split(" ", 1)
    u = User.objects.create_user(
        email, email=email, first_name=partes[0][:150], last_name=(partes[1] if len(partes) > 1 else "")[:150]
    )
    aviso = ""
    if d.get("enviar"):
        aviso = _mandar_acesso(u)
    return JsonResponse(dict(usuario=_usuario(u), aviso=aviso))


def _mandar_acesso(u):
    from .mensagens import enviar_link_senha

    if not u.email:
        return "Esta conta não tem e-mail."
    try:
        enviar_link_senha(u, novo=not u.has_usable_password())
    except Exception as exc:  # SMTP fora do ar, por exemplo
        return f"O e-mail não saiu: {exc}"
    return ""


@equipe
def aluno(r, pk):
    if not ve_alunos(r.user):
        return _negado()
    u = get_object_or_404(User, pk=pk)
    if r.method == "POST":
        if not r.user.has_perm("auth.change_user"):
            return _negado()
        acao = _corpo(r).get("acao")
        # Conta da equipe (ou de superusuário): ativar, desativar e mandar acesso só o superusuário (achado V9 da
        # quinta auditoria; antes só o superusuário era protegido).
        if acao in ("acesso", "ativar", "desativar") and (u.is_staff or u.is_superuser) and not r.user.is_superuser \
                and u.pk != r.user.pk:
            return _negado()
        if acao == "acesso":
            erro = _mandar_acesso(u)
            if erro:
                return JsonResponse(dict(erro=erro), status=400)
        elif acao in ("ativar", "desativar"):
            if u.pk == r.user.pk:
                return JsonResponse(dict(erro="Você não pode desativar a própria conta."), status=400)
            if u.is_superuser and not r.user.is_superuser:
                return _negado()
            u.is_active = acao == "ativar"
            u.save(update_fields=["is_active"])
        else:
            return HttpResponseBadRequest()
    pedidos = Pedido.objects.filter(aluno=u).order_by("-criado")[:10]
    treinos = TreinoLivre.objects.filter(aluno=u).order_by("-criado")[:15]
    a = getattr(u, "aluno", None)
    return JsonResponse(
        dict(
            usuario=_usuario(u),
            whatsapp=a.whatsapp if a else "",
            cidade=a.cidade if a else "",
            termos=a.termos_versao if a else "",
            pedidos=[
                dict(
                    id=p.pk,
                    criado=_quando(p.criado),
                    perfil=p.perfil,
                    lotes=[
                        dict(id=l.pk, modelo=l.modelo, aprovado=l.aprovado, criado=_quando(l.criado))
                        for l in p.lote_set.exclude(trilha="livre").order_by("-criado")[:5]
                    ],
                )
                for p in pedidos
            ],
            treinos=[
                dict(
                    id=t.pk, titulo=t.titulo, status=t.status, erro=t.erro[:300],
                    excluido=t.excluido, criado=_quando(t.criado),
                )
                for t in treinos
            ],
            metodo=_metodo_do_aluno(u),
        )
    )


def _metodo_do_aluno(u):
    """Resumo do Método na ficha do aluno (V34): alvo, nós dominados, ciclos e o que está travado ou em andamento."""
    from . import fila
    from .models import NoAluno

    r = fila.resumo_aluno(u)
    if not r:
        return None
    por_id = fila._por_id()
    contas = {s: 0 for s in ("andamento", "travado")}
    ajuda = 0
    for sit, aj in NoAluno.objects.filter(aluno=u, situacao__in=list(contas)).values_list("situacao", "ajuda"):
        contas[sit] += 1
        ajuda += bool(aj)
    travados = [dict(no=n, nome=por_id.get(n, {}).get("nome", n)) for n in
                NoAluno.objects.filter(aluno=u, situacao="travado").values_list("no", flat=True)[:10]]
    return dict(alvo=r["alvo_nome"], tipo=r["alvo_tipo"], dominados=r["dominados"], total=r["total"], ciclos=r["sessoes"],
                ciclos_7dias=r["ciclos_7dias"], andamento=contas["andamento"], travados=travados, ajuda=ajuda)


# Editais pedidos -----------------------------------------------------------------------
# Concurso que o aluno escreveu no cadastro e não está na base (core/editais_pedidos.py).


@equipe
def editais(r):
    from .editais_pedidos import para_admin
    from .models import PedidoEdital

    situacao = r.GET.get("situacao") or "abertos"
    qs = PedidoEdital.objects.all()
    if situacao == "abertos":
        qs = qs.exclude(situacao__in=["aprovado", "descartado"])
    elif situacao in dict(PedidoEdital.SITUACOES):
        qs = qs.filter(situacao=situacao)
    elif situacao != "todos":
        return HttpResponseBadRequest()
    contas = dict(PedidoEdital.objects.values_list("situacao").annotate(n=Count("pk")))
    return JsonResponse(dict(itens=[para_admin(p) for p in qs.order_by("-criado")[:POR_PAGINA]], contas=contas,
                             pode=r.user.has_perm("core.change_pedidoedital")))


@equipe
def edital(r, pk):
    """POST {acao: "aprovar", nos?} | {acao: "descartar"} | {acao: "de_novo"} (a IA pesquisa de novo)."""
    from . import editais_pedidos as ep
    from .models import PedidoEdital

    if r.method != "POST":
        return HttpResponseBadRequest()
    if not r.user.has_perm("core.change_pedidoedital"):
        return _negado()
    p = get_object_or_404(PedidoEdital, pk=pk)
    corpo = _corpo(r)
    try:
        acao = corpo.get("acao")
        if acao == "aprovar":
            nos = corpo.get("nos")
            ep.aprovar(p, r.user, nos if isinstance(nos, list) else None)
        elif acao == "descartar":
            ep.descartar(p, r.user)
        elif acao == "de_novo":
            ep.de_novo(p)
        else:
            return HttpResponseBadRequest()
    except ValueError as e:
        return JsonResponse(dict(erro=str(e)), status=400)
    return JsonResponse(dict(item=ep.para_admin(p)))


# Teste de custo da IA (core/teste_custo.py) ------------------------------------------


def _pode_testar(u):
    """Rodar ou parar o teste gasta dinheiro de verdade: precisa da permissão do modelo."""
    return u.has_perm("core.add_testecustoia")


@equipe
def custo_ia(r):
    """GET: o último teste, os anteriores e o padrão do próximo.
    POST {acao: "rodar", limite, nos?, diagnostica, folhas} | {acao: "parar", id}."""
    from . import teste_custo as tc
    from .models import TesteCustoIA

    if r.method == "GET":
        return JsonResponse(dict(tc.resumo(), pode=_pode_testar(r.user)))
    if not _pode_testar(r.user):
        return _negado()
    corpo = _corpo(r)
    acao = corpo.get("acao")
    try:
        if acao == "rodar":
            tc.criar(r.user, limite=corpo.get("limite", tc.LIMITE_PADRAO), nos=corpo.get("nos"),
                     diagnostica=bool(corpo.get("diagnostica", True)), folhas=bool(corpo.get("folhas", True)))
        elif acao == "parar":
            t = get_object_or_404(TesteCustoIA, pk=corpo.get("id"))
            if t.situacao != "rodando":
                raise ValueError("este teste já terminou")
            tc.parar(t, "parado pela equipe")
        else:
            return HttpResponseBadRequest()
    except ValueError as e:
        return JsonResponse(dict(erro=str(e)[:1].upper() + str(e)[1:] + "."), status=400)
    return JsonResponse(dict(tc.resumo(), pode=True))


@equipe
def custo_ia_teste(r, pk):
    """GET: o teste com todos os itens; ?item=<id> traz as questões daquele item."""
    from . import teste_custo as tc
    from .models import ItemTesteCusto, TesteCustoIA

    if r.method != "GET":
        return HttpResponseBadRequest()
    t = get_object_or_404(TesteCustoIA, pk=pk)
    item = r.GET.get("item")
    if item:
        if not str(item).isdigit():
            return HttpResponseBadRequest()
        return JsonResponse(tc.material_do_item(get_object_or_404(ItemTesteCusto, pk=item, teste=t)))
    return JsonResponse(dict(teste=tc.para_admin(t, com_itens=True)))


# Teoria sob demanda (core/teoria.py, César, 29/12) -------------------------------------


@equipe
def teorias(r):
    """GET: os nós da camada 1 e os que já têm teoria, com a situação de cada um.
    POST {acao: "proximos", n} pede à IA os rascunhos dos próximos n nós da camada 1 sem teoria (gasta IA)."""
    from django.db.models import Sum

    from . import fila, teoria
    from .models import TeoriaNo

    if r.method == "POST":
        if not r.user.has_perm("core.add_teoriano"):
            return _negado()
        corpo = _corpo(r)
        if corpo.get("acao") != "proximos":
            return HttpResponseBadRequest()
        try:
            n = max(1, min(int(corpo.get("n") or 5), 43))
        except (TypeError, ValueError):
            return HttpResponseBadRequest()
        pedidas = teoria.pedir_proximos(n, por=r.user)
        return JsonResponse(dict(pedidas=[t.no for t in pedidas]))
    por_id = fila._por_id()
    feitas = {t.no: t for t in TeoriaNo.objects.all()}
    nos = teoria.nos_da_camada_1() + sorted(i for i in feitas if i in por_id and por_id[i]["camada"] != 1)
    itens = []
    for i in nos:
        t = feitas.get(i)
        x = por_id[i]
        itens.append(dict(no=i, nome=x["nome"], nivel=x["nivel"], camada=x["camada"],
                          situacao=t.situacao if t else "", situacao_nome=t.get_situacao_display() if t else "Sem teoria",
                          publicado=bool(t and t.publicado), conferido=bool(t and t.conferido), versao=t.versao if t else 0))
    contas = {}
    for it in itens:
        contas[it["situacao"] or "sem"] = contas.get(it["situacao"] or "sem", 0) + 1
    custo = TeoriaNo.objects.aggregate(c=Sum("custo"))["c"] or 0
    return JsonResponse(dict(itens=itens, contas=contas, custo=round(custo, 4),
                             pode_gerar=r.user.has_perm("core.add_teoriano"), pode=r.user.has_perm("core.change_teoriano")))


@equipe
def teoria_no(r, no):
    """GET: a teoria do nó para conferir. POST {acao: "salvar", texto} | {acao: "publicar", texto} |
    {acao: "gerar", comentario} (nova versão pela IA, gasta IA) | {acao: "despublicar"}."""
    from . import fila, teoria
    from .models import TeoriaNo

    if no not in fila._por_id():
        return JsonResponse(dict(erro="nó desconhecido"), status=404)
    x = fila._por_id()[no]
    info = dict(no=no, nome=x["nome"], erro_tipico=x["erro"], nivel=x["nivel"], camada=x["camada"], tempo=x["tempo"],
                pre=[dict(no=p, nome=fila._por_id()[p]["nome"]) for p in x["pre"]], etiquetas=teoria._etiquetas(no))
    t = TeoriaNo.objects.filter(no=no).first()
    if r.method == "POST":
        corpo = _corpo(r)
        acao = corpo.get("acao")
        try:
            if acao == "gerar":
                if not r.user.has_perm("core.add_teoriano"):
                    return _negado()
                t = teoria.pedir(no, str(corpo.get("comentario") or ""), por=r.user)
            elif acao in ("salvar", "publicar"):
                if not r.user.has_perm("core.change_teoriano"):
                    return _negado()
                if not t or t.situacao == "gerando":
                    raise ValueError("espere a IA terminar o rascunho")
                t = teoria.salvar(t, str(corpo.get("texto") or ""), publicar=acao == "publicar", por=r.user)
            elif acao == "despublicar":
                if not r.user.has_perm("core.change_teoriano"):
                    return _negado()
                if t:
                    t.publicado, t.situacao = "", "conferir" if t.situacao == "publicada" else t.situacao
                    t.save()
            else:
                return HttpResponseBadRequest()
        except ValueError as e:
            return JsonResponse(dict(erro=str(e)), status=400)
    return JsonResponse(dict(no=info, teoria=teoria.para_admin(t) if t else None, publicado=(t.publicado if t else ""),
                             pode_gerar=r.user.has_perm("core.add_teoriano"), pode=r.user.has_perm("core.change_teoriano")))

