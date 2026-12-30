"""Teto diário de gasto com a IA, somando todos os alunos, as folhas do método e o painel.

O gasto do dia fica no banco (modelo Estado, chave "gasto-ia-AAAA-MM-DD", dia de Fortaleza).
O custo vem da resposta do OpenRouter (usage.cost, em dólar). Sem esse campo, estima pelos
tokens com IA_PRECO_ENTRADA e IA_PRECO_SAIDA (dólares por milhão de tokens). Chamada que cai depois de
enviada (tempo esgotado) entra com um custo estimado por cima e marcada como estimada (registrar_estimado).

Ambiente:
- IA_TETO_DIARIO_USD: teto do dia em dólar (padrão 10). 0 desliga o teto.
- IA_AVISO_PERCENTUAL: quando avisar por e-mail (padrão 80).
- IA_AVISO_EMAIL: quem recebe o aviso (padrão: AVISO_PADRAO, contato@vortte.com.br, o endereço da marca; achado B26).
- IA_TETO_ALUNO_USD: teto do dia por aluno em dólar (padrão: 20% do teto do dia). 0 desliga.
- IA_RESERVA_METODO_PCT: parte do teto do dia guardada para as folhas do Método (padrão 20).

Gasto por aluno (achado M4 da auditoria): a chamada feita por causa de um aluno (folha que ele
pediu, treino, conversa, explicação guiada) soma também na conta dele do dia, em
"gasto-ia-aluno-<id>-AAAA-MM-DD". Quem passou do teto dele não põe folha nova na fila nem
gera treino ou conversa até a meia-noite; os outros alunos seguem.
"""

import contextlib
import contextvars
import logging
import os

from django.db import transaction
from django.utils import timezone

log = logging.getLogger(__name__)

TETO_PADRAO = 10.0
# Achado B26 da auditoria de 28/12: o e-mail pessoal do dono saiu do código (César: "Pode fazer"). O padrão
# é o endereço da marca; quem quer receber em outro lugar põe IA_AVISO_EMAIL (ou ALERTA_EMAIL) no .env.
AVISO_PADRAO = "contato@vortte.com.br"
ZERO = dict(custo=0.0, chamadas=0, entrada=0, saida=0, estimadas=0, custo_estimado=0.0)
MSG_ALUNO = (
    "A geração de treinos com IA atingiu o limite de hoje. "
    "Seus treinos prontos continuam disponíveis. Tente gerar de novo amanhã."
)


class LimiteTesteAtingido(RuntimeError):
    """O teste de custo da IA (core/teste_custo.py) chegou no gasto máximo dele."""


class TetoIAAtingido(RuntimeError):
    """O gasto do dia com a IA chegou no teto."""

    def __init__(self, msg=MSG_ALUNO):
        super().__init__(msg)


def _numero(nome, padrao):
    try:
        return float(os.getenv(nome, "") or padrao)
    except ValueError:
        return padrao


def teto():
    return max(_numero("IA_TETO_DIARIO_USD", TETO_PADRAO), 0.0)


def _chave(dia=None):
    return "gasto-ia-" + (dia or timezone.localdate()).isoformat()


_aluno_atual = contextvars.ContextVar("aluno_do_gasto", default=None)
_barrar_aluno = contextvars.ContextVar("barrar_no_teto_do_aluno", default=False)


@contextlib.contextmanager
def por_aluno(aluno, barrar=False):
    """Tudo o que a IA gastar dentro do bloco também conta no dia deste aluno (usuário ou id). Com barrar, cada
    chamada confere também o teto do aluno (achado Q40 da auditoria de 30/12: só era conferido antes de entrar na
    fila, e uma folha ou dois treinos passavam muito do teto). Só para o que é dele (P3, treino)."""
    pk = getattr(aluno, "pk", aluno)
    token = _aluno_atual.set(pk)
    token_b = _barrar_aluno.set(bool(barrar and pk))
    try:
        yield
    finally:
        _barrar_aluno.reset(token_b)
        _aluno_atual.reset(token)


_medidor = contextvars.ContextVar("medidor_de_gasto", default=None)


@contextlib.contextmanager
def medir(limite=None, ja_gasto=0.0, dia_max=None):
    """Soma à parte o que a IA gastar dentro do bloco (teste de custo do admin).

    Com `limite`, checar() barra a próxima chamada quando ja_gasto + o gasto do bloco chega nele.
    Com `dia_max`, barra também quando o gasto do dia inteiro chega nele (achado B21: o teste não pode
    gastar a parte do teto que é dos alunos). A chamada que está em curso termina: o teste pode passar
    do limite pelo custo de uma chamada."""
    m = dict(custo=0.0, chamadas=0, entrada=0, saida=0, estimadas=0, limite=limite, ja_gasto=ja_gasto, dia_max=dia_max)
    token = _medidor.set(m)
    try:
        yield m
    finally:
        _medidor.reset(token)


