"""Fila do aluno no método Vortte, passo 1: mapa do aluno e estado de cada nó.

Mapa do aluno. O aluno escolhe um alvo: uma área (antes do edital; por enquanto só a bancária,
BNB, BASA, BBTS e Caixa) ou um concurso (um dos editais de core/mapa_alvos.json). Os nós dele
são a camada 1 inteira (entra em qualquer prova) mais os nós que os itens do edital pedem, com
todos os pré-requisitos até esgotar; área = união dos editais da área. A ordem é a do mapa mestre
(níveis Kumon, coluna sequencia), em que nenhum nível depende de um nível posterior. Trocar de
alvo refaz a lista e mantém o progresso, porque o estado do nó não depende do alvo.

Estado do nó (NoAluno). Não feito, em andamento (folha A, B ou C, uma por sessão; ou a RX do
próprio nó depois de falhar uma revisão), dominado ou travado. Dominou (passou na C ou pela prova
diagnóstica): entra na revisão, R1 a R4 nas sessões 1, 3, 7 e 21 depois do domínio, contadas a
partir da última revisão aprovada. Sessão = os 2 pomodoros terminados, sem olhar o dia.
RX (revisão extra da regra de falha) vem antes das R e vale pela R da sessão (no máximo 1 revisão
por nó por sessão); aprovada, ocupa o lugar da próxima R. Dominar de novo recomeça na R1.

Revisão por nível (GrupoRevisao). Quem a diagnóstica ou o teste de entrada deu como dominado não
ganha revisão por nó: o nível inteiro faz 1 folha de 10 questões, com calendário R1 a R4 do nível.
Errou um nó: só ele sai do grupo e volta pela folha C; dominando de novo, tem calendário próprio.

A regra de falha (P1, P2, desvio pela etiqueta, trava na 3ª), a montagem da sessão e a geração das
folhas são os próximos passos; aqui ficam o estado e as passagens básicas.
"""

import json
from functools import lru_cache
from pathlib import Path

from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import HttpResponseBadRequest, JsonResponse
from django.utils import timezone

from . import mapa as mapa_mestre
from .entrada import ler_json

ARQUIVO_ALVOS = Path(__file__).with_name("mapa_alvos.json")
FOLHAS = ("A", "B", "C")
REVISOES = (1, 3, 7, 21)  # sessões depois da sessão em que dominou, para R1, R2, R3, R4
NOMES_TIPO = dict(area="Área", concurso="Concurso")
NUCLEO = "nucleo"
TROCAS_DE_ALVO_POR_DIA = 10


# Alvos ---------------------------------------------------------------------------------


@lru_cache(maxsize=1)
def _alvos_brutos():
    if not ARQUIVO_ALVOS.exists():
        return dict(versao="", areas=[], concursos=[])
    return json.loads(ARQUIVO_ALVOS.read_text(encoding="utf-8"))


def _nome_concurso(c):
    return f"{c['orgao']} · {c['cargo']} ({c['banca']} {c['ano']})"


def _concursos():
    """Concursos da base (arquivo) e os editais pedidos que a equipe aprovou (core/editais_pedidos.py)."""
    from .editais_pedidos import alvos_aprovados

    return [*_alvos_brutos().get("concursos", []), *alvos_aprovados()]


def alvos():
    """Lista para o aluno escolher: áreas primeiro, depois os concursos da base."""
    d = dict(_alvos_brutos(), concursos=_concursos())
    saida = [dict(id=a["id"], tipo="area", nome=a["nome"], descricao=a.get("descricao", ""), editais=a["editais"])
             for a in d.get("areas", [])]
    saida += [dict(id=c["id"], tipo="concurso", nome=_nome_concurso(c), descricao=c.get("area", ""), editais=[c["id"]],
                   orgao=c["orgao"], cargo=c["cargo"], banca=c["banca"], ano=c["ano"])
              for c in d.get("concursos", [])]
    # Concurso sem edital na base (27/12): estuda pelo núcleo (camada 1 e o que vem antes) até ter o edital.
    saida.append(dict(id=NUCLEO, tipo="area", nome="Núcleo comum", editais=[],
                      descricao="o que cai em quase toda prova de nível médio, enquanto o seu edital não está na base"))
    return saida


def alvo(alvo_id):
    for a in alvos():
        if a["id"] == alvo_id:
            return a
    return None


def _por_id():
    return {n["id"]: n for n in mapa_mestre.mapa()["nos"]}


