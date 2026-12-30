import json
import math
import re
from datetime import timedelta
from core.catalogo import catalogo, autorizado
from core.conta import perfil, foto, senha, dados_conta, confirmar_email, sair_dos_outros, RedefinirSenha
from core import aluno_teste, banco, cadastro, conversa, diagnostica, duvidas, fila, legal, gestao, previsao, raio_x, sessao, tema, teoria
from core.models import *
from django.conf import settings
from django.contrib import admin
from django.contrib.auth.decorators import login_required
from django.contrib.auth import views as auth_views
from django.contrib.auth.views import LoginView, LogoutView
from core.mensagens import FormNovaSenha
from core.reportes import reportar
from core.limites import FormEntrar, NovaSenhaComLimite
from django.http import Http404, HttpResponse, JsonResponse, HttpResponseBadRequest
from django.urls import path
from django.views.generic import RedirectView
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST
from django.views.decorators.cache import never_cache
from core.entrada import ler_json
from core.treino_livre import erro_para_o_aluno


def _versao_estaticos():
    """Hash do conteúdo de dist/: muda a cada deploy e força o navegador a baixar de novo."""
    import hashlib

    h = hashlib.sha1()
    for f in sorted((settings.BASE_DIR / "dist").glob("*.*")):
        h.update(f.read_bytes())
    return h.hexdigest()[:10]


VERSAO = _versao_estaticos()


@never_cache
def versao(r):
    """Versão dos arquivos no ar: a aba aberta desde antes do deploy compara e avisa que tem versão nova."""
    return JsonResponse({"versao": VERSAO})


# Código das telas da equipe (achado B13 da auditoria): fica em dist/ para a prévia, mas não vai
# para o /static/ (core/staticfiles.py). Na página do aluno as tags somem; para a equipe, vêm de
# /equipe/js/, que confere o login e a permissão do acervo.
EQUIPE_JS = ("edicoes.js", "gestao.js", "mapa.js", "admin.js")


@login_required
def equipe_js(r, nome):
    if nome not in EQUIPE_JS or not autorizado(r.user):
        raise Http404
    resp = HttpResponse(
        (settings.BASE_DIR / "dist" / nome).read_bytes(), content_type="text/javascript; charset=utf-8"
    )
    # O endereço leva ?v= da versão: pode guardar, mas só no navegador de quem entrou.
    resp["Cache-Control"] = "private, max-age=31536000, immutable"
    return resp


@never_cache
@login_required
@ensure_csrf_cookie
def home(r):
    html = (settings.BASE_DIR / "dist/index.html").read_text(encoding="utf-8")
    equipe = autorizado(r.user)
    for nome in EQUIPE_JS:
        tag = f'<script src="{nome}" defer></script>'
        html = html.replace(tag, f'<script src="/equipe/js/{nome}?v={VERSAO}" defer></script>' if equipe else "")
    html = re.sub(
        r'(href|src)="([\w.-]+\.(?:css|js))"',
        lambda m: f'{m.group(1)}="/static/{m.group(2)}?v={VERSAO}"',
        html,
    )
    html = html.replace("/tema/escuro.css\"", f'/tema/escuro.css?v={VERSAO}"')
    # Tema guardado na conta (core/tema.py): o tema.js lê antes de pintar a tela, sem piscar o claro.
    html = html.replace('<html lang="pt-BR">', f'<html lang="pt-BR" data-tema="{tema.tema_da_conta(r.user)}">')
    html = html.replace("<head>", '<head><meta name="versao" content="%s">' % VERSAO)
    if equipe:
        html = html.replace("<head>", '<head><meta name="catalogo" content="sim">')
    if aluno_teste.eh_teste(r.user):
        html = html.replace("<head>", '<head><meta name="teste" content="sim">')
    return HttpResponse(
        html.replace(
            "<head>",
            '<head><meta name="server" content="%s">' % r.user.pk,
        )
    )