TETO_ALUNO_SEM_TETO_DO_DIA = 2.0  # dólar: com o teto do dia desligado (0), o do aluno não some junto (achado Q45)


def teto_aluno():
    padrao = round(teto() * 0.2, 4) if teto() else TETO_ALUNO_SEM_TETO_DO_DIA
    return max(_numero("IA_TETO_ALUNO_USD", padrao), 0.0)


def _chave_aluno(pk, dia=None):
    return f"gasto-ia-aluno-{pk}-" + (dia or timezone.localdate()).isoformat()


def do_aluno(aluno):
    """Quanto a IA gastou hoje por causa deste aluno (dólar)."""
    from .models import Estado

    pk = getattr(aluno, "pk", aluno)
    e = Estado.objects.filter(chave=_chave_aluno(pk)).first()
    return float((e.valor or {}).get("custo", 0.0)) if e else 0.0


def aluno_atingiu(aluno):
    limite = teto_aluno()
    return bool(limite) and aluno is not None and do_aluno(aluno) >= limite


def _faxina_alunos():
    """Só a conta de hoje de cada aluno serve para alguma coisa."""
    from .models import Estado

    fim = "-" + timezone.localdate().isoformat()
    Estado.objects.filter(chave__startswith="gasto-ia-aluno-").exclude(chave__endswith=fim).delete()


def alunos_no_teto():
    """Ids dos alunos que passaram do teto deles hoje."""
    from .models import Estado

    limite = teto_aluno()
    if not limite:
        return set()
    _faxina_alunos()
    fim = "-" + timezone.localdate().isoformat()
    ids = set()
    for chave, valor in Estado.objects.filter(chave__startswith="gasto-ia-aluno-", chave__endswith=fim).values_list("chave", "valor"):
        if float((valor or {}).get("custo", 0.0)) >= limite:
            ids.add(int(chave[len("gasto-ia-aluno-"):-len(fim)]))
    return ids


def hoje():
    from .models import Estado

    e = Estado.objects.filter(chave=_chave()).first()
    return {**ZERO, **(e.valor if e else {})}


# Reserva do Método (achado N17 da auditoria de 28/12, noite): com o teto por aluno em 20% do dia, cinco alunos
# pesados paravam a IA de todos, inclusive as folhas do Método, que servem a todos os alunos. Agora treino,
# conversa, explicação e edital param quando o dia chega em (100 - IA_RESERVA_METODO_PCT)% do teto; as folhas do
# Método (gerar dentro de para_metodo) seguem até o teto.
RESERVA_METODO_PADRAO = 20
_uso = contextvars.ContextVar("uso_da_ia", default="geral")


@contextlib.contextmanager
def para_metodo():
    """O que a IA gastar dentro do bloco é do Método e pode usar a reserva do teto."""
    token = _uso.set("metodo")
    try:
        yield
    finally:
        _uso.reset(token)


def reserva_metodo():
    return min(max(_numero("IA_RESERVA_METODO_PCT", RESERVA_METODO_PADRAO), 0.0), 100.0) / 100


def atingido(metodo=None):
    """O gasto do dia chegou no teto? Fora do Método (metodo False), o teto desconta a reserva do Método."""
    limite = teto()
    if not limite:
        return False
    if metodo is None:
        metodo = _uso.get() == "metodo"
    if not metodo:
        limite *= 1 - reserva_metodo()
    return hoje()["custo"] >= limite


def checar():
    """Chame antes de cada chamada à IA."""
    if atingido():
        raise TetoIAAtingido()
    if _barrar_aluno.get() and aluno_atingiu(_aluno_atual.get()):
        raise TetoIAAtingido()
    m = _medidor.get()
    if m and m["limite"] and m["ja_gasto"] + m["custo"] >= m["limite"]:
        raise LimiteTesteAtingido("o teste chegou no gasto máximo dele")
    if m and m.get("dia_max") is not None and hoje()["custo"] >= m["dia_max"]:
        raise LimiteTesteAtingido("o gasto do dia chegou na parte do teto que é do teste")


def _inteiro(x):
    try:
        return int(x or 0)
    except (TypeError, ValueError):
        return 0


def custo_da_resposta(usage):
    """Custo em dólar informado pelo OpenRouter, ou estimado pelos tokens."""
    if usage is None:
        return 0.0, 0, 0
    entrada = _inteiro(getattr(usage, "prompt_tokens", None) or getattr(usage, "input_tokens", None))
    saida = _inteiro(getattr(usage, "completion_tokens", None) or getattr(usage, "output_tokens", None))
    custo = getattr(usage, "cost", None)
    if custo is None and isinstance(getattr(usage, "model_extra", None), dict):
        custo = usage.model_extra.get("cost")
    try:
        custo = float(custo)
    except (TypeError, ValueError):
        custo = (
            entrada * _numero("IA_PRECO_ENTRADA", 1.0) + saida * _numero("IA_PRECO_SAIDA", 4.0)
        ) / 1_000_000
    return max(custo, 0.0), entrada, saida