def nos_do_alvo(alvo_id):
    """Ids dos nós do alvo, na ordem de estudo. ValueError se o alvo não existe."""
    a = alvo(alvo_id)
    if not a:
        raise ValueError("alvo desconhecido")
    por_id = _por_id()
    concursos = {c["id"]: c for c in _concursos()}
    pedidos = {x for e in a["editais"] for x in concursos[e]["pedidos"] if x in por_id}
    pedidos |= {i for i, n in por_id.items() if n["camada"] == 1}
    fecho, pilha = set(), list(pedidos)
    while pilha:
        i = pilha.pop()
        if i in fecho:
            continue
        fecho.add(i)
        pilha += por_id[i]["pre"]
    return sorted(fecho, key=lambda i: (por_id[i]["nivel"] or 999, por_id[i]["sequencia"] or 9999, i))


# Mapa do aluno -------------------------------------------------------------------------


def mapa_do_aluno(aluno):
    from .models import MapaAluno

    return MapaAluno.objects.filter(aluno=aluno).first()


@transaction.atomic
def escolher_alvo(aluno, alvo_id):
    """Cria o mapa do aluno ou troca o alvo. O progresso dos nós fica."""
    from .models import MapaAluno

    a = alvo(alvo_id)
    if not a:
        raise ValueError("alvo desconhecido")
    nos = nos_do_alvo(alvo_id)
    m = MapaAluno.objects.select_for_update().filter(aluno=aluno).first()
    if m is None:
        m = MapaAluno(aluno=aluno)
    elif m.alvo != alvo_id:
        # guarda os 50 últimos (achado N18: crescia sem fim)
        m.alvos_anteriores = [*m.alvos_anteriores, dict(alvo=m.alvo, nome=m.alvo_nome, ate=timezone.now().isoformat())][-50:]
    m.alvo, m.alvo_tipo, m.alvo_nome = alvo_id, a["tipo"], a["nome"]
    m.versao_mapa = mapa_mestre.mapa()["versao"][:300]
    m.nos = nos
    m.save()
    return m


@transaction.atomic
def acompanhar_mapa_mestre(aluno):
    """A lista de nós do aluno segue o mapa mestre e o edital do alvo (achado Q5 da auditoria de 30/12): quando o mapa
    muda (pré-requisito novo, camada, edital), a lista era a do dia em que ele escolheu o alvo, e um nó cujo
    pré-requisito novo ficou fora dela nunca vinha. O progresso é por nó e fica."""
    from .models import MapaAluno

    m = MapaAluno.objects.select_for_update().filter(aluno=aluno).first()
    if not m:
        return None
    try:
        nos = nos_do_alvo(m.alvo)
    except ValueError:  # alvo que deixou de existir: fica a lista que ele tinha
        return m
    if nos != list(m.nos or []):
        m.nos, m.versao_mapa = nos, mapa_mestre.mapa()["versao"][:300]
        m.save(update_fields=["nos", "versao_mapa"])
    return m


def sessao_atual(aluno):
    """Número da sessão em curso (a próxima a terminar)."""
    m = mapa_do_aluno(aluno)
    return (m.sessoes if m else 0) + 1


NO_LONGO = 90  # nó longo: tempo-alvo de 90 s ou mais (decisão do César, 25/12); revisão com 5 questões, o curto com 10

MSG_SESSAO_VAZIA = "Entregue pelo menos uma folha, revisão ou questão de teste deste ciclo antes de contar a sessão."


def entregou_na_sessao(aluno):
    """Houve alguma resposta no método desde o fim da sessão anterior (ou da diagnóstica inicial)?"""
    from .models import Diagnostica, MovimentoNo, RespostaMetodo

    marcos = [x for x in (
        MovimentoNo.objects.filter(aluno=aluno, tipo="sessao").order_by("-em").values_list("em", flat=True).first(),
        Diagnostica.objects.filter(aluno=aluno, tipo="inicial", situacao="concluida")
        .order_by("-concluida_em").values_list("concluida_em", flat=True).first(),
    ) if x]
    respostas = RespostaMetodo.objects.filter(aluno=aluno)
    if marcos:
        respostas = respostas.filter(criada__gt=max(marcos))
    return respostas.exists()


@transaction.atomic
def concluir_sessao(aluno):
    """O aluno terminou os 2 pomodoros: a sessão conta. A rota (core/sessao.py) só chama com
    alguma entrega na sessão ou sem nada para entregar (achado B10)."""
    from .models import MapaAluno

    m = MapaAluno.objects.select_for_update().get(aluno=aluno)
    m.sessoes += 1
    m.save(update_fields=["sessoes", "atualizado"])
    _registrar(aluno, "", "sessao", sessao=m.sessoes)
    return m.sessoes