@login_required
def data(r):
    if r.method == "POST":
        try:
            d = ler_json(r.body)
        except ValueError:
            return HttpResponseBadRequest()
        alvo_novo = d.get("alvo") if isinstance(d, dict) else None
        if isinstance(alvo_novo, str) and alvo_novo != getattr(fila.mapa_do_aluno(r.user), "alvo", None):
            # Achado Q30 da auditoria de 30/12: o cadastro trocava o alvo sem contar a troca, e o limite de
            # mudanças só era olhado depois de o alvo já ter mudado.
            from core.limites import contar, estourou

            if (estourou("troca-alvo", r.user.pk, fila.TROCAS_DE_ALVO_POR_DIA, timedelta(days=1))
                    or estourou("pedido-dia", r.user.pk, PEDIDOS_POR_DIA, timedelta(days=1))):
                return JsonResponse(dict(erro="Muitas mudanças no cadastro hoje. Tente de novo amanhã."), status=429)
            if fila.alvo(alvo_novo):
                contar("troca-alvo", r.user.pk, timedelta(days=1))
        perfil = _perfil_do_cadastro(r.user, d)
        if perfil is None:
            return HttpResponseBadRequest()
        # Achado N18 da auditoria de 28/12, noite: cada POST virava um Pedido novo, sem limite.
        ultimo = Pedido.objects.filter(aluno=r.user).last()
        if not ultimo or ultimo.perfil != perfil:
            from core.limites import contar, estourou

            if estourou("pedido-dia", r.user.pk, PEDIDOS_POR_DIA, timedelta(days=1)):
                return JsonResponse(dict(erro="Muitas mudanças no cadastro hoje. Tente de novo amanhã."), status=429)
            contar("pedido-dia", r.user.pk, timedelta(days=1))
            Pedido.objects.create(aluno=r.user, perfil=perfil)
    p = Pedido.objects.filter(aluno=r.user).last()
    from core.fila import resumo_aluno

    if not p:
        return JsonResponse(dict(conta=dados_conta(r.user), metodo=resumo_aluno(r.user)))
    from core.listas_antigas import feitas

    fixas = feitas(r.user)
    extras = (
        Lista.objects.filter(lote__pedido=p, lote__aprovado=True)
        .exclude(lote__trilha="livre")
        .order_by("lote_id", "ordem")
    )
    todas = fixas + [(l, "extra") for l in extras]
    dicts = _listas_dicts(todas, r.user)
    listas = [dicts[l.pk] for l, _ in todas]
    # Lista em que todas as questões foram reportadas some até a revisão.
    listas = [x for x in listas if x["questoes"]]
    treinos = _treinos(r.user)
    b = p.lote_set.filter(aprovado=True).exclude(trilha="livre").last()
    ids = [x["id"] for x in listas] + [t["lista"]["id"] for t in treinos if t["lista"]]
    history = []
    for t in Tentativa.objects.filter(aluno=r.user, lista_id__in=ids).select_related(
        "lista"
    ):
        a = list(t.resposta_set.select_related("alternativa"))
        history.append(
            dict(
                id=t.lista_id,
                title=t.lista.titulo,
                n=len(a),
                score=sum(bool(x.alternativa and x.alternativa.correta) for x in a),
                time=sum(x.segundos for x in a),
            )
        )
    return JsonResponse(
        dict(
            profile=p.perfil,
            lists=listas,
            plan=b.material["plano"] if b else "",
            history=history,
            assuntos_treino=_assuntos_treino(r.user),
            treinos=treinos,
            desempenho=_desempenho(r.user),
            banco=duvidas.resumo(r.user, {q["id"] for l in listas + [t["lista"] for t in treinos if t["lista"]] for q in l["questoes"]}),
            conta=dados_conta(r.user),
            metodo=resumo_aluno(r.user),
            previsao=previsao.calcular(r.user, p.perfil),
            pedido_em=p.criado.isoformat(),
        )
    )


def _ritmo_ok(d):
    return (all(isinstance(d.get(k), str) and d[k].isdigit() for k in ("dias", "minutos"))
            and 1 <= int(d["dias"]) <= 7 and 25 <= int(d["minutos"]) <= 1440)


