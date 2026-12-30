"""Content-Security-Policy (achado B1 da auditoria, 27/12/2026; fechada em 28/12/2026).

O app só carrega o que está no próprio site: scripts, estilos, fontes e imagens de `dist/`, e as
chamadas `fetch` vão para o próprio servidor. A política bloqueia script, imagem ou chamada para
outro domínio (o caminho comum de um XSS mandar dados para fora), plugins, `<base>` trocado e o site
dentro de moldura de outro site.

Script só de arquivo do próprio site: nada de <script> escrito na página nem onclick="...". As telas
usam data-ao-click="..." e afins, lidos por dist/eventos.js. Se alguém conseguir enfiar HTML numa
página (num nome ou num texto de questão), o navegador não roda o script que vier junto.
style-src continua com 'unsafe-inline' por causa dos style="..." do frontend e do KaTeX.
"""

POLITICA = "; ".join([
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data: blob:",
    "font-src 'self' data:",
    "connect-src 'self'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
])


class PoliticaDeConteudo:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        resp = self.get_response(request)
        resp.headers.setdefault("Content-Security-Policy", POLITICA)
        return resp


EQUIPE_ATE = "_equipe_ate"


def eh_equipe(user):
    return bool(getattr(user, "is_staff", False) or getattr(user, "is_superuser", False))


def prazo_da_equipe(session):
    """Hora em que a sessão da equipe acaba (achado V13), ou None se ela não tem prazo marcado."""
    from datetime import datetime

    try:
        ate = datetime.fromisoformat(session.get(EQUIPE_ATE) or "")
    except (TypeError, ValueError):
        return None
    return ate if ate.tzinfo else None


def marcar_equipe(session, ate=None):
    """Põe na sessão o prazo fixo da equipe (padrão: SESSAO_EQUIPE_HORAS a partir de agora). A sessão e o cookie
    acabam nessa hora, mesmo com uso (set_expiry com data, não com segundos, que renovariam a cada gravação)."""
    from datetime import timedelta

    from django.conf import settings
    from django.utils import timezone

    if ate is None:
        ate = timezone.now() + timedelta(hours=settings.SESSAO_EQUIPE_HORAS)
    session[EQUIPE_ATE] = ate.isoformat()
    session.set_expiry(ate)
    return ate


class RenovaSessao:
    """Login que se renova com o uso (auditoria de UX de 30/12, U6), só para aluno.

    O Django conta o prazo do cookie da sessão (SESSION_COOKIE_AGE, 90 dias) a partir da última vez que a sessão
    foi gravada. Gravar a cada pedido pesa no banco; aqui a sessão de quem entrou é marcada como mudada uma vez por
    dia de uso, e o prazo volta a 90 dias a partir daquele dia. Quem fica 90 dias sem abrir o app entra de novo.

    Equipe (is_staff ou superusuário), no app e no /painel/, e a sessão do aluno de teste aberta por ela: prazo
    fixo de SESSAO_EQUIPE_HORAS (12 h) contado da entrada, sem renovar (achado V13 da quinta auditoria, 30/12).
    Passou do prazo, sai da conta. Sessão da equipe aberta antes desta regra ganha o prazo no primeiro uso.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        from django.utils import timezone

        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            if eh_equipe(user) or EQUIPE_ATE in request.session:
                ate = prazo_da_equipe(request.session)
                if ate is None:
                    marcar_equipe(request.session)
                elif ate <= timezone.now():
                    from django.contrib.auth import logout

                    logout(request)
            else:
                hoje = timezone.localdate().isoformat()
                if request.session.get("_renovada") != hoje:
                    request.session["_renovada"] = hoje
        resp = self.get_response(request)
        # Quem entrou neste pedido (/entrar/ ou /painel/login/) já sai com o prazo curto no cookie.
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated and eh_equipe(user) and prazo_da_equipe(request.session) is None:
            marcar_equipe(request.session)
        return resp