# Estado de cada nó ---------------------------------------------------------------------


def _registrar(aluno, no, tipo, folha="", sessao=None, **detalhe):
    from .models import MovimentoNo

    MovimentoNo.objects.create(aluno=aluno, no=no, tipo=tipo, folha=folha,
                               sessao=sessao if sessao is not None else sessao_atual(aluno), detalhe=detalhe)


def _no(aluno, no):
    from .models import NoAluno

    if no not in _por_id():
        raise ValueError("nó desconhecido")
    obj, _ = NoAluno.objects.select_for_update().get_or_create(aluno=aluno, no=no)
    return obj


@transaction.atomic
def iniciar(aluno, no):
    """Começa o nó pela folha A (o exemplo resolvido abre a folha A)."""
    n = _no(aluno, no)
    if n.situacao != "nao_feito":
        raise ValueError("o nó já foi começado")
    n.situacao, n.folha, n.falhas, n.iniciado_em = "andamento", "A", 0, timezone.now()
    n.passos = []
    n.save()
    _registrar(aluno, no, "iniciou", "A")
    return n


@transaction.atomic
def passar_folha(aluno, no):
    """Passou na folha atual: A vai para B, B para C; passar na C (ou na RX do próprio nó) domina."""
    n = _no(aluno, no)
    if n.situacao != "andamento":
        raise ValueError("o nó não está em andamento")
    feita = n.folha
    _registrar(aluno, no, "passou", feita, falhas=n.falhas)
    if feita in ("C", "RX"):
        if feita == "RX":
            n.rx_feitas += 1
        return _dominar(aluno, n, diagnostica=False)
    n.folha, n.falhas, n.passos, n.rx_ja = FOLHAS[FOLHAS.index(feita) + 1], 0, [], []
    n.save()
    return n


VELOCIDADE = dict(tipo="V", folha="B")  # folha de velocidade: 10 questões da folha B, no tempo da B (0,75 t)


@transaction.atomic
def marcar_lento(aluno, no, motivo="lento_inicial"):
    """Acertou o nó na diagnóstica ou no teste de entrada, mas fora do tempo (César, 29/12). O nó segue não feito,
    na ordem do mapa, com a folha de velocidade guardada nos passos; quando chegar a vez dele, começa pela folha C
    (comecar_pela_velocidade), pulando A e B."""
    n = _no(aluno, no)
    if n.situacao != "nao_feito":
        return n
    n.passos = [dict(VELOCIDADE, no=no, motivo=motivo)]
    n.save()
    _registrar(aluno, no, "lento_na_prova", motivo=motivo)
    return n


def marcado_lento(n):
    return bool(n and n.situacao == "nao_feito" and any(p.get("tipo") == "V" for p in (n.passos or [])))


@transaction.atomic
def comecar_pela_velocidade(aluno, no):
    """Chegou a vez do nó marcado como lento: entra na folha C, com a folha de velocidade antes (no pomodoro
    de revisão, como o desvio da 2ª falha)."""
    n = _no(aluno, no)
    if not marcado_lento(n):
        return n
    n.situacao, n.folha, n.falhas, n.iniciado_em = "andamento", "C", 0, timezone.now()
    n.save()
    _registrar(aluno, no, "comecou_pela_velocidade", "C")
    return n


@transaction.atomic
def pedir_velocidade(aluno, no, motivo="lento_teste_nivel"):
    """Põe a folha de velocidade antes da próxima folha do nó em andamento (teste de nível reprovado só pelo tempo)."""
    n = _no(aluno, no)
    if n.situacao != "andamento":
        return n
    if not any(p.get("tipo") == "V" for p in n.passos):
        n.passos = [dict(VELOCIDADE, no=no, motivo=motivo), *n.passos]
        n.save()
        _registrar(aluno, no, "pediu_velocidade", n.folha, motivo=motivo)
    return n


@transaction.atomic
def dominar_pela_diagnostica(aluno, no):
    """A prova diagnóstica mostrou que o aluno já domina o nó: passa direto, mas entra na revisão."""
    n = _no(aluno, no)
    if n.situacao == "dominado":
        return n
    return _dominar(aluno, n, diagnostica=True)


def _liberar_quem_espera(aluno, no):
    """Quem esperava este nó de baixo refazer a folha C (regra de falha) segue em frente."""
    from .models import NoAluno

    for m in NoAluno.objects.select_for_update().filter(aluno=aluno, situacao__in=["andamento", "travado"]).exclude(no=no):
        if not m.passos:
            continue
        resto = [p for p in m.passos if not (p.get("tipo") == "espera" and p.get("no") == no)]
        if resto != m.passos:
            m.passos = resto
            m.save()
            andar_de_cima(aluno, m)