def _ritmo(d):
    """Ritmo do cadastro (27/12, pedido do César): horas por semana, uma estimativa, porque o ciclo de
    estudo é semanal e 1 ciclo de pomodoros = 1 hora; e a data da prova, opcional, que vira o prazo das
    previsões (core/previsao.py). Os dois são opcionais (César, 27/12), mas sem as horas não há previsão.
    App antigo que manda dias e minutos por dia: vira horas por semana. Devolve None se algo veio errado."""
    from datetime import date

    from django.utils import timezone

    from core.previsao import MAX_HORAS

    h = d.get("horas_semana")
    if h is None and _ritmo_ok(d):
        h = str(max(1, round(int(d["dias"]) * int(d["minutos"]) / 60)))
    if isinstance(h, int) and not isinstance(h, bool):
        h = str(h)
    ritmo = {}
    if h not in (None, ""):
        if not isinstance(h, str) or not h.isdigit() or not 1 <= int(h) <= MAX_HORAS:
            return None
        ritmo["horas_semana"] = str(int(h))
    prova = d.get("prova_data") or ""
    if prova:
        try:
            dia = date.fromisoformat(prova) if isinstance(prova, str) else None
        except ValueError:
            dia = None
        if dia is None or dia < timezone.localdate():
            return None
        ritmo["prova_data"] = dia.isoformat()
    return ritmo


def _texto_ok(v, n=150):
    return isinstance(v, str) and v.strip() and len(v) <= n


def _perfil_do_cadastro(aluno, d):
    """Cadastro inicial (27/12, pedido do César: o plano sai do edital do concurso e do cargo).
    O aluno escolhe o concurso e o cargo na base de editais, e esse edital vira o alvo do método.
    Concurso fora da base: ele escreve o concurso e o cargo, e o alvo fica numa área (núcleo comum ou
    bancários) até o edital entrar na base. Quem já tem alvo só responde o ritmo (o alvo se troca na aba
    Método, sem perder o progresso). Ritmo em horas por semana e data da prova opcional (27/12, _ritmo).
    O formato antigo (com primeiro assunto e como começar) continua aceito."""
    from core import fila

    if not isinstance(d, dict):
        return None
    if "tema" in d:  # formato antigo
        if not _ritmo_ok(d) or any(not _texto_ok(d.get(k)) for k in ["prova", "cargo", "tema", "entrada"]) or d["entrada"] not in ["Do zero", "Já estudo"]:
            return None
        return {k: d[k] for k in ["prova", "cargo", "tema", "entrada", "dias", "minutos"]}
    ritmo = _ritmo(d)
    if ritmo is None:
        return None
    alvo = d.get("alvo")
    m = fila.mapa_do_aluno(aluno)
    if alvo is None:
        if not m:
            return None
        antes = Pedido.objects.filter(aluno=aluno).last()
        antes = antes.perfil if antes else {}
        a = fila.alvo(m.alvo) or {}
        prova, cargo = (a.get("orgao"), a.get("cargo")) if a.get("tipo") == "concurso" else (antes.get("prova") or m.alvo_nome, antes.get("cargo", ""))
        return dict(prova=prova, cargo=cargo, alvo=m.alvo, edital=a.get("tipo") == "concurso", **ritmo)
    a = fila.alvo(alvo) if isinstance(alvo, str) else None
    if not a:
        return None
    if a["tipo"] == "concurso":
        prova, cargo = a["orgao"], a["cargo"]
    else:  # concurso que ainda não está na base: ele escreve
        prova, cargo = d.get("concurso"), d.get("cargo")
        if not _texto_ok(prova) or not _texto_ok(cargo):
            return None
        prova, cargo = prova.strip(), cargo.strip()
    if not m or m.alvo != alvo:
        fila.escolher_alvo(aluno, alvo)
    if a["tipo"] != "concurso":
        # Aviso para a equipe: a IA busca o edital oficial e a equipe confere (core/editais_pedidos.py).
        # Se esse edital já foi aprovado, o aluno já passa para ele.
        from core.editais_pedidos import registrar

        registrar(aluno, prova, cargo)
        m = fila.mapa_do_aluno(aluno)
        if m.alvo != alvo:
            a = fila.alvo(m.alvo)
            return dict(prova=a["orgao"], cargo=a["cargo"], alvo=m.alvo, edital=True, **ritmo)
    return dict(prova=prova, cargo=cargo, alvo=alvo, edital=a["tipo"] == "concurso", **ritmo)


