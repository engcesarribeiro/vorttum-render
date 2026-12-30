"""Aluno de teste do admin (/#admin, cartão "Aluno de teste" no Início).

Serve para a equipe conferir o app do aluno sem esperar o Banco de Dúvidas encher.
É uma conta só (usuário "aluno-teste"), sem senha: só se entra nela pelo botão do
admin, e o "Voltar para minha conta" devolve o admin que entrou (fica na sessão).
Ela não entra nos números do admin (Início, Alunos, Lotes) nem na dificuldade
empírica das questões (acervo). O gasto com a IA que ela fizer conta normalmente.

Os dados de teste são montados com questões reais das listas da trilha fixa antiga
(aposentada em 26/12; os lotes continuam no banco, core/listas_antigas.py), sem
chamar a IA: entregas de lista com erros, acertos e "Não sei" nos últimos dias,
refações no banco e o histórico de entradas e saídas. A explicação guiada não é
gerada aqui: ela sai da IA quando o aluno teste abre a 3ª tentativa, como para qualquer aluno.
"""

import json
from datetime import timedelta

from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db import transaction
from django.http import HttpResponseBadRequest, JsonResponse
from django.utils import timezone
from django.views.decorators.cache import never_cache

from . import duvidas
from .gestao import equipe
from .entrada import ler_json

USUARIO = "aluno-teste"
SESSAO = "voltar_para"
# Achado V8 da quinta auditoria (30/12): junto do id do admin, a sessão do aluno de teste guarda o hash de sessão
# dele (muda quando a senha muda) e a hora da entrada. O "Voltar para minha conta" só devolve a conta do admin com o
# hash igual e menos de VOLTAR_HORAS desde a entrada.
SESSAO_HASH = "voltar_hash"
SESSAO_DESDE = "voltar_desde"
VOLTAR_HORAS = 12
BACKEND = "django.contrib.auth.backends.ModelBackend"
PERFIL = dict(prova="Banco do Brasil", cargo="Agente Comercial", entrada="Do zero",
              tema="Porcentagem", horas_semana="5")
MAX_LISTAS = 4
MIN_QUESTOES = 10

# Papel de cada questão, na ordem de prioridade (com poucas questões, ficam os primeiros).
PAPEIS = [
    "degrau2",            # errou na lista: próxima é a 2ª tentativa, sozinho
    "degrau3",            # errou também a 2ª: próxima com a explicação guiada
    "degrau4",            # errou com a explicação: próxima lendo a resolução
    "recuperada",         # acertou sozinho na 2ª tentativa
    "reincidente",        # recuperou e recaiu duas vezes: pede a teoria antes
    "degrau2_nao_sei",    # marcou "Não sei resolver" na lista
    "recuperada_guiada",  # acertou com a explicação guiada
    "degrau3_b",
    "concluida",          # acertou de primeira: não vai para o banco
    "degrau4_b",
]


class SemQuestoes(Exception):
    pass


def ids():
    """Usuários de teste, para tirar dos números do admin."""
    from .models import Aluno

    return Aluno.objects.filter(teste=True).values("usuario_id")


def eh_teste(u):
    from .models import Aluno

    return bool(u and u.is_authenticated and Aluno.objects.filter(usuario=u, teste=True).exists())


def atual():
    from .models import Aluno

    a = Aluno.objects.filter(teste=True).select_related("usuario").first()
    return a.usuario if a else None


def situacao():
    """O que o cartão do Início mostra."""
    from .models import Duvida

    u = atual()
    if not u:
        return dict(existe=False)
    contas = dict(abertas=0, recuperadas=0)
    for sit in Duvida.objects.filter(aluno=u).values_list("situacao", flat=True):
        contas["abertas" if sit == "aberta" else "recuperadas"] += 1
    return dict(existe=True, criado=timezone.localtime(u.date_joined).isoformat(), **contas)


# Montagem dos dados -------------------------------------------------------------------


def apagar():
    u = atual()
    if not u:
        return
    from .models import Lote

    # Como em "Excluir minha conta": o material gerado fica, sem vínculo com a conta.
    Lote.objects.filter(pedido__aluno=u).update(pedido=None)
    u.delete()


def _questoes(pedido):
    """Questões das primeiras listas do plano da trilha antiga, por lista."""
    from .reportes import posicoes_visiveis
    from .listas_antigas import publicadas

    out, total = [], 0
    for lista in publicadas("plano"):
        ps = list(posicoes_visiveis(lista).select_related("questao").prefetch_related("questao__alternativa_set").order_by("ordem"))
        if not ps:
            continue
        out.append((lista, ps))
        total += len(ps)
        if total >= MIN_QUESTOES or len(out) >= MAX_LISTAS:
            break
    return out