def versao_da_folha(n, falhas=None):
    """Versão da folha A, B ou C do nó: 0 original, 1 P1, 2 P2. Na volta para a folha C (teste de nível ou RX
    reprovados, revisão do nível errada, desvio herdado), cada volta usa versões novas, com questões que o aluno
    ainda não viu: 3, 4 e 5 na 1ª volta, 6, 7 e 8 na 2ª (achado Q9 da auditoria de 30/12, César: "Pode seguir")."""
    f = n.falhas if falhas is None else falhas
    return f + (3 * n.voltas_c if n.folha == "C" else 0)


def andar_de_cima(aluno, m):
    """O nó de cima segue a regra de falha depois que um passo dele saiu (achado Q1 da auditoria de 30/12): pede a
    RX seguinte, um por sessão; travado sem passos e sem ajuda volta com a P3. Antes, liberar a espera só tirava o
    passo, e o nó ficava preso para sempre com uma RX que ninguém pedia."""
    from .sessao import _pedir_proxima_rx, _voltar_com_p3

    if m.situacao == "travado" and not m.passos and not m.ajuda:
        _voltar_com_p3(aluno, m)
    else:
        _pedir_proxima_rx(aluno, m)


def saiu_do_dominio(aluno, no):
    """O nó saiu do domínio por uma regra que não é a RX pedida (revisão do nível errada, teste de nível reprovado,
    desvio herdado): quem esperava a RX dele passa a esperar ele refazer a folha C, como na RX reprovada, e anda
    quando ele dominar de novo (achado Q2 da auditoria de 30/12: a RX pendente sumia e o nó de cima ficava preso)."""
    from .models import NoAluno

    rx = dict(tipo="RX", no=no)
    for m in NoAluno.objects.select_for_update().filter(aluno=aluno, situacao__in=["andamento", "travado"]).exclude(no=no):
        if m.passos and rx in m.passos:
            m.passos = [dict(tipo="espera", no=no) if p == rx else p for p in m.passos]
            m.save()


ORDEM_SELO = ("", "diagnostica", "comprovado", "fixado")


def subir_selo(n, selo):
    """Selo do nó dominado (César, 29/12): só sobe. Na diagnóstica (acertou na diagnóstica ou no teste de entrada),
    comprovado (folha C, RX, revisão do próprio nó, teste de nível, simulado ou R2 do nível) e fixado (R4).
    Não salva: quem chama salva. Nó fora do domínio não tem selo."""
    if n.situacao == "dominado" and ORDEM_SELO.index(selo) > ORDEM_SELO.index(n.evidencia or ""):
        n.evidencia = selo
    return n


SELO_FIXADO_NA = 4  # R4 (César, 29/12: "Os 4", com as sugestões do plano)
SELO_GRUPO_COMPROVA_NA = 2  # R2 do nível


def _dominar(aluno, n, diagnostica):
    sessao = sessao_atual(aluno)
    n.situacao, n.folha, n.falhas = "dominado", "", 0
    n.pela_diagnostica = diagnostica
    n.dominado_sessao, n.revisoes, n.revisao_sessao = sessao, 0, sessao + REVISOES[0]
    n.rx_pendente, n.rx_pedida_por, n.grupo = False, "", None
    n.passos, n.rx_ja, n.ajuda = [], [], False
    n.travado_sessao, n.dominado_em = None, timezone.now()
    n.evidencia = "diagnostica" if diagnostica else "comprovado"
    n.save()
    _liberar_quem_espera(aluno, n.no)
    _registrar(aluno, n.no, "dominou", sessao=sessao, diagnostica=diagnostica)
    return n


@transaction.atomic
def travar(aluno, no):
    """3ª falha na mesma folha: o nó trava (lista de travados, separada da revisão)."""
    n = _no(aluno, no)
    if n.situacao != "andamento":
        raise ValueError("só trava nó em andamento")
    n.situacao, n.travado_sessao = "travado", sessao_atual(aluno)
    n.save()
    _registrar(aluno, no, "travou", n.folha, falhas=n.falhas)
    return n


@transaction.atomic
def destravar(aluno, no):
    """Volta o nó travado para a folha em que travou, com as falhas zeradas (a P3 sob medida é outro passo)."""
    n = _no(aluno, no)
    if n.situacao != "travado":
        raise ValueError("o nó não está travado")
    n.situacao, n.falhas, n.travado_sessao = "andamento", 0, None
    n.save()
    _registrar(aluno, no, "destravou", n.folha)
    return n


