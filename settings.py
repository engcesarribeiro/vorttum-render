import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).parent
SECRET_KEY = os.environ["SECRET_KEY"]
DEBUG = os.getenv("DEBUG") == "1"
ALLOWED_HOSTS = os.getenv("HOSTS", "localhost,127.0.0.1").split(",")
ROOT_URLCONF = "urls"
INSTALLED_APPS = [
    "django.contrib." + k
    for k in ["admin", "auth", "contenttypes", "sessions", "messages", "staticfiles"]
] + ["core"]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    # Barra o aluno que não aceitou a versão atual dos termos (achado M2 da auditoria)
    "core.legal.ExigeAceite",
    # Login de 90 dias que se renova com o uso para aluno (U6); 12 h sem renovar para a equipe (V13)
    "core.seguranca.RenovaSessao",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "core.legal.contexto",
            ]
        },
    }
]
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        # Em produção o banco fica fora da pasta do código (definido no .env do servidor)
        "NAME": os.getenv("SQLITE_PATH") or BASE_DIR / "db.sqlite3",
    }
}
# Com PGHOST no .env, o app usa o PostgreSQL; sem ele, continua no SQLite.
if os.getenv("PGHOST"):
    _pg_host = os.environ["PGHOST"]
    # Banco no próprio droplet (localhost ou socket) não precisa de SSL obrigatório;
    # banco em outra máquina continua exigindo SSL.
    _pg_local = _pg_host in ("localhost", "127.0.0.1", "::1") or _pg_host.startswith("/")
    DATABASES["default"] = {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ["PGDATABASE"],
        "USER": os.environ["PGUSER"],
        "PASSWORD": os.getenv("PGPASSWORD", ""),
        "HOST": _pg_host,
        "PORT": os.getenv("PGPORT", "5432"),
        "OPTIONS": {"sslmode": os.getenv("PGSSLMODE") or ("prefer" if _pg_local else "require")},
        # Reaproveita a conexão por até 60 s em vez de abrir uma por requisição.
        "CONN_MAX_AGE": int(os.getenv("PG_CONN_MAX_AGE", "60")),
        "CONN_HEALTH_CHECKS": True,
    }
LANGUAGE_CODE = "pt-br"
TIME_ZONE = "America/Fortaleza"
USE_TZ = True
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "public"
STATICFILES_DIRS = [BASE_DIR / "dist"]
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LOGIN_URL = "/entrar/"
LOGIN_REDIRECT_URL = "/"
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = not DEBUG
# Auditoria de UX de 30/12 (U6): o login valia 14 dias contados da entrada e caía mesmo para quem estudava todo dia.
# Agora vale 90 dias e o core.seguranca.RenovaSessao renova uma vez por dia de uso. O Perfil tem "Sair dos outros aparelhos".
SESSION_COOKIE_AGE = 90 * 24 * 3600
# Achado V13 da quinta auditoria (30/12): os 90 dias que se renovam valem só para aluno. Conta da equipe (is_staff ou
# superusuário), no app e no /painel/, fica com sessão de 12 h contadas da entrada, sem renovar (core.seguranca.RenovaSessao).
SESSAO_EQUIPE_HORAS = 12
# Achado V10: entrar com o e-mail da conta (sem diferença de maiúsculas) ou com o usuário (core.limites.EntraPeloEmail).
# O ModelBackend fica na lista só para as sessões abertas antes da troca continuarem valendo.
AUTHENTICATION_BACKENDS = ["core.limites.EntraPeloEmail", "django.contrib.auth.backends.ModelBackend"]
# O nginx encerra o HTTPS e avisa o Django pelo cabeçalho abaixo
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
CSRF_TRUSTED_ORIGINS = [
    o.strip() for o in os.getenv("CSRF_ORIGINS", "").split(",") if o.strip()
]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation." + k}
    for k in [
        # Senha parecida com o e-mail, o nome ou o usuário não passa (achado B2 da auditoria)
        "UserAttributeSimilarityValidator",
        "MinimumLengthValidator",
        "CommonPasswordValidator",
        "NumericPasswordValidator",
    ]
]
MIDDLEWARE.insert(1, "whitenoise.middleware.WhiteNoiseMiddleware")
# Content-Security-Policy em toda resposta (core/seguranca.py, achado B1 da auditoria)
MIDDLEWARE.insert(1, "core.seguranca.PoliticaDeConteudo")