def _desempenho(aluno):
    """Tudo que o aluno já entregou, inclusive treinos que ele excluiu ou refez."""
    materia_de = {}
    for disciplina, nome in Assunto.objects.values_list("disciplina", "nome"):
        materia_de.setdefault(nome, disciplina)
    titulos = dict(
        TreinoLivre.objects.filter(aluno=aluno, lote__isnull=False).values_list("lote_id", "titulo")
    )
    from core.fila import _por_id

    ramos = _por_id()  # questão do método ou do treino por nó: a matéria é o assunto (ramo) do nó
    tentativas, assuntos, respondidas = [], {}, []
    respostas = (
        Resposta.objects.filter(tentativa__aluno=aluno)
        .select_related("tentativa__lista__lote", "posicao__questao", "alternativa")
        .order_by("tentativa__criada", "tentativa_id", "posicao__ordem")
    )
    atual = None
    for x in respostas:
        t = x.tentativa
        if atual is None or atual["id"] != t.pk:
            lote = t.lista.lote
            atual = dict(
                id=t.pk,
                data=t.criada.isoformat(),
                titulo=titulos.get(lote.pk) or t.lista.titulo,
                tipo={"livre": "Treino"}.get(lote.trilha, "Lista"),
                n=0, acertos=0, branco=0, nao_sei=0, segundos=0,
            )
            tentativas.append(atual)
        certo = bool(x.alternativa and x.alternativa.correta)
        atual["n"] += 1
        atual["acertos"] += certo
        atual["branco"] += x.alternativa is None
        atual["nao_sei"] += x.estado == "Não sei"
        atual["segundos"] += x.segundos
        respondidas.append((t.criada, x.posicao.questao, x.posicao.questao.no, certo, x.segundos))
    # Método: cada folha, revisão ou prova entregue é uma entrega; a matéria é o ramo do nó.
    from core.respostas_metodo import entregas

    do_metodo, respostas_metodo = entregas(aluno)
    tentativas = sorted(tentativas + do_metodo, key=lambda t: t["data"])
    respondidas += [(x.criada, x.questao, x.no, x.certo, x.segundos) for x in respostas_metodo]
    for _, questao, no_id, certo, segundos in sorted(respondidas, key=lambda r: r[0]):
        no = ramos.get(no_id) if no_id else None
        nome = questao.conteudo or (no["nome"] if no else "Outros")
        a = assuntos.setdefault(
            nome, dict(assunto=nome, materia=no["ramo"] if no else materia_de.get(nome, "Outros"),
                       no=no_id or "", n=0, acertos=0, segundos=0, recentes=[])
        )
        a["n"] += 1
        a["acertos"] += certo
        a["segundos"] += segundos
        a["recentes"] = (a["recentes"] + [int(certo)])[-10:]
    return dict(tentativas=tentativas, assuntos=list(assuntos.values()))


def _listas_dicts(listas, aluno=None):
    """{lista_id: dict} de várias listas com 3 consultas no total (achado N14 da auditoria de 28/12, noite:
    cada treino fazia 4 consultas, e o /dados/ de quem tinha 50 treinos passava de 230)."""
    from core.reportes import fora

    listas = list(listas)
    qs = {l.pk: [] for l, _ in listas}
    posicoes = (
        Posicao.objects.filter(lista_id__in=list(qs))
        .exclude(questao_id__in=fora(aluno))
        .select_related("questao")
        .prefetch_related("questao__imagens", "questao__alternativa_set")
        .order_by("lista_id", "ordem")
    )
    for p in posicoes:
        qs[p.lista_id].append(duvidas.questao_para_aluno(p.questao))
    return {l.pk: dict(id=l.pk, titulo=l.titulo, teoria=l.teoria, tipo=tipo, questoes=qs[l.pk]) for l, tipo in listas}