@transaction.atomic
def pedir_rx(aluno, no, pedida_por=""):
    """A regra de falha pediu uma revisão extra deste nó (erro herdado ou espalhado no nó de cima)."""
    n = _no(aluno, no)
    if n.situacao != "dominado":
        raise ValueError("RX só para nó dominado")
    if not n.rx_pendente:
        n.rx_pendente, n.rx_pedida_por = True, pedida_por
        n.save()
        _registrar(aluno, no, "pediu_rx", numero=n.rx_feitas + 1, pedida_por=pedida_por)
    return n


def proxima_revisao(n):
    """(nome, sessão em que cai) da próxima revisão do nó dominado, ou None.

    RX pendente vem antes e vale pela R da sessão: no máximo uma revisão por nó por sessão.
    """
    if n.situacao != "dominado":
        return None
    if n.rx_pendente:
        return (f"RX{n.rx_feitas + 1}", None)
    if n.grupo_id:
        return None  # a revisão é a do nível (GrupoRevisao)
    if n.revisoes >= len(REVISOES) or n.revisao_sessao is None:
        return None
    return (f"R{n.revisoes + 1}", n.revisao_sessao)


@transaction.atomic
def registrar_revisao(aluno, no, aprovado):
    """Resultado da revisão do nó nesta sessão (a RX, se houver, senão a próxima R).

    Aprovada: conta como a próxima R (a RX ocupa o lugar dela) e o calendário segue a partir
    desta sessão: se a R2 estava marcada e passou numa RX, a próxima é a R3, 4 sessões depois.
    R reprovada: o nó perde o selo de dominado e vai para a RX do próprio nó (o desvio pela
    etiqueta antes dela é outro passo); passou, volta a dominado e recomeça da R1.
    RX pedida por um nó de cima reprovada: o nó refaz a folha C (regra de falha), e ao dominar
    de novo recomeça da R1.
    """
    n = _no(aluno, no)
    prox = proxima_revisao(n)
    if not prox:
        raise ValueError("o nó não tem revisão pendente")
    nome, sessao = prox[0], sessao_atual(aluno)
    n.revisado_sessao = sessao  # no máximo 1 revisão por nó por sessão (achado N13)
    _registrar(aluno, no, "revisao_ok" if aprovado else "revisao_falhou", revisao=nome, pedida_por=n.rx_pedida_por)
    rx = nome.startswith("RX")
    if rx:
        n.rx_pendente, n.rx_feitas, n.rx_pedida_por = False, n.rx_feitas + 1, ""
    if n.grupo_id:  # RX de nó da revisão por nível: o nó sai do grupo e segue com calendário próprio
        g = _grupo(aluno, n.grupo_id)
        n.revisoes = g.revisoes
        g.nos = [x for x in g.nos if x != n.no]
        g.save()
        n.grupo = None
    if aprovado:
        n.revisoes, n.revisao_sessao = _seguir_calendario(n.revisoes, sessao)
        subir_selo(n, "fixado" if n.revisoes >= SELO_FIXADO_NA else "comprovado")
    else:
        n.situacao, n.falhas = "andamento", 0
        n.folha = "C" if rx else "RX"
        if rx:
            n.voltas_c += 1  # volta para a C com versão nova (Q9)
        n.revisoes, n.revisao_sessao, n.dominado_sessao, n.dominado_em = 0, None, None, None
    n.save()
    return n


def _seguir_calendario(feitas, sessao):
    """(revisões feitas, sessão da próxima) depois de aprovar a próxima R, contando a partir desta sessão."""
    k = feitas
    proxima = sessao + REVISOES[k + 1] - REVISOES[k] if k + 1 < len(REVISOES) else None
    return min(k + 1, len(REVISOES)), proxima


# Revisão por nível (dominados pela diagnóstica ou pelo teste de entrada) ---------------


def _grupo(aluno, pk):
    from .models import GrupoRevisao

    return GrupoRevisao.objects.select_for_update().get(aluno=aluno, pk=pk)