def _papeis(grupos):
    """Distribui os papéis entre as questões. Devolve {questao_id: papel}."""
    todas = [(lista, p) for lista, ps in grupos for p in ps]
    livres = list(todas)
    papel = {}

    def tirar(cond):
        for i, x in enumerate(livres):
            if cond(x):
                return livres.pop(i)
        return livres.pop(0)

    for nome in PAPEIS:
        if not livres:
            break
        if nome == "reincidente":
            x = tirar(lambda x: bool(x[0].teoria.strip()))
        else:
            x = livres.pop(0)
        papel[x[1].questao_id] = nome
    # Sobrou questão: metade acertada de primeira, metade ainda inédita.
    for i, (_, p) in enumerate(livres):
        papel[p.questao_id] = "concluida" if i % 2 == 0 else "inedita"
    return papel


def _alts(p):
    alts = sorted(p.questao.alternativa_set.all(), key=lambda a: a.ordem)
    certa = next(a for a in alts if a.correta)
    errada = next(a for a in alts if not a.correta)
    return certa, errada


def _entregar(aluno, lista, ps, quando, resposta_de):
    """Uma entrega da lista inteira. resposta_de(posicao) devolve "certa", "errada", "nao_sei" ou "branco"."""
    from .models import Resposta, Tentativa

    t = Tentativa.objects.create(aluno=aluno, lista=lista)
    Tentativa.objects.filter(pk=t.pk).update(criada=quando)
    for n, p in enumerate(ps):
        tipo = resposta_de(p)
        certa, errada = _alts(p)
        alt = {"certa": certa, "errada": errada}.get(tipo)
        estado = {"nao_sei": "Não sei", "branco": "Pulada"}.get(tipo, "Respondida")
        r = Resposta.objects.create(tentativa=t, posicao=p, alternativa=alt, estado=estado,
                                    segundos=70 + 23 * n, observacao="")
        if duvidas.tentou(alt, estado):
            duvidas.registrar(aluno, p.questao_id, tipo == "certa", quando=quando, origem=r)


def _refazer(aluno, p, certo, visto, quando, segundos=95):
    """Uma refação no banco, como em duvidas.refazer, sem chamar a IA."""
    from .models import Duvida, RefacaoDuvida

    d = Duvida.objects.get(aluno=aluno, questao_id=p.questao_id)
    certa, errada = _alts(p)
    x = RefacaoDuvida.objects.create(duvida=d, alternativa=certa if certo else errada, acertou=certo,
                                     segundos=segundos, auxilio=visto, viu_resolucao=visto == duvidas.RESOLUCAO)
    RefacaoDuvida.objects.filter(pk=x.pk).update(criada=quando)
    d.tentativas += 1
    if not certo:
        d.auxilio = duvidas.proximo_auxilio(d.auxilio, visto)
    d.save(update_fields=["tentativas", "auxilio", "atualizada"])
    duvidas.registrar(aluno, p.questao_id, certo, quando=quando, origem=d.origem)


def _no_banco(aluno, qid):
    from .models import Duvida

    return Duvida.objects.filter(aluno=aluno, questao_id=qid).values_list("situacao", flat=True).first()


def montar(aluno, pedido):
    """Entregas, refações e histórico dos últimos 12 dias para o aluno teste."""
    grupos = _questoes(pedido)
    if not grupos:
        raise SemQuestoes("Não há listas publicadas da trilha antiga para montar o aluno teste.")
    papel = _papeis(grupos)
    agora = timezone.now()
    dia = lambda n, h=0: agora - timedelta(days=n, hours=h)  # noqa: E731
    primeira = {
        "concluida": "certa", "inedita": "branco", "degrau2_nao_sei": "nao_sei",
    }

    # 1) Primeira entrega de cada lista, um dia depois do outro.
    for i, (lista, ps) in enumerate(grupos):
        _entregar(aluno, lista, ps, dia(12 - i), lambda p: primeira.get(papel[p.questao_id], "errada"))

    # 2) Refações no banco.
    pos = {p.questao_id: p for _, ps in grupos for p in ps}
    roteiro = {
        "degrau3": [(False, 0)],
        "degrau3_b": [(False, 0)],
        "degrau4": [(False, 0), (False, 1)],
        "degrau4_b": [(False, 0), (False, 1)],
        "recuperada": [(True, 0)],
        "recuperada_guiada": [(False, 0), (True, 1)],
        "reincidente": [(True, 0)],
    }
    for qid, nome in papel.items():
        for k, (certo, visto) in enumerate(roteiro.get(nome, [])):
            _refazer(aluno, pos[qid], certo, visto, dia(8 - k, 3 - k))

    # 3) Reincidente: a lista dela é refeita, ela recai, recupera e recai de novo.
    qid = next((q for q, n in papel.items() if n == "reincidente"), None)
    if qid:
        lista, ps = next((l, ps) for l, ps in grupos if any(p.questao_id == qid for p in ps))

        def refeita(p):
            if p.questao_id == qid:
                return "errada"
            sit = _no_banco(aluno, p.questao_id)
            if sit == "aberta":
                return "errada"
            if sit == "resolvida" or papel[p.questao_id] == "concluida":
                return "certa"
            return "branco"

        _entregar(aluno, lista, ps, dia(5), refeita)
        _refazer(aluno, pos[qid], True, 0, dia(4))
        _entregar(aluno, lista, ps, dia(2), refeita)
    return papel