def _assuntos_treino(aluno):
    from core.treino_livre import ESCOPOS, MAX_NOS, MAX_QUESTOES, NOME_FOLHA, catalogo

    # assuntos = do alvo (padrão); assuntos_mapa = todo o mapa. O aluno escolhe antes de gerar (27/12).
    return dict(assuntos=catalogo(aluno), assuntos_mapa=catalogo(aluno, "mapa"), escopos=ESCOPOS,
                folhas=NOME_FOLHA, max_nos=MAX_NOS, max_questoes=MAX_QUESTOES)


def _treinos(aluno):
    from core.treino_livre import vencer_parados

    from core.fila import _por_id

    vencer_parados(aluno)
    por_id = _por_id()
    out = []
    ts = list(TreinoLivre.objects.filter(aluno=aluno, excluido=False)[:50])
    primeira = {}
    for l in Lista.objects.filter(lote_id__in=[t.lote_id for t in ts if t.status == "pronto" and t.lote_id]).order_by("lote_id", "ordem", "pk"):
        primeira.setdefault(l.lote_id, l)
    dicts = _listas_dicts([(l, "livre") for l in primeira.values()], aluno)
    for t in ts:
        lista = None
        if t.status == "pronto" and t.lote_id:
            l = primeira.get(t.lote_id)
            lista = dicts[l.pk] if l else None
            if lista and not lista["questoes"]:
                lista = None
            if lista:
                lista["titulo"] = t.titulo
        out.append(
            dict(
                id=t.pk,
                titulo=t.titulo,
                status=t.status,
                erro=erro_para_o_aluno(t.erro),
                criado=t.criado.isoformat(),
                **t.pedido,
                nos_nomes=[dict(id=i, nome=por_id[i]["nome"]) for i in t.pedido.get("nos") or [] if i in por_id],
                lista=lista,
            )
        )
    return out


@login_required
def treinos(r):
    if r.method == "GET":
        return JsonResponse(dict(treinos=_treinos(r.user)))
    if r.method != "POST":
        return HttpResponseBadRequest()
    from core.treino_livre import disparar, pode_pedir, validar_pedido

    if not Pedido.objects.filter(aluno=r.user).exists():
        return JsonResponse(dict(erro="Complete seu perfil antes."), status=400)
    try:
        dados = ler_json(r.body)
        if not isinstance(dados, dict):
            raise ValueError("Pedido inválido.")
        titulo, pedido = validar_pedido(dados, r.user)
    except (ValueError, TypeError, AttributeError) as exc:
        return JsonResponse(dict(erro=str(exc)), status=400)
    with transaction.atomic():
        aviso = pode_pedir(r.user)  # trava o aluno: conta e cria sem outro pedido no meio (achado B6)
        if aviso:
            return JsonResponse(dict(erro=aviso), status=429)
        t = TreinoLivre.objects.create(aluno=r.user, titulo=titulo, pedido=pedido)
    disparar(t.pk)
    return JsonResponse(dict(treinos=_treinos(r.user)))


@login_required
def treino(r, pk):
    """Renomear (POST com só o título), editar (POST com escolhas: gera de novo) ou excluir (DELETE)."""
    from core.treino_livre import disparar, pode_pedir, validar_pedido

    t = get_object_or_404(TreinoLivre, pk=pk, aluno=r.user, excluido=False)
    if r.method == "DELETE":
        # As tentativas ficam ligadas à lista do lote, então o desempenho continua contando. O que ainda estava
        # gerando é cancelado: o worker não gasta IA nele e ele não ocupa a vaga de 2 gerando (achado V19).
        from core.treino_livre import MSG_CANCELADO

        t.excluido = True
        if t.status == "gerando":
            t.status, t.erro = "erro", MSG_CANCELADO
        t.save(update_fields=["excluido", "status", "erro", "atualizado"])
        return JsonResponse(dict(treinos=_treinos(r.user)))
    if r.method != "POST":
        return HttpResponseBadRequest()
    try:
        dados = ler_json(r.body)
    except ValueError:
        return HttpResponseBadRequest()
    if not isinstance(dados, dict):
        return HttpResponseBadRequest()
    if set(dados) == {"titulo"}:
        titulo = str(dados["titulo"] or "").strip()[:120]
        if not titulo:
            return JsonResponse(dict(erro="Dê um nome ao treino."), status=400)
        t.titulo = titulo
        t.save(update_fields=["titulo", "atualizado"])
        return JsonResponse(dict(treinos=_treinos(r.user)))
    if t.status == "gerando":
        return JsonResponse(dict(erro="Espere este treino terminar de gerar."), status=400)
    try:
        titulo, pedido = validar_pedido(dados, r.user)
    except (ValueError, TypeError, AttributeError) as exc:
        return JsonResponse(dict(erro=str(exc)), status=400)
    # Gerar de novo conta como um pedido novo (entra no limite do dia).
    with transaction.atomic():
        aviso = pode_pedir(r.user)
        if aviso:
            return JsonResponse(dict(erro=aviso), status=429)
        novo = TreinoLivre.objects.create(aluno=r.user, titulo=titulo, pedido=pedido)
        t.excluido = True
        t.save(update_fields=["excluido", "atualizado"])
    disparar(novo.pk)
    return JsonResponse(dict(treinos=_treinos(r.user), id=novo.pk))