# HSTS (achado B1): o navegador passa a usar só HTTPS neste endereço por 1 ano. O Django só manda o
# cabeçalho em resposta HTTPS (o nginx avisa pelo X-Forwarded-Proto). Sem subdomínios e sem preload.
# O redirecionamento de HTTP para HTTPS fica com o nginx do kit; HSTS_SEGUNDOS=0 no .env desliga.
SECURE_HSTS_SECONDS = 0 if DEBUG else int(os.getenv("HSTS_SEGUNDOS", str(365 * 24 * 3600)))
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"

STATICFILES_FINDERS = [
    "core.staticfiles.ArquivosAluno",
    "django.contrib.staticfiles.finders.AppDirectoriesFinder",
]

# E-mail (Brevo SMTP). Sem EMAIL_HOST no .env, as mensagens só aparecem no log.
EMAIL_HOST = os.getenv("EMAIL_HOST", "")
EMAIL_BACKEND = (
    "django.core.mail.backends.smtp.EmailBackend"
    if EMAIL_HOST
    else "django.core.mail.backends.console.EmailBackend"
)
# A DigitalOcean bloqueia 25, 465 e 587 em conta nova: a Brevo aceita 2525 com STARTTLS
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "2525"))
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_SSL = EMAIL_PORT == 465
EMAIL_USE_TLS = not EMAIL_USE_SSL  # sempre criptografado
EMAIL_TIMEOUT = 15
DEFAULT_FROM_EMAIL = os.getenv(
    "EMAIL_REMETENTE", "Vortte Concursos <nao-responda@vortte.com.br>"
)
SERVER_EMAIL = DEFAULT_FROM_EMAIL
PASSWORD_RESET_TIMEOUT = 60 * 60 * 24  # link de nova senha vale 24 horas

# Registro de erros (achado B8 da auditoria). Tudo de WARNING para cima vai para o journal (saída
# padrão do Gunicorn e do worker); ERROR para cima também manda um e-mail curto para a equipe, sem
# dados pessoais, no mesmo endereço do aviso de gasto da IA (core/alertas.py). ALERTA_EMAIL no .env
# troca o destino; ALERTAS=0 desliga o e-mail. Nos testes o e-mail fica desligado.
TESTANDO = len(sys.argv) > 1 and sys.argv[1] == "test"
ALERTAS = os.getenv("ALERTAS", "1") != "0" and not TESTANDO
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "simples": {"format": "%(asctime)s %(levelname)s %(name)s: %(message)s"},
    },
    "handlers": {
        "journal": {"class": "logging.StreamHandler", "formatter": "simples"},
        "alerta": {"class": "core.alertas.AlertaPorEmail", "level": "ERROR"},
        "nada": {"class": "logging.NullHandler"},
    },
    "root": {
        # Nos testes, nada no terminal (os testes que olham o log usam assertLogs).
        "handlers": ["nada"] if TESTANDO else ["journal", "alerta"] if ALERTAS else ["journal"],
        "level": "WARNING",
    },
    "loggers": {
        # Os loggers do Django já vêm com handlers próprios: sem eles, o erro sobe para a raiz.
        "django": {"handlers": [], "level": "WARNING", "propagate": True},
        # 400, 403 e 404 de cada pedido não ajudam no journal; 500 continua (ERROR).
        "django.request": {"handlers": [], "level": "ERROR", "propagate": True},
        # Robô batendo com outro Host: só no journal, sem e-mail.
        "django.security.DisallowedHost": {"handlers": ["journal"], "level": "ERROR", "propagate": False},
        "core": {"handlers": [], "level": "INFO", "propagate": True},
    },
}