@transaction.atomic
def criar():
    """Apaga o aluno teste (se existir) e cria de novo, com os dados prontos."""
    from .legal import VERSAO
    from .models import Aluno, Pedido

    apagar()
    agora = timezone.now()
    u = User(username=USUARIO, first_name="Aluno", last_name="teste", date_joined=agora - timedelta(days=13))
    u.set_unusable_password()
    u.save()
    Aluno.objects.create(usuario=u, teste=True, termos_versao=VERSAO, termos_aceitos_em=agora - timedelta(days=13), idade="maior")
    p = Pedido.objects.create(aluno=u, perfil=dict(PERFIL))
    Pedido.objects.filter(pk=p.pk).update(criado=agora - timedelta(days=13))
    montar(u, p)
    return u


# Telas ------------------------------------------------------------------------------


@equipe
def admin(r):
    """GET: situação do aluno teste. POST {acao: "entrar"}: entra nele (cria se faltar).
    POST {acao: "zerar"}: apaga tudo que ele fez e monta os dados de novo."""
    if r.method == "GET":
        return JsonResponse(dict(teste=situacao()))
    try:
        acao = ler_json(r.body or b"{}").get("acao")
    except (ValueError, AttributeError):
        return HttpResponseBadRequest()
    if acao not in ("entrar", "zerar"):
        return HttpResponseBadRequest()
    if acao == "zerar" or not atual():
        try:
            criar()
        except SemQuestoes as exc:
            return JsonResponse(dict(erro=str(exc)), status=400)
    if acao == "zerar":
        return JsonResponse(dict(teste=situacao()))
    from .seguranca import marcar_equipe, prazo_da_equipe

    admin, agora = r.user, timezone.now()
    ate = min(prazo_da_equipe(r.session) or agora + timedelta(hours=VOLTAR_HORAS), agora + timedelta(hours=VOLTAR_HORAS))
    login(r, atual(), backend=BACKEND)
    # Só depois do login: entrar com outro usuário limpa a sessão.
    r.session[SESSAO] = admin.pk
    r.session[SESSAO_HASH] = admin.get_session_auth_hash()
    r.session[SESSAO_DESDE] = agora.isoformat()
    marcar_equipe(r.session, ate)  # a sessão do aluno de teste acaba junto com a do admin (achado V13)
    return JsonResponse(dict(url="/"))


@never_cache
@login_required
def voltar(r):
    """POST: sai do aluno teste e volta para a conta do admin que entrou nele."""
    from .catalogo import autorizado

    if r.method != "POST":
        return HttpResponseBadRequest()
    if not eh_teste(r.user):
        return JsonResponse(dict(url="/"))
    from datetime import datetime

    from django.utils.crypto import constant_time_compare

    from .seguranca import marcar_equipe, prazo_da_equipe

    admin = User.objects.filter(pk=r.session.get(SESSAO)).first()
    try:
        desde = datetime.fromisoformat(r.session.get(SESSAO_DESDE) or "")
        recente = timedelta(0) <= timezone.now() - desde < timedelta(hours=VOLTAR_HORAS)
    except (TypeError, ValueError):
        recente = False
    # Senha trocada (ou redefinida) depois da entrada muda o hash: quem ficou com esta aba aberta não volta mais.
    mesmo = admin is not None and constant_time_compare(str(r.session.get(SESSAO_HASH) or ""), admin.get_session_auth_hash())
    if not (admin and recente and mesmo and autorizado(admin)):
        logout(r)
        return JsonResponse(dict(url="/entrar/?next=/%23admin"))
    ate = prazo_da_equipe(r.session)
    login(r, admin, backend=BACKEND)
    if ate is not None:
        marcar_equipe(r.session, ate)  # volta com o prazo de quando entrou, sem ganhar mais 12 h
    return JsonResponse(dict(url="/#admin"))


def apagar_voltas(u, exceto=None):
    """Apaga as sessões do aluno de teste que voltariam para a conta u (achado V8): usado por "Sair dos outros
    aparelhos" e pela troca e redefinição da senha. Devolve quantas apagou."""
    from django.contrib.sessions.models import Session

    alvo, n = str(u.pk), 0
    for sess in Session.objects.exclude(session_key=exceto or "").iterator():
        try:
            if str(sess.get_decoded().get(SESSAO)) == alvo:
                sess.delete()
                n += 1
        except Exception:  # noqa: BLE001 — sessão estragada não impede as outras
            continue
    return n