@login_required
@require_POST
def treino_tentar(r, pk):
    from django.utils import timezone

    from core.treino_livre import contar_tentativa, disparar, pode_pedir

    with transaction.atomic():
        aviso = pode_pedir(r.user)
        if aviso:
            return JsonResponse(dict(erro=aviso), status=429)
        # relido com a trava: dois toques em "Tentar de novo" não geram duas vezes
        t = get_object_or_404(TreinoLivre, pk=pk, aluno=r.user, status="erro", excluido=False)
        contar_tentativa(r.user)  # a nova geração conta no limite do dia (achado B19)
        # Volta para a fila agora: os prazos contam daqui, não da criação (achado V7 da quinta auditoria).
        t.status, t.erro, t.na_fila_em, t.pego_em = "gerando", "", timezone.now(), None
        t.save()
    disparar(t.pk)
    return JsonResponse(dict(treinos=_treinos(r.user)))


PEDIDOS_POR_DIA = 20  # mudanças no cadastro (ritmo, data da prova, concurso) por dia
ENTREGAS_POR_DIA = 100  # entregas de lista ou treino por dia (achado N18)
SEGUNDOS_MAX = 24 * 3600  # uma questão não leva mais de um dia; acima disso é pedido estragado


def _respostas_da_entrega(corpo):
    """Lê e confere o corpo do POST /entregar/<id>/ (achado M11 da auditoria de 28/12/2026).

    Devolve a lista de respostas já conferida ou None se o corpo não serve (a rota responde 400).
    Antes, um corpo que não era JSON, um `pick` em texto ou um campo faltando davam erro 500, e o
    erro levava o valor mandado para o alerta por e-mail.
    """
    try:
        rows = json.loads(corpo)
    except ValueError:  # JSON inválido ou bytes que não são UTF-8
        return None
    if not isinstance(rows, list):
        return None
    limpas = []
    for a in rows:
        if not isinstance(a, dict):
            return None
        pick, estado, seg, nota = a.get("pick"), a.get("status"), a.get("seconds", 0), a.get("note") or ""
        if pick is not None and (isinstance(pick, bool) or not isinstance(pick, int) or not 0 <= pick <= 50):
            return None
        if not isinstance(estado, str) or not isinstance(nota, str):
            return None
        if isinstance(seg, bool) or not isinstance(seg, (int, float)) or not math.isfinite(seg):
            return None
        limpas.append(dict(pick=pick, status=estado, seconds=min(SEGUNDOS_MAX, max(0, int(seg))), note=nota))
    return limpas


