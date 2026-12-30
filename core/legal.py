"""Termos de uso, política de privacidade e direitos do titular (LGPD).

Os dados de quem responde pela plataforma têm valor padrão aqui (dados públicos do CNPJ)
e podem ser trocados pelo ambiente do servidor (LEGAL_*), sem mexer no código.
Mudou o texto de forma relevante? Suba a VERSAO: todo aluno precisa aceitar de novo.
"""

import base64
import datetime
import hashlib
import hmac
import json
import os

from django.conf import settings
from django.contrib.auth import authenticate, logout
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.cache import never_cache

from . import conversa, duvidas, fila
from .models import Aluno, ExplicacaoGuiada, Lote, Pedido, ReporteErro, Resposta, Tentativa, TreinoLivre
from .entrada import ler_json

VERSAO = "2026-12-30.2"  # menor de 12 não usa (Q60) e rascunhos no aparelho (Q55); antes 2026-12-30.1 (Q25), 2026-12-28.1 (B5)
FALTA = "[PREENCHER]"


def controlador():
    return dict(
        nome=os.getenv("LEGAL_NOME") or "RAIMUNDO C. R. L. FILHO LTDA",
        documento=os.getenv("LEGAL_DOCUMENTO") or "CNPJ 54.371.907/0001-96",
        endereco=os.getenv("LEGAL_ENDERECO")
        or "Av. Desembargador Moreira, 1300, Sala 1604, Torre Norte, Aldeota, Fortaleza/CE, CEP 60170-002",
        email=os.getenv("LEGAL_EMAIL") or "contato@vortte.com.br",
        encarregado=os.getenv("LEGAL_ENCARREGADO") or "Raimundo César Ribeiro Leite Filho",
        foro=os.getenv("LEGAL_FORO") or "Fortaleza/CE",
        versao=VERSAO,
        vigencia="30/12/2026",
    )


def contexto(r):
    """Contato de dados nas páginas de conta (login, senha, cadastro)."""
    return dict(contato_email=controlador()["email"])


def termos(r):
    return render(r, "legal/termos.html", dict(c=controlador()))


def privacidade(r):
    return render(r, "legal/privacidade.html", dict(c=controlador()))


def _aluno(u):
    return Aluno.objects.get_or_create(usuario=u)[0]


def pendente(u):
    """Falta aceitar a versão atual? Só lê: não cria o Aluno de quem ainda não tem."""
    versao = Aluno.objects.filter(usuario=u).values_list("termos_versao", flat=True).first()
    return versao != VERSAO


# Rotas que funcionam antes do aceite (achado M2 da auditoria). Tudo o mais do aluno
# espera o aceite da versão atual. As rotas da equipe (/gestao/, /painel/, /acervo/)
# e a API do banco (/banco/, com chave própria) não tratam dados do aluno logado
# e ficam fora deste bloqueio.
LIVRES = ("/termos/", "/privacidade/", "/perfil/aceite/", "/perfil/exportar/", "/perfil/excluir/", "/perfil/email/",
          "/sair/", "/entrar/", "/esqueci-senha/", "/redefinir/", "/cadastro/", "/versao/",
          "/static/", "/tema/", "/aluno-teste/voltar/", "/gestao/", "/painel/", "/acervo/", "/banco/")
MSG_PENDENTE = "Antes de continuar, aceite os Termos de uso e a Política de privacidade."