@transaction.atomic
def dominar_em_grupo(aluno, nos, escalonar=True):
    """Domina os nós (diagnóstica ou teste de entrada) e junta por nível numa revisão do nível.

    Cada nível ganha o próprio calendário. Com escalonar, a R1 dos níveis cai em sessões
    seguidas (o 1º nível na próxima sessão, o 2º na outra...), para não juntar tudo num dia.
    """
    from .models import GrupoRevisao

    por_id, sessao = _por_id(), sessao_atual(aluno)
    niveis = {}
    for i in nos:
        n = _no(aluno, i)
        if n.situacao != "nao_feito":  # nó começado segue pelas folhas (achado N3: travado não vira dominado)
            continue
        niveis.setdefault(por_id[i]["nivel"] or 0, []).append(n)
    grupos = []
    for j, nivel in enumerate(sorted(niveis)):
        g = GrupoRevisao.objects.create(aluno=aluno, nivel=nivel, nos=[n.no for n in niveis[nivel]],
                                        revisao_sessao=sessao + REVISOES[0] + (j if escalonar else 0))
        for n in niveis[nivel]:
            _dominar(aluno, n, diagnostica=True)
            n.grupo, n.revisao_sessao = g, None
            n.save()
        grupos.append(g)
    return grupos


def proxima_revisao_grupo(g):
    if not g.nos or g.revisoes >= len(REVISOES) or g.revisao_sessao is None:
        return None
    return (f"R{g.revisoes + 1}", g.revisao_sessao)


@transaction.atomic
def registrar_revisao_grupo(aluno, grupo_id, errados=()):
    """Resultado da folha de revisão do nível. Os nós errados saem do grupo e voltam pela folha C;
    o resto segue o calendário do nível. Nó com RX pendente não está nesta folha."""
    g = _grupo(aluno, grupo_id)
    prox = proxima_revisao_grupo(g)
    if not prox:
        raise ValueError("o nível não tem revisão pendente")
    errados = [i for i in errados if i in g.nos]
    sessao = sessao_atual(aluno)
    from .models import NoAluno

    NoAluno.objects.filter(aluno=aluno, no__in=g.nos).update(revisado_sessao=sessao)  # achado N13
    _registrar(aluno, "", "revisao_nivel", revisao=prox[0], nivel=g.nivel, nos=g.nos, errados=errados)
    for i in errados:
        n = _no(aluno, i)
        if n.situacao != "dominado" or n.grupo_id != g.pk:  # já saiu por outra regra (achado Q6): não mexe
            continue
        n.situacao, n.folha, n.falhas, n.grupo = "andamento", "C", 0, None
        n.revisoes, n.revisao_sessao, n.dominado_sessao, n.dominado_em = 0, None, None, None
        n.rx_pendente, n.rx_pedida_por, n.passos, n.rx_ja = False, "", [], []
        n.voltas_c += 1
        n.save()
        saiu_do_dominio(aluno, i)
        _registrar(aluno, i, "saiu_da_revisao_do_nivel", "C", nivel=g.nivel, revisao=prox[0])
    g.nos = [i for i in g.nos if i not in errados]
    if g.nos:
        g.revisoes, g.revisao_sessao = _seguir_calendario(g.revisoes, sessao)
        selo = "fixado" if g.revisoes >= SELO_FIXADO_NA else "comprovado" if g.revisoes >= SELO_GRUPO_COMPROVA_NA else ""
        if selo:
            for n in NoAluno.objects.filter(aluno=aluno, no__in=g.nos, situacao="dominado"):
                if subir_selo(n, selo).evidencia == selo:
                    n.save(update_fields=["evidencia", "atualizado"])
    g.save()
    return g


def comprovar(aluno, nos):
    """Acertou as questões do nó numa prova nova e misturada (teste de nível ou simulado): o selo
    "na diagnóstica" vira "comprovado"."""
    from .models import NoAluno

    for n in NoAluno.objects.filter(aluno=aluno, no__in=list(nos), situacao="dominado", evidencia="diagnostica"):
        n.evidencia = "comprovado"
        n.save(update_fields=["evidencia", "atualizado"])


def revisoes_devidas(aluno, sessao=None):
    """Revisões que já caíram, uma por nó: RX primeiro, depois as R da mais atrasada para a mais
    recente e, no empate, a rodada mais baixa (a R1 é a mais frágil).

    Quantas cabem no pomodoro de revisão (o resto abre a sessão seguinte) fica na montagem da sessão.
    """
    from .models import NoAluno

    sessao = sessao or sessao_atual(aluno)
    devidas = []
    for n in NoAluno.objects.filter(aluno=aluno, situacao="dominado"):
        if n.revisado_sessao == sessao:
            continue  # já foi revisado nesta sessão: a RX pedida depois fica para a seguinte (achado N13)
        prox = proxima_revisao(n)
        if prox and (prox[1] is None or prox[1] <= sessao):
            atraso = 0 if prox[1] is None else sessao - prox[1]
            devidas.append(dict(no=n.no, revisao=prox[0], sessao=prox[1] or sessao, atraso=atraso))
    from .models import GrupoRevisao

    for g in GrupoRevisao.objects.filter(aluno=aluno):
        prox = proxima_revisao_grupo(g)
        if prox and prox[1] <= sessao:
            devidas.append(dict(no=None, grupo=g.pk, nivel=g.nivel, nos=g.nos, revisao=prox[0], sessao=prox[1],
                                atraso=sessao - prox[1]))
    rx = lambda d: d["revisao"].startswith("RX")
    return sorted(devidas, key=lambda d: (not rx(d), -d["atraso"], 0 if rx(d) else int(d["revisao"][1:]),
                                          d["no"] or f"nivel-{d.get('nivel', 0):03d}"))