@login_required
@require_POST
@transaction.atomic
def submit(r, pk):
    l = get_object_or_404(
        Lista.objects.filter(
            Q(lote__pedido__aluno=r.user) | Q(lote__pedido__isnull=True, lote__trilha__in=["plano", "diagnostico"])
        ),
        pk=pk,
        lote__aprovado=True,
    )
    from core.reportes import posicoes_visiveis

    rows = _respostas_da_entrega(r.body)
    if rows is None:
        return HttpResponseBadRequest()
    from core.limites import contar, estourou

    if estourou("entregas-dia", r.user.pk, ENTREGAS_POR_DIA, timedelta(days=1)):
        return JsonResponse(dict(erro="Muitas entregas hoje. Tente de novo amanhã."), status=429)
    contar("entregas-dia", r.user.pk, timedelta(days=1))
    ps = list(posicoes_visiveis(l, r.user).order_by("ordem"))
    if isinstance(rows, list) and len(rows) != len(ps):
        # Página aberta antes de alguma questão ser reportada: ainda manda todas.
        todas = list(l.posicao_set.order_by("ordem"))
        if len(rows) == len(todas):
            ps = todas
    if not isinstance(rows, list) or not ps or len(rows) != len(ps):
        return HttpResponseBadRequest()
    t = Tentativa.objects.create(aluno=r.user, lista=l)
    out = []
    for p, a in zip(ps, rows):
        choices = p.questao.alternativa_set
        alt = None if a["pick"] is None else get_object_or_404(choices, ordem=a["pick"])
        resposta = Resposta.objects.create(
            tentativa=t,
            posicao=p,
            alternativa=alt,
            estado=a["status"][:30],
            segundos=a["seconds"],
            observacao=a["note"][:4000],
        )
        # Errou ou "Não sei": a questão vai para o Banco de Dúvidas. Acertou: sai dele.
        duvidas.registrar_resposta(resposta)
        out.append(
            dict(correta=choices.get(correta=True).ordem, resolucao=p.questao.resolucao)
        )
    return JsonResponse(out, safe=False)


@login_required
@require_GET
def entregas_da_lista(r, pk):
    """Entregas do aluno numa lista ou treino, com gabarito e resolução da escolhida (pedido do César, 28/12).

    Serve ao botão "Ver resoluções" do treino livre já feito: `entregas` traz todas, da mais
    nova para a mais antiga (data e acertos, para o menu da tela), e `respostas` traz a
    escolhida em `?entrega=<id>` ou, sem ela, a última. Só lê o que foi guardado na entrega:
    não chama a IA. Vai por questão (id), porque uma questão reportada depois some da lista.
    """
    ts = list(Tentativa.objects.filter(aluno=r.user, lista_id=pk).order_by("-criada", "-pk"))
    if not ts:
        return JsonResponse(dict(erro="Você ainda não entregou este treino."), status=404)
    pedida = r.GET.get("entrega")
    t = next((x for x in ts if str(x.pk) == pedida), None) if pedida else ts[0]
    if not t:
        return JsonResponse(dict(erro="Não achei essa entrega."), status=404)
    resumo, respostas = {}, []
    todas = (
        Resposta.objects.filter(tentativa__in=ts)
        .select_related("alternativa", "posicao__questao")
        .order_by("posicao__ordem")
    )
    for x in todas:
        n, acertos = resumo.get(x.tentativa_id, (0, 0))
        resumo[x.tentativa_id] = (n + 1, acertos + bool(x.alternativa and x.alternativa.correta))
        if x.tentativa_id != t.pk:
            continue
        q = x.posicao.questao
        certa = q.alternativa_set.filter(correta=True).values_list("ordem", flat=True).first()
        respostas.append(dict(
            questao=q.pk,
            pick=x.alternativa.ordem if x.alternativa else None,
            segundos=x.segundos,
            estado=x.estado,
            correta=certa,
            resolucao=q.resolucao,
        ))
    entregas = [
        dict(id=x.pk, data=x.criada.isoformat(), n=resumo.get(x.pk, (0, 0))[0], acertos=resumo.get(x.pk, (0, 0))[1])
        for x in ts
    ]
    return JsonResponse(dict(entrega=t.pk, data=t.criada.isoformat(), entregas=entregas, respostas=respostas))

