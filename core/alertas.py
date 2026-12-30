"""Registro de erros com alerta por e-mail (achado B8 da auditoria, 28/12/2026).

Todo erro vai para o journal (saída padrão do Gunicorn e do worker). Erro de nível ERROR ou acima
também vira um e-mail curto para a equipe, no mesmo endereço do aviso de gasto da IA
(`ALERTA_EMAIL`, senão `IA_AVISO_EMAIL`, senão `gasto.AVISO_PADRAO`).

O e-mail não leva dados pessoais: só o tipo do erro, o lugar no código, a rota (sem a query) e o
modelo da mensagem, sem os valores (achado B25 da auditoria de 28/12). Nada de corpo do pedido, cookies, usuário ou IP,
que o AdminEmailHandler padrão do Django mandaria.

Para não gastar os 300 e-mails por dia da Brevo: o mesmo erro (mesmo tipo e mesmo lugar) manda no
máximo um e-mail por hora, e o servidor inteiro manda no máximo 10 por hora (controle num arquivo com
trava, dividido entre os processos).
"""

import logging
import os
import re
import tempfile
import threading
import time
import traceback

JANELA = 3600  # segundos
MAX_POR_JANELA = 10

_trava = threading.Lock()
_ultimo = {}  # assinatura -> horário do último e-mail
_enviados = []  # horários dos e-mails desta janela (só quando o arquivo de controle não abre)
_enviando = threading.local()


def destino():
    from .gasto import AVISO_PADRAO

    return os.getenv("ALERTA_EMAIL") or os.getenv("IA_AVISO_EMAIL") or AVISO_PADRAO


def limpar(texto, limite=300):
    """Tira e-mails e números longos (CPF, telefone, cartão) e corta o tamanho.

    Corta o texto antes das expressões (achado M11 da auditoria de 28/12/2026): a de e-mail é
    quadrática, e uma mensagem de erro com o valor que o aluno mandou (até 2,5 MB) prendia o
    processo por vários segundos. Do pedaço cortado sai a última palavra, que pode ser um e-mail
    ou um número partido ao meio e escaparia das expressões.
    """
    texto = str(texto)
    corte = max(limite * 4, 200)
    if len(texto) > corte:
        texto = texto[:corte]
        partes = texto.rsplit(None, 1)
        if len(partes) == 2:
            texto = partes[0] + " …"
    texto = re.sub(r"[\w.+-]+@[\w-]+(\.[\w-]+)+", "[e-mail]", texto)
    texto = re.sub(r"\d[\d.\-/ ]{7,}\d", "[número]", texto)
    texto = re.sub(r"[A-Za-z0-9_\-:]{20,}", "[código]", texto)  # tokens de link (cadastro, senha)
    return texto[:limite]


def _lugar(exc_info):
    """Arquivo, linha e função do código do app onde o erro estourou (senão, o último quadro)."""
    if not exc_info or not exc_info[2]:
        return ""
    quadros = traceback.extract_tb(exc_info[2])
    nossos = [q for q in quadros if "/core/" in q.filename or q.filename.endswith(("urls.py", "settings.py"))]
    q = (nossos or quadros)[-1]
    caminho = q.filename.split("/core/")[-1] if "/core/" in q.filename else os.path.basename(q.filename)
    return f"{caminho}:{q.lineno} ({q.name})"


def _pilha(exc_info):
    """Só arquivo, linha e função de cada quadro: sem valores de variáveis nem a mensagem."""
    if not exc_info or not exc_info[2]:
        return ""
    linhas = []
    for q in traceback.extract_tb(exc_info[2])[-12:]:
        caminho = q.filename.split("/site-packages/")[-1].split("/vortte-concursos/")[-1]
        linhas.append(f"  {caminho}:{q.lineno} em {q.name}")
    return "\n".join(linhas)


_arquivo_teste = None


def _arquivo():
    """Onde fica o controle de envios, dividido entre os processos do servidor (Gunicorn e worker), fora da
    pasta do código. Não precisa durar: vale por uma hora."""
    return _arquivo_teste or os.getenv("ALERTAS_ARQUIVO") or os.path.join(tempfile.gettempdir(), "vortte-alertas.json")