class ExigeAceite:
    """O servidor barra quem ainda não aceitou a versão atual dos termos e da política.

    Antes só a tela pedia o aceite; as rotas JSON funcionavam sem ele. Liberado:
    a página do app (que mostra a tela de aceite), os documentos, o aceite, baixar
    os dados, excluir a conta, sair e as rotas de senha. /dados/ responde só a
    conta, para a tela saber que falta o aceite.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, r):
        u = getattr(r, "user", None)
        if (
            u is None
            or not u.is_authenticated
            or not getattr(settings, "EXIGIR_ACEITE", True)
            or r.path == "/"
            or r.path.startswith(LIVRES)
            or not pendente(u)
        ):
            return self.get_response(r)
        if r.path == "/dados/" and r.method == "GET":
            from .conta import dados_conta

            return JsonResponse(dict(conta=dados_conta(u)))
        return JsonResponse(dict(erro=MSG_PENDENTE, termos_pendente=True), status=403)


MSG_MENOR_12 = "O Vortte não pode ser usado por menores de 12 anos."


def _idade(d):
    """Idade declarada no aceite (achado B5): {idade, responsavel_nome, responsavel_email} ou ValueError."""
    from django.core.exceptions import ValidationError
    from django.core.validators import validate_email

    if not isinstance(d, dict):
        raise ValueError("Dados inválidos.")
    idade = d.get("idade")
    if idade == "maior":
        return dict(idade="maior", responsavel_nome="", responsavel_email="")
    if idade == "menor_12":
        # Achado Q60 da auditoria de 30/12 (César: "Pode seguir"): menor de 12 anos não usa o Vortte.
        raise ValueError(MSG_MENOR_12)
    if idade != "responsavel":
        raise ValueError("Diga se você tem 18 anos ou mais.")
    nome, email = d.get("responsavel_nome"), d.get("responsavel_email")
    nome = nome.strip()[:150] if isinstance(nome, str) else ""
    email = email.strip()[:254] if isinstance(email, str) else ""
    if not nome:
        raise ValueError("Escreva o nome do seu responsável.")
    try:
        validate_email(email)
    except ValidationError:
        raise ValueError("Escreva um e-mail válido do seu responsável.")
    return dict(idade="responsavel", responsavel_nome=nome, responsavel_email=email)


@never_cache
@login_required
def aceite(r):
    """Aceite da versão atual dos termos e da política, com a idade declarada (achado B5 da auditoria:
    os termos pedem 18 anos ou a autorização do responsável, e nada no cadastro perguntava)."""
    if r.method != "POST":
        return HttpResponse(status=405)
    try:
        corpo = ler_json(r.body or b"{}")
    except ValueError:
        corpo = None
    try:
        idade = _idade(corpo)
    except ValueError as exc:
        return JsonResponse(dict(erro=str(exc)), status=400)
    a = _aluno(r.user)
    a.termos_versao, a.termos_aceitos_em = VERSAO, timezone.now()
    for k, v in idade.items():
        setattr(a, k, v)
    a.save(update_fields=["termos_versao", "termos_aceitos_em", *idade])
    return JsonResponse(dict(ok=True, versao=VERSAO))


@never_cache
@login_required
def exportar(r):
    """Art. 18 da LGPD: acesso e portabilidade. Tudo que o Vortte guarda sobre o aluno, em JSON."""
    u, a = r.user, _aluno(r.user)
    respostas = Resposta.objects.filter(tentativa__aluno=u).select_related("tentativa__lista", "alternativa", "posicao")
    dados = dict(
        gerado_em=timezone.now().isoformat(),
        conta=dict(usuario=u.username, nome=u.first_name, sobrenome=u.last_name, email=u.email,
                   criada_em=u.date_joined.isoformat(), ultimo_acesso=u.last_login.isoformat() if u.last_login else None,
                   whatsapp=a.whatsapp, cidade=a.cidade, tem_foto=bool(a.foto), tema=a.tema,
                   # a própria foto, em base64 (achado N21 da auditoria de 28/12, noite)
                   foto_jpeg_base64=base64.b64encode(bytes(a.foto)).decode() if a.foto else None,
                   termos_versao=a.termos_versao, idade=a.get_idade_display() if a.idade else "",
                   responsavel_nome=a.responsavel_nome, responsavel_email=a.responsavel_email,
                   termos_aceitos_em=a.termos_aceitos_em.isoformat() if a.termos_aceitos_em else None),
        preparacao=[dict(perfil=p.perfil, criado_em=p.criado.isoformat()) for p in Pedido.objects.filter(aluno=u)],
        tentativas=[dict(lista=t.lista.titulo, em=t.criada.isoformat()) for t in Tentativa.objects.filter(aluno=u).select_related("lista")],
        respostas=[dict(lista=x.tentativa.lista.titulo, em=x.tentativa.criada.isoformat(), posicao=x.posicao_id,
                        alternativa=x.alternativa.texto if x.alternativa else None, estado=x.estado,
                        segundos=x.segundos, observacao=x.observacao) for x in respostas],
        treinos=[dict(titulo=t.titulo, pedido=t.pedido, status=t.status, excluido=t.excluido, criado_em=t.criado.isoformat())
                 for t in TreinoLivre.objects.filter(aluno=u)],
        reportes_de_erro=[dict(questao=x.questao_id, comentario=x.comentario, situacao=x.situacao,
                               criado_em=x.criado.isoformat()) for x in ReporteErro.objects.filter(aluno=u)],
        banco_de_duvidas=duvidas.exportar(u),
        conversas_com_a_ia=conversa.exportar(u),
        metodo_vortte=fila.exportar(u),
        explicacoes_guiadas=[dict(questao=e.questao_id, situacao=e.situacao, texto=e.texto, criada_em=e.criada.isoformat())
                             for e in ExplicacaoGuiada.objects.filter(duvida__aluno=u)],
        pedidos_de_edital=[dict(concurso=x.concurso, cargo=x.cargo, situacao=x.situacao) for x in u.editais_pedidos.all()],
    )
    resp = HttpResponse(json.dumps(dados, ensure_ascii=False, indent=2), content_type="application/json; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="vortte-meus-dados-{u.username}.json"'
    return resp


@never_cache
@login_required
def excluir_conta(r):
    """Art. 18, VI: eliminação. Apaga a conta e tudo ligado a ela; o material de estudo gerado fica sem vínculo."""
    if r.method != "POST":
        return HttpResponse(status=405)
    try:
        d = ler_json(r.body)
    except ValueError:
        return JsonResponse(dict(erro="Dados inválidos."), status=400)
    if not isinstance(d, dict):  # achado B14: corpo [] dava erro 500
        return JsonResponse(dict(erro="Dados inválidos."), status=400)
    d = {k: v if isinstance(v, str) else "" for k, v in d.items()}
    u = r.user
    if u.is_staff or u.is_superuser:
        return JsonResponse(dict(erro="Conta de administrador não se exclui por aqui."), status=400)
    if (d.get("confirmacao") or "").strip().upper() != "EXCLUIR":
        return JsonResponse(dict(erro='Digite EXCLUIR para confirmar.'), status=400)
    from .conta import MSG_LIMITE_SENHA
    from .limites import senha_bloqueada, senha_errada

    if senha_bloqueada(r, u.get_username()):
        return JsonResponse(dict(erro=MSG_LIMITE_SENHA), status=429)
    if not authenticate(r, username=u.username, password=d.get("senha") or ""):
        senha_errada(r, u.get_username())
        return JsonResponse(dict(erro="Senha incorreta."), status=400)
    with transaction.atomic():
        registrar_exclusao(u)
        logout(r)
        apagar_conta(u)
    return JsonResponse(dict(ok=True))


# Exclusões guardadas pelo prazo das cópias de segurança do banco (achado V27 da auditoria de 30/12): a cópia
# diária fica até 13 meses no Drive (as 30 últimas, a primeira de cada mês por 12 meses e 30 dias na lixeira).
PRAZO_EXCLUSOES = datetime.timedelta(days=396)


def _sais():
    """Sal do servidor: EXCLUSOES_SAL no .env, ou a SECRET_KEY (e as antigas, em SECRET_KEY_FALLBACKS)."""
    proprio = os.getenv("EXCLUSOES_SAL")
    if proprio:
        return [proprio]
    return [settings.SECRET_KEY, *getattr(settings, "SECRET_KEY_FALLBACKS", [])]


def hash_email(email, sal=None):
    """SHA-256 (HMAC) do e-mail normalizado com o sal do servidor. E-mail vazio fica vazio."""
    email = (email or "").strip().lower()
    if not email:
        return ""
    sal = sal if sal is not None else _sais()[0]
    return hmac.new(sal.encode(), email.encode(), hashlib.sha256).hexdigest()


def faxina_exclusoes(agora=None):
    """Apaga o registro das exclusões mais velhas que o prazo das cópias. Devolve quantos saíram."""
    from .models import ContaExcluida

    limite = (agora or timezone.now()) - PRAZO_EXCLUSOES
    return ContaExcluida.objects.filter(excluida_em__lt=limite).delete()[0]


def registrar_exclusao(u, quando=None):
    """Guarda o mínimo para apagar a conta de novo se uma cópia do banco for restaurada (V27)."""
    from .models import ContaExcluida

    faxina_exclusoes()
    return ContaExcluida.objects.create(conta_id=u.pk, email_hash=hash_email(u.email or u.username),
                                        excluida_em=quando or timezone.now())


def contas_a_reapagar():
    """Contas que voltaram com uma cópia restaurada: mesmo id, ou mesmo e-mail, de uma exclusão registrada,
    criadas até a data da exclusão (uma conta nova que reusou o id depois não entra). Equipe nunca entra."""
    from django.contrib.auth.models import User

    from .models import ContaExcluida

    por_id, por_email = {}, {}
    for e in ContaExcluida.objects.all():
        por_id[e.conta_id] = max(por_id.get(e.conta_id, e.excluida_em), e.excluida_em)
        if e.email_hash:
            por_email[e.email_hash] = max(por_email.get(e.email_hash, e.excluida_em), e.excluida_em)
    if not por_id:
        return []
    sais = _sais()
    achadas = []
    for u in User.objects.filter(is_staff=False, is_superuser=False).order_by("pk"):
        datas = [por_id.get(u.pk)]
        email = u.email or u.username
        datas += [por_email.get(hash_email(email, s)) for s in sais]
        datas = [d for d in datas if d is not None]
        if datas and u.date_joined <= max(datas):
            achadas.append(u)
    return achadas

def apagar_conta(u):
    """Apaga a conta e tudo ligado a ela (art. 18, VI). Usado pelo "Excluir minha conta" e pelo
    manage.py reaplicar_exclusoes, que apaga de novo a conta que voltou com uma cópia restaurada (V27)."""
    with transaction.atomic():
        Lote.objects.filter(pedido__aluno=u).update(pedido=None)
        # O reporte fica (a questão segue fora de circulação até a equipe decidir), sem o
        # comentário que a pessoa escreveu; o vínculo some com a conta (SET_NULL).
        ReporteErro.objects.filter(aluno=u).update(comentario="")
        # Pedido de edital que só ela fez e que a equipe não pôs na base sai junto. O que já
        # está na base é edital oficial conferido e fica, sem ligação com ela.
        for p in u.editais_pedidos.exclude(situacao="aprovado"):
            if not p.alunos.exclude(pk=u.pk).exists():
                p.delete()
        # O registro de ações do /painel/ guardava o e-mail da conta excluída (achado N21).
        from django.contrib.admin.models import LogEntry
        from django.contrib.auth.models import User
        from django.contrib.contenttypes.models import ContentType

        LogEntry.objects.filter(content_type=ContentType.objects.get_for_model(User), object_id=str(u.pk)).delete()
        # Achado Q53 da auditoria de 30/12: as edições dos outros modelos dela (Aluno, Dúvida, nó...) guardavam o
        # e-mail no texto do registro, as sessões dela em outros aparelhos ficavam na tabela e o título que ela
        # digitou no treino ficava dentro do lote.
        from django.db.models import Q

        from .models import Aluno, Lista, TreinoLivre

        marcas = {x for x in (u.email, u.username) if x}
        cond = Q(content_type=ContentType.objects.get_for_model(Aluno),
                 object_id__in=[str(pk) for pk in Aluno.objects.filter(usuario=u).values_list("pk", flat=True)])
        for x in marcas:
            cond |= Q(object_repr__icontains=x) | Q(change_message__icontains=x)
        LogEntry.objects.filter(cond).delete()
        _apagar_sessoes(u)
        for t in TreinoLivre.objects.filter(aluno=u, lote__isnull=False).select_related("lote"):
            mat = t.lote.material if isinstance(t.lote.material, dict) else {}
            if isinstance(mat.get("plano"), str):
                mat["plano"] = "Treino livre"
            for lst in mat.get("listas") or []:
                if isinstance(lst, dict):
                    lst["titulo"] = "Treino livre"
            t.lote.material = mat
            t.lote.save(update_fields=["material"])
            Lista.objects.filter(lote=t.lote).update(titulo="Treino livre")
        u.delete()


def _apagar_sessoes(u):
    """Sessões da conta em todos os aparelhos (achado Q53)."""
    from django.contrib.sessions.models import Session

    alvo = str(u.pk)
    for sess in Session.objects.all().iterator():
        try:
            if sess.get_decoded().get("_auth_user_id") == alvo:
                sess.delete()
        except Exception:  # noqa: BLE001 — sessão estragada não impede a exclusão
            continue
