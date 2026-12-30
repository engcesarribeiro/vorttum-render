"""O que a chave do app enxerga no OpenRouter, para o card de gasto no Início do /#admin.

O saldo da conta (créditos comprados menos o que já foi usado) só sai de
GET /api/v1/credits, que exige uma chave de gerenciamento (management key). Essa chave
também cria e apaga outras chaves da conta, então ela não fica no servidor (achado M6 da
auditoria, decisão do César em 27/12/2026). O saldo ele confere no site do OpenRouter.

Com o app falando com o OpenRouter, o card mostra o que a chave comum (OPENAI_API_KEY)
enxerga em GET /api/v1/key: limite da chave, se tiver, e quanto ela já usou.

Ambiente:
- OPENROUTER_SALDO_MINUTOS: de quanto em quanto tempo consulta de novo (padrão 10).

A resposta fica guardada no modelo Estado (chave "saldo-openrouter"), que vale para
todos os processos do gunicorn. O Início atualiza a cada 15 s, mas o OpenRouter só é
consultado quando a cópia guardada passou do prazo. Falha também fica guardada (por 2
minutos) para não insistir a cada 15 s. Erro ou demora nunca quebram o Início: o card
mostra a mensagem e segue.
"""

import json
import logging
import os
import urllib.error
import urllib.request
from datetime import datetime, timedelta

from django.utils import timezone

log = logging.getLogger(__name__)

API = "https://openrouter.ai/api/v1"
CHAVE_ESTADO = "saldo-openrouter"
TEMPO_LIMITE = 6  # segundos
MINUTOS_PADRAO = 10
MINUTOS_FALHA = 2


def _minutos():
    try:
        return max(float(os.getenv("OPENROUTER_SALDO_MINUTOS", "") or MINUTOS_PADRAO), 1.0)
    except ValueError:
        return MINUTOS_PADRAO


def _usa_openrouter():
    return "openrouter.ai" in (os.getenv("OPENAI_BASE_URL") or "")


def _numero(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _buscar(caminho, chave):
    """GET na API do OpenRouter. Devolve o objeto "data" ou levanta ErroSaldo."""
    req = urllib.request.Request(
        API + caminho,
        headers={"Authorization": "Bearer " + chave, "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=TEMPO_LIMITE) as r:
            corpo = json.loads(r.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        raise ErroSaldo(e.code) from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise ErroSaldo("rede") from None
    except ValueError:
        raise ErroSaldo("resposta") from None
    dados = corpo.get("data") if isinstance(corpo, dict) else None
    if not isinstance(dados, dict):
        raise ErroSaldo("resposta")
    return dados


class ErroSaldo(Exception):
    pass


MENSAGENS = {
    401: "O OpenRouter recusou a chave (inválida ou apagada).",
    403: "O OpenRouter não deixou esta chave ver os próprios dados.",
    429: "O OpenRouter pediu para esperar um pouco. Tento de novo em alguns minutos.",
    "rede": "Não deu para falar com o OpenRouter agora. Tento de novo em alguns minutos.",
    "resposta": "O OpenRouter respondeu num formato que eu não esperava.",
}


def _mensagem(codigo):
    if codigo in MENSAGENS:
        return MENSAGENS[codigo]
    if isinstance(codigo, int) and codigo >= 500:
        return "O OpenRouter está com problema agora. Tento de novo em alguns minutos."
    return f"O OpenRouter respondeu com erro ({codigo})."


def consultar():
    """Vai ao OpenRouter agora, sem olhar a cópia guardada."""
    comum = os.getenv("OPENAI_API_KEY", "").strip()
    if not (_usa_openrouter() and comum):
        return dict(tipo="desligado")
    try:
        d = _buscar("/key", comum)
    except ErroSaldo as e:
        return dict(tipo="chave", erro=_mensagem(e.args[0]))
    limite = _numero(d.get("limit"))
    return dict(
        tipo="chave",
        limite=limite,
        restante=_numero(d.get("limit_remaining")) if limite is not None else None,
        reinicia=d.get("limit_reset") or None,
        usado_chave=_numero(d.get("usage")),
    )


def situacao():
    """O que o card mostra. Usa a cópia guardada enquanto ela estiver no prazo."""
    from .models import Estado

    if not (_usa_openrouter() and os.getenv("OPENAI_API_KEY", "").strip()):
        return dict(tipo="desligado")
    agora = timezone.now()
    e = Estado.objects.filter(chave=CHAVE_ESTADO).first()
    v = e.valor if e and isinstance(e.valor, dict) else {}
    try:
        validade = datetime.fromisoformat(v["valido_ate"])
    except (KeyError, TypeError, ValueError):
        validade = None
    # Cópia de antes (com o saldo da conta) não vale mais: só a da chave comum.
    if validade and validade > agora and v.get("tipo") in ("chave", "erro"):
        return v
    try:
        novo = consultar()
    except Exception:  # nunca derruba o Início
        log.exception("Falha inesperada ao ler a chave no OpenRouter")
        novo = dict(tipo="erro", erro="Não deu para ler o OpenRouter agora.")
    falhou = bool(novo.get("erro"))
    novo["consultado"] = agora.isoformat()
    novo["valido_ate"] = (agora + timedelta(minutes=MINUTOS_FALHA if falhou else _minutos())).isoformat()
    Estado.objects.update_or_create(chave=CHAVE_ESTADO, defaults=dict(valor=novo))
    return novo