def _decidir(estado, chave, agora):
    """Aplica as regras no controle (ultimo: chave -> hora; enviados: horas) e diz se manda."""
    ultimo = {k: t for k, t in (estado.get("ultimo") or {}).items() if agora - t < JANELA}  # o resto já venceu
    enviados = [t for t in (estado.get("enviados") or []) if agora - t <= JANELA]
    pode = len(enviados) < MAX_POR_JANELA and chave not in ultimo
    if pode:
        ultimo[chave] = agora
        enviados.append(agora)
    estado["ultimo"], estado["enviados"] = ultimo, enviados
    return pode


def _pode_mandar(assinatura, agora=None):
    """Achado B25 da auditoria de 28/12: o limite (um e-mail por erro por hora, 10 por hora no total) vale
    para o servidor inteiro, num arquivo com trava, e não mais para cada processo; e o controle não cresce
    sem fim (o que passou de uma hora sai). Sem o arquivo, vale a conta do processo."""
    import fcntl
    import hashlib
    import json

    agora = time.time() if agora is None else agora
    chave = hashlib.sha256(repr(assinatura).encode()).hexdigest()[:24]
    with _trava:
        try:
            with open(_arquivo(), "a+", encoding="utf-8") as f:
                fcntl.flock(f, fcntl.LOCK_EX)
                f.seek(0)
                try:
                    estado = json.loads(f.read() or "{}")
                    estado = estado if isinstance(estado, dict) else {}
                except ValueError:
                    estado = {}
                pode = _decidir(estado, chave, agora)
                f.seek(0)
                f.truncate()
                f.write(json.dumps(estado))
                return pode
        except OSError:
            estado = dict(ultimo=dict(_ultimo), enviados=list(_enviados))
            pode = _decidir(estado, chave, agora)
            _ultimo.clear()
            _ultimo.update(estado["ultimo"])
            _enviados[:] = estado["enviados"]
            return pode


def zerar():
    """Para os testes: controle vazio num arquivo só deste processo."""
    global _arquivo_teste

    with _trava:
        _ultimo.clear()
        _enviados.clear()
        fd, _arquivo_teste = tempfile.mkstemp(prefix="vortte-alertas-teste-", suffix=".json")
        os.close(fd)


class AlertaPorEmail(logging.Handler):
    def emit(self, record):
        if getattr(_enviando, "ativo", False):
            return  # falha ao mandar o próprio alerta não manda outro
        try:
            exc = record.exc_info
            tipo = exc[0].__name__ if exc and exc[0] else ""
            lugar = _lugar(exc)
            assinatura = (record.name, tipo, lugar or str(record.msg)[:80])
            if not _pode_mandar(assinatura):
                return
            rota = ""
            pedido = getattr(record, "request", None)
            if pedido is not None:
                rota = f"{pedido.method} {limpar(pedido.path, 120)}"
                codigo = getattr(record, "status_code", None)
                if codigo:
                    rota += f" → {codigo}"
            # Achado B25: só o modelo da mensagem, sem os valores (que podem ter nome, e-mail ou texto do
            # aluno), e o tipo do erro sem a mensagem dele. O registro completo fica no journal.
            mensagem = limpar(record.msg)
            assunto = f"[Vortte] Erro: {tipo or record.levelname} em {lugar or record.name}"
            texto = "\n".join(
                x
                for x in [
                    "O app registrou um erro.",
                    "",
                    f"Quando: {time.strftime('%d/%m/%Y %H:%M:%S UTC', time.gmtime(record.created))}",
                    f"Onde: {record.name}" + (f" · {rota}" if rota else ""),
                    f"Mensagem: {mensagem}",
                    f"Erro: {tipo} (a mensagem do erro fica só no journal)" if tipo else "",
                    "",
                    "Pilha (só arquivo e linha):" if exc else "",
                    _pilha(exc),
                    "",
                    "O registro completo está no journal do droplet (journalctl -u do app ou do vortte-worker).",
                    "O mesmo erro não manda outro e-mail na próxima hora.",
                ]
                if x is not None
            ).strip()
            self._mandar(assunto[:150], texto)
        except Exception:
            self.handleError(record)

    def _mandar(self, assunto, texto):
        from django.core.mail import send_mail

        _enviando.ativo = True
        try:
            send_mail(assunto, texto, None, [destino()], fail_silently=True)
        finally:
            _enviando.ativo = False