CARACTERES_POR_TOKEN = 3  # para estimar a entrada pelo tamanho do texto; português dá perto de 4, 3 é a conta por cima


def registrar_estimado(pedido, max_saida):
    """Chamada que caiu depois de enviada (tempo esgotado, conexão cortada): sem resposta não há custo informado, mas
    o provedor cobra mesmo assim (achado V5 da quinta auditoria, 30/12). Soma um custo estimado por cima: a saída
    inteira que o pedido permitia (max_saida tokens) mais a entrada pelo tamanho do texto, nos preços de
    IA_PRECO_ENTRADA e IA_PRECO_SAIDA. Fica marcado como estimado (campo "estimadas" do dia, do aluno e do medidor)."""
    from types import SimpleNamespace

    entrada = len(str(pedido or "")) // CARACTERES_POR_TOKEN + 1
    return registrar(SimpleNamespace(prompt_tokens=entrada, completion_tokens=max(int(max_saida or 0), 0)), estimado=True)


def registrar(usage, estimado=False):
    """Soma o custo de uma chamada ao dia e manda o aviso quando passa do ponto. `estimado`: a chamada caiu antes da
    resposta e o custo é a estimativa de registrar_estimado."""
    from .models import Estado

    custo, entrada, saida = custo_da_resposta(usage)
    m = _medidor.get()
    if m is not None:
        m["custo"] += custo
        m["chamadas"] += 1
        m["entrada"] += entrada
        m["saida"] += saida
        m["estimadas"] = m.get("estimadas", 0) + int(estimado)
    with transaction.atomic():
        e, _ = Estado.objects.select_for_update().get_or_create(chave=_chave())
        v = {**ZERO, **e.valor}
        v["custo"] = round(v["custo"] + custo, 6)
        v["chamadas"] += 1
        v["entrada"] += entrada
        v["saida"] += saida
        if estimado:
            v["estimadas"] += 1
            v["custo_estimado"] = round(v["custo_estimado"] + custo, 6)
        limite = teto()
        avisos = []
        if limite:
            perc = min(max(_numero("IA_AVISO_PERCENTUAL", 80), 1), 100)
            if v["custo"] >= limite and not v.get("aviso_teto"):
                avisos.append("teto")
                v["aviso_teto"] = v["aviso_perto"] = True
            elif v["custo"] >= limite * perc / 100 and not v.get("aviso_perto"):
                avisos.append("perto")
                v["aviso_perto"] = True
        e.valor = v
        e.save()
        pk = _aluno_atual.get()
        if pk:
            ea, nova = Estado.objects.select_for_update().get_or_create(chave=_chave_aluno(pk))
            if nova:
                _faxina_alunos()
            va = {**ZERO, **(ea.valor or {})}
            va["custo"] = round(va["custo"] + custo, 6)
            va["chamadas"] += 1
            if estimado:
                va["estimadas"] += 1
            ea.valor = va
            ea.save()
    for tipo in avisos:
        _avisar(tipo, v, limite)
    return v


def _avisar(tipo, v, limite):
    from django.core.mail import send_mail

    # Aviso interno da equipe: não vai para o canal de dados dos alunos (LEGAL_EMAIL).
    para = os.getenv("IA_AVISO_EMAIL") or AVISO_PADRAO
    gasto = f"US$ {v['custo']:.2f} de US$ {limite:.2f}"
    if tipo == "teto":
        assunto = "Vortte: a IA parou por hoje (teto de gasto atingido)"
        texto = (
            f"O gasto de hoje com a IA chegou no teto: {gasto}, em {v['chamadas']} chamadas.\n\n"
            "Novos treinos livres e folhas do método ficam bloqueados até a meia-noite (horário de Fortaleza). "
            "O aluno vê um aviso e os treinos prontos continuam disponíveis.\n\n"
            "Para liberar hoje, aumente IA_TETO_DIARIO_USD no .env do droplet e reinicie o app e o vortte-worker."
        )
    else:
        assunto = "Vortte: gasto com a IA perto do teto de hoje"
        texto = (
            f"O gasto de hoje com a IA está em {gasto}, em {v['chamadas']} chamadas.\n\n"
            "Quando chegar no teto, a geração para até a meia-noite (horário de Fortaleza)."
        )
    try:
        send_mail(assunto, texto, None, [para])
    except Exception:
        log.exception("Não deu para mandar o aviso de gasto da IA")