def estado(aluno):
    """Mapa do aluno com o estado de cada nó, para a tela e para os próximos passos."""
    from .models import NoAluno

    m = mapa_do_aluno(aluno)
    if not m:
        return dict(alvo=None)
    por_id = _por_id()
    estados = {n.no: n for n in NoAluno.objects.filter(aluno=aluno)}
    sessao = m.sessoes + 1
    itens, contagem = [], dict(nao_feito=0, andamento=0, dominado=0, travado=0)
    selos = dict(diagnostica=0, comprovado=0, fixado=0)
    for i in m.nos:
        x = por_id.get(i)
        if not x:
            continue  # o nó saiu do mapa mestre numa versão nova
        n = estados.get(i)
        sit = n.situacao if n else "nao_feito"
        contagem[sit] += 1
        prox = proxima_revisao(n) if n else None
        itens.append(dict(
            id=i, nome=x["nome"], ramo=x["ramo"], nivel=x["nivel"], nivel_nome=x["nivel_nome"], camada=x["camada"],
            ancora=x["ancora"], tempo=x["tempo"], situacao=sit, folha=n.folha if n else "",
            falhas=n.falhas if n else 0, pela_diagnostica=bool(n and n.pela_diagnostica),
            revisao=dict(nome=prox[0], sessao=prox[1]) if prox else None,
            revisao_do_nivel=bool(n and n.grupo_id), selo=(n.evidencia if n else "") or "",
        ))
        if sit == "dominado":
            selos[(n.evidencia if n else "") or "diagnostica"] += 1
    nivel_atual = next((it["nivel"] for it in itens if it["situacao"] != "dominado"), None)
    return dict(
        alvo=dict(id=m.alvo, tipo=m.alvo_tipo, tipo_nome=NOMES_TIPO.get(m.alvo_tipo, ""), nome=m.alvo_nome),
        versao_mapa=m.versao_mapa, nivel_inicio=m.nivel_inicio, sessao=sessao, sessoes=m.sessoes, contagem=contagem, total=len(itens),
        selos=selos,
        nivel_atual=nivel_atual, nos=itens, revisoes_devidas=revisoes_devidas(aluno, sessao),
    )


def resumo_aluno(aluno):
    """Para o Início e o Perfil: o alvo do método e quantos nós já estão dominados."""
    from .models import NoAluno

    m = mapa_do_aluno(aluno)
    if not m:
        return None
    nos = [i for i in m.nos if i in _por_id()]
    selos = dict(diagnostica=0, comprovado=0, fixado=0)
    for e in NoAluno.objects.filter(aluno=aluno, no__in=nos, situacao="dominado").values_list("evidencia", flat=True):
        selos[e or "diagnostica"] += 1
    # Ciclos dos últimos 7 dias, para a comemoração do ciclo feito (auditoria de UX de 30/12, U24). Conta ciclos, nunca
    # dias seguidos (regra do César: contar por ciclo).
    from datetime import timedelta

    from django.utils import timezone

    from .models import MovimentoNo

    semana = MovimentoNo.objects.filter(aluno=aluno, tipo="sessao", em__gte=timezone.now() - timedelta(days=7)).count()
    return dict(alvo=m.alvo, alvo_nome=m.alvo_nome, alvo_tipo=NOMES_TIPO.get(m.alvo_tipo, ""), dominados=sum(selos.values()),
                selos=selos, total=len(nos), sessoes=m.sessoes, ciclos_7dias=semana)