urlpatterns = [
    path("", home),
    path("versao/", versao),
    path("equipe/js/<str:nome>", equipe_js),
    path("acervo/", catalogo),
    path("gestao/resumo/", gestao.resumo),
    path("banco/resumo/", banco.resumo),
    path("banco/questoes/", banco.questoes),
    path("gestao/reportes/", gestao.reportes),
    path("gestao/reportes/<int:pk>/", gestao.reporte),
    path("gestao/lotes/", gestao.lotes),
    path("gestao/lotes/<int:pk>/", gestao.lote),
    path("gestao/alunos/", gestao.alunos),
    path("gestao/alunos/<int:pk>/", gestao.aluno),
    path("gestao/aluno-teste/", aluno_teste.admin),
    path("gestao/cadastro/", gestao.link_cadastro),
    path("gestao/mapa/", gestao.mapa_nos),
    path("gestao/editais/", gestao.editais),
    path("gestao/editais/<int:pk>/", gestao.edital),
    path("gestao/teoria/", gestao.teorias),
    path("gestao/teoria/<str:no>/", gestao.teoria_no),
    path("gestao/custo-ia/", gestao.custo_ia),
    path("gestao/custo-ia/<int:pk>/", gestao.custo_ia_teste),
    path("cadastro/confirmar/<str:assinado>/", cadastro.confirmar),
    path("cadastro/<str:token>/", cadastro.cadastro),
    path("aluno-teste/voltar/", aluno_teste.voltar),
    # A troca de senha do painel testava a senha atual sem limite (achado Q52 da auditoria de 30/12): a senha se
    # troca só pelo Perfil, com os contadores do login.
    path("painel/password_change/", RedirectView.as_view(url="/#perfil", permanent=False)),
    path("painel/password_change/done/", RedirectView.as_view(url="/#perfil", permanent=False)),
    path("painel/", admin.site.urls),
    path("dados/", data),
    path("entregar/<int:pk>/", submit),
    path("entregas/<int:pk>/", entregas_da_lista),
    path("treinos/", treinos),
    path("treinos/<int:pk>/", treino),
    path("treinos/<int:pk>/tentar/", treino_tentar),
    path("questoes/<int:pk>/reportar/", reportar),
    path("questoes/<int:pk>/conversa/", conversa.conversa),
    path("fila/alvos/", fila.rota_alvos),
    path("fila/mapa/", fila.rota_mapa),
    path("fila/diagnostica/", diagnostica.rota),
    path("fila/sessao/", sessao.rota),
    path("fila/questoes/", sessao.rota_questoes),
    path("fila/raio-x/", raio_x.rota),
    path("fila/teoria/<str:no>/", teoria.rota),
    path("duvidas/", duvidas.banco),
    path("duvidas/<int:pk>/", duvidas.refazer),
    path("duvidas/<int:pk>/explicacao/", duvidas.explicacao),
    path("termos/", legal.termos),
    path("privacidade/", legal.privacidade),
    path("perfil/aceite/", legal.aceite),
    path("perfil/exportar/", legal.exportar),
    path("perfil/excluir/", legal.excluir_conta),
    path("perfil/", perfil),
    path("perfil/foto/", foto),
    path("perfil/email/<str:assinado>/", confirmar_email),
    path("perfil/senha/", senha),
    path("perfil/sair-dos-outros/", sair_dos_outros),
    path("tema/escuro.css", tema.escuro_css),
    path("tema/escolha/", tema.salvar_tema),
    path("entrar/", LoginView.as_view(authentication_form=FormEntrar)),
    path(
        "esqueci-senha/",
        NovaSenhaComLimite.as_view(
            form_class=FormNovaSenha,
            template_name="conta/password_reset_form.html",
            subject_template_name="conta/password_reset_subject.txt",
            success_url="/esqueci-senha/enviado/",
            html_email_template_name="conta/password_reset_email.html",
            email_template_name="conta/password_reset_email.txt",
            extra_email_context={"novo": False},
        ),
    ),
    path("esqueci-senha/enviado/", auth_views.PasswordResetDoneView.as_view(template_name="conta/password_reset_done.html")),
    path(
        "redefinir/<uidb64>/<token>/",
        RedefinirSenha.as_view(
            success_url="/redefinir/pronto/", template_name="conta/password_reset_confirm.html"
        ),
    ),
    path("redefinir/pronto/", auth_views.PasswordResetCompleteView.as_view(
            template_name="conta/password_reset_complete.html"
        )),
    path("sair/", LogoutView.as_view(next_page="/entrar/")),
]