def exportar(aluno):
    """Para o "Baixar meus dados" (LGPD)."""
    from . import diagnostica, respostas_metodo
    from .models import MovimentoNo, NoAluno

    from .models import FolhaGerada, GrupoRevisao

    m = mapa_do_aluno(aluno)
    iso = lambda d: d.isoformat() if d else None  # noqa: E731
    # Achado Q26 da auditoria de 30/12: o arquivo deixava de fora a revisão por nível, os níveis fechados, a lista de
    # nós do mapa, parte do estado de cada nó e a P3 sob medida.
    return dict(
        alvo=dict(alvo=m.alvo, nome=m.alvo_nome, sessoes=m.sessoes, nivel_inicio=m.nivel_inicio,
                  anteriores=m.alvos_anteriores, niveis_fechados=m.niveis_fechados, nos_do_mapa=m.nos) if m else None,
        nos=[dict(no=n.no, situacao=n.situacao, folha=n.folha, falhas=n.falhas, pela_diagnostica=n.pela_diagnostica,
                  dominado_sessao=n.dominado_sessao, revisoes=n.revisoes, proxima_revisao_sessao=n.revisao_sessao,
                  rx_feitas=n.rx_feitas, rx_pendente=n.rx_pendente, rx_pedida_por=n.rx_pedida_por, desvios=n.passos,
                  ajuda=n.ajuda, travado_sessao=n.travado_sessao, revisado_sessao=n.revisado_sessao,
                  nivel_da_revisao=n.grupo.nivel if n.grupo_id else None, selo=n.evidencia,
                  comecou_em=iso(n.iniciado_em), dominou_em=iso(n.dominado_em))
             for n in NoAluno.objects.filter(aluno=aluno).select_related("grupo")],
        revisoes_por_nivel=[dict(nivel=g.nivel, nos=g.nos, revisoes=g.revisoes, proxima_revisao_sessao=g.revisao_sessao)
                            for g in GrupoRevisao.objects.filter(aluno=aluno)],
        folhas_sob_medida=[dict(no=f.no, folha=f.contexto.get("folha"), seus_erros=f.contexto.get("erros"),
                                criada=f.criada.isoformat())
                           for f in FolhaGerada.objects.filter(aluno=aluno, tipo="P3")],
        historico=[dict(no=x.no, tipo=x.tipo, folha=x.folha, sessao=x.sessao, em=x.em.isoformat())
                   for x in MovimentoNo.objects.filter(aluno=aluno)],
        diagnosticas=diagnostica.exportar(aluno),
        respostas=respostas_metodo.exportar(aluno),
    )


# Rotas ---------------------------------------------------------------------------------


def _atualizar_cadastro(aluno):
    """Trocou o alvo na tela Hoje: o concurso e o cargo do cadastro acompanham (o Início e o Perfil mostram).
    Área (antes do edital): fica o concurso e o cargo que o aluno escreveu."""
    from .models import Pedido

    m, p = mapa_do_aluno(aluno), Pedido.objects.filter(aluno=aluno).last()
    if not m or not p or p.perfil.get("alvo") == m.alvo:
        return
    a = alvo(m.alvo) or {}
    perfil = {**p.perfil, "alvo": m.alvo, "edital": a.get("tipo") == "concurso"}
    if a.get("tipo") == "concurso":
        perfil.update(prova=a["orgao"], cargo=a["cargo"])
    for k in ("tema", "entrada"):
        perfil.pop(k, None)
    Pedido.objects.create(aluno=aluno, perfil=perfil)


@login_required
def rota_alvos(r):
    if r.method != "GET":
        return HttpResponseBadRequest()
    return JsonResponse(dict(versao=_alvos_brutos().get("versao", ""), alvos=alvos()))


@login_required
def rota_mapa(r):
    """GET: mapa do aluno com o estado dos nós. POST {alvo}: escolhe ou troca o alvo."""
    if r.method == "POST":
        from datetime import timedelta

        from .limites import contar, estourou

        if estourou("troca-alvo", r.user.pk, TROCAS_DE_ALVO_POR_DIA, timedelta(days=1)):
            return JsonResponse(dict(erro="Você já trocou o alvo muitas vezes hoje. Tente de novo amanhã."), status=429)
        try:
            corpo = ler_json(r.body or b"{}")
            if str(corpo.get("alvo") or "") != getattr(mapa_do_aluno(r.user), "alvo", None):
                contar("troca-alvo", r.user.pk, timedelta(days=1))  # achado N18
            escolher_alvo(r.user, str(corpo.get("alvo") or ""))
            _atualizar_cadastro(r.user)
        except (ValueError, AttributeError):
            return JsonResponse(dict(erro="Escolha um alvo da lista."), status=400)
    elif r.method != "GET":
        return HttpResponseBadRequest()
    return JsonResponse(estado(r.user))
