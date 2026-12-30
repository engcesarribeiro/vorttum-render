"""Prova diagnóstica e teste de entrada de nível do método Vortte (fila do aluno, passo 2).

Regra do César (26/12, "Fecha assim"), no lugar da versão por âncoras: questão da ponta não
avalia tudo o que tem nos pré-requisitos, porque cada nó é um tipo de erro.

Diagnóstica inicial: 1 questão por nó da camada 1 do mapa do aluno (43 nós, cerca de 2 pomodoros),
cada uma feita para pegar o erro típico daquele nó, no tempo-alvo (certa depois do tempo conta
como errada). Acertou: o nó fica dominado. Errou: o nó entra na fila. Sem descida e sem âncoras.

Teste de entrada: antes de começar um nível das camadas 2 e 3, 2 questões por nó ainda não feito
do nível. Acertou as 2: dominado. O resto vira fila normal.

Revisão de quem a diagnóstica ou o teste de entrada deu como dominado: por nível (GrupoRevisao
em core/fila.py), 1 folha de 10 questões misturando os nós do nível, com calendário R1 a R4 do
nível. Errou um nó na revisão do nível: só ele sai do grupo e volta pela folha C.

Questões: as do nó com folha "D" (feitas para a diagnóstica) e, faltando, as de folha C.

Teste de nível: 2 questões T por nó, misturadas, sem duas do mesmo nó seguidas (achado V3 da auditoria de 30/12,
tarde). Refeito, não usa questão que o aluno já respondeu numa prova; sem questão nova, pede a versão seguinte da
folha T (achado V2).

O simulado (core/simulado.py) também é uma prova daqui (tipo "simulado"): abre, responde e corrige pelas
mesmas rotas, com as regras dele.
"""

import json

from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import HttpResponseBadRequest, JsonResponse
from django.utils import timezone

from . import fila
from .entrada import ler_json

POR_NO = dict(inicial=1, entrada=2, nivel=2)
MSG_ERRO_IA = "a IA não conseguiu preparar as questões agora. Tente de novo mais tarde"
META_NIVEL = 0.9


def nos_da_inicial(por_id, nos_mapa):
    return [i for i in nos_mapa if por_id[i]["camada"] == 1]


def nos_da_entrada(por_id, nos_mapa, nivel, estados):
    """Nós do nível que ainda não foram feitos (os outros já estão em andamento ou dominados)."""
    return [i for i in nos_mapa if por_id[i]["nivel"] == nivel and estados.get(i, "nao_feito") == "nao_feito"]


def nivel_precisa_entrada(por_id, nos_mapa, nivel):
    """Teste de entrada só nos níveis das camadas 2 e 3 (o núcleo já passou pela diagnóstica)."""
    return any(por_id[i]["nivel"] == nivel and (por_id[i]["camada"] or 0) >= 2 for i in nos_mapa)


def leitura(it, t):
    """Precisão e velocidade de uma questão respondida (César, 29/12): no_tempo, lento (acertou depois do
    tempo-alvo), erro_rapido (errou em menos da metade do tempo-alvo) ou erro_demorado. None se não respondeu."""
    if it.get("certo") is None:
        return None
    acertou = it.get("acertou", it["certo"])
    s = int(it.get("segundos") or 0)
    if acertou:
        return "no_tempo" if not t or s <= t else "lento"
    return "erro_rapido" if t and s < t / 2 else "erro_demorado"


def leituras_por_no(itens):
    """A leitura de cada nó da prova: no_tempo (todas no tempo), lento (acertou todas, alguma depois do tempo),
    erro_rapido (todos os erros rápidos) ou erro_demorado."""
    por_no = {}
    for it in itens:
        x = leitura(it, _tempo(it["no"]))
        if x:
            por_no.setdefault(it["no"], []).append(x)
    saida = {}
    for no, ls in por_no.items():
        if all(x == "no_tempo" for x in ls):
            saida[no] = "no_tempo"
        elif all(x in ("no_tempo", "lento") for x in ls):
            saida[no] = "lento"
        else:
            erros = [x for x in ls if x.startswith("erro")]
            saida[no] = "erro_rapido" if all(x == "erro_rapido" for x in erros) else "erro_demorado"
    return saida


def dominados_e_fila(itens, por_no):
    """Quem acertou todas as questões do nó fica dominado; o resto vai para a fila."""
    certas, total = {}, {}
    for it in itens:
        total[it["no"]] = total.get(it["no"], 0) + 1
        certas[it["no"]] = certas.get(it["no"], 0) + bool(it["certo"])
    ordem = list(dict.fromkeys(it["no"] for it in itens))
    dominados = [i for i in ordem if certas[i] == total[i] == por_no]
    return dominados, [i for i in ordem if i not in dominados]


# Provas que saem misturadas, sem duas questões do mesmo nó seguidas: o teste de nível (regra "2 questões por nó,
# misturadas") e o teste de entrada (achado V3 da auditoria de 30/12, tarde; César: "Aplico as 5").
MISTURA = ("nivel", "entrada")


def misturar(itens, semente):
    """Embaralha os itens da prova sem duas questões do mesmo nó seguidas, sempre que a conta permite (com 2 questões
    por nó e 2 nós ou mais, sempre permite). A cada posição sorteia um nó diferente do anterior entre os que ainda
    deixam o resto arrumável (nenhum nó com mais da metade do que sobra)."""
    import random

    rnd = random.Random(semente)
    por_no = {}
    for it in itens:
        por_no.setdefault(it["no"], []).append(it)
    for lista in por_no.values():
        rnd.shuffle(lista)

    def cabe(x, ultimo, resta):
        for i, lista in por_no.items():
            c = len(lista) - (i == x)
            if c > (resta // 2 if i == x else (resta + 1) // 2):
                return False
        return True

    saida, ultimo = [], None
    while len(saida) < len(itens):
        resta = len(itens) - len(saida) - 1
        com = sorted(i for i, lista in por_no.items() if lista)
        opcoes = [i for i in com if i != ultimo and cabe(i, ultimo, resta)] or [i for i in com if i != ultimo] or com
        ultimo = rnd.choice(opcoes)
        saida.append(por_no[ultimo].pop())
    return saida


# Com o banco ----------------------------------------------------------------------------


FOLHAS = dict(inicial=("D", "C"), entrada=("D", "C"), nivel=("T", "C"))


def _ja_vistas(base, aluno):
    """Tira da base as questões de que o aluno já viu o gabarito: numa folha ou revisão do Método (achado A3)
    ou num treino livre ou lista, que mostram a certa e a resolução na entrega (achado M9 da auditoria de 28/12:
    o treino livre reaproveita questões C que o teste de nível usava). As folhas D e T nunca vão para treino,
    então a prova sempre tem as questões delas."""
    from django.db.models import Q

    from .models import Posicao, RefacaoDuvida, Resposta, RespostaMetodo

    return (base.exclude(pk__in=RespostaMetodo.objects.filter(aluno=aluno, viu_gabarito=True).values("questao_id"))
            .exclude(pk__in=Resposta.objects.filter(tentativa__aluno=aluno).values("posicao__questao_id"))
            # treino livre ainda não entregue: o gabarito aparece quando ele entregar
            .exclude(pk__in=Posicao.objects.filter(lista__lote__treinolivre__aluno=aluno).values("questao_id"))
            # Banco de Dúvidas: a questão errada numa prova entra lá, e quem acerta ou vê a explicação ou a
            # resolução fica sabendo a resposta (rodada 2 da correção da auditoria; o teste de nível refeito
            # usava as mesmas 2 questões T de cada nó)
            .exclude(pk__in=RefacaoDuvida.objects.filter(duvida__aluno=aluno)
                     .filter(Q(acertou=True) | Q(viu_resolucao=True) | Q(auxilio__gt=0)).values("duvida__questao_id")))


def _ja_respondidas(base, aluno):
    """Teste de nível: tira também as questões que o aluno já respondeu numa prova, mesmo sem ver o gabarito (achado
    V2 da auditoria de 30/12, tarde). O teste refeito trazia de novo as mesmas 2 questões T dos nós que ele acertou, e
    o resultado diz quais nós ele errou: ele sabia que as outras respostas estavam certas. Sem questão nova, a prova
    pede a versão seguinte da folha T (_Faltam), com questões novas."""
    from .models import Diagnostica, RespostaMetodo

    feitas = {it.get("questao") for d in Diagnostica.objects.filter(aluno=aluno).exclude(situacao="andamento")
              for it in (d.itens or []) if it.get("questao") and it.get("certo") is not None}
    return base.exclude(pk__in=RespostaMetodo.objects.filter(aluno=aluno).values("questao_id")).exclude(pk__in=feitas)


def _questao(no, usadas, folhas=("D", "C"), aluno=None, tipo=None):
    """Uma questão do nó em circulação e ainda não usada nesta prova, pela ordem das folhas (ou None).
    Questão de que o aluno já viu o gabarito (numa folha C ou num treino livre) não entra na prova dele; no teste de
    nível, também a que ele já respondeu numa prova."""
    from .duvidas import _fora
    from .models import Questao

    base = Questao.objects.filter(no=no).exclude(pk__in=usadas).exclude(pk__in=_fora())
    if aluno is not None:
        base = _ja_vistas(base, aluno)
        if tipo == "nivel":
            base = _ja_respondidas(base, aluno)
    for folha in folhas:
        q = base.filter(folha=folha).order_by("?").first()
        if q:
            return q.pk
    return None


def _versao_para(no, tipo):
    """A versão da folha D ou T que a prova espera: a que está na fila ou gerando, ou, se todas as que
    existem estão prontas e não bastam para este aluno, a seguinte (questões novas)."""
    from django.db.models import Max

    from .models import FolhaGerada

    base = FolhaGerada.objects.filter(no=no, tipo=tipo, numero=0, etiqueta="", alvo="", aluno=None).exclude(situacao="erro")
    andando = base.exclude(situacao="pronta").order_by("versao").values_list("versao", flat=True).first()
    if andando is not None:
        return andando
    maior = base.aggregate(m=Max("versao"))["m"]
    return 0 if maior is None else maior + 1


def atual(aluno):
    from .models import Diagnostica

    return Diagnostica.objects.filter(aluno=aluno, situacao="andamento").first()


class _Faltam(Exception):
    def __init__(self, nos, folha):
        super().__init__()
        self.nos, self.folha = nos, folha


def iniciar(aluno, tipo="inicial", nivel=None):
    """Abre a diagnóstica inicial, o teste de entrada ou o teste de nível (só um aberto por vez).

    Se faltar questão de algum nó, põe a folha na fila da IA (core/folhas.py) e avisa: o aluno
    começa quando estiverem prontas."""
    if tipo == "simulado":
        from . import simulado

        return simulado.iniciar(aluno)
    try:
        return _iniciar(aluno, tipo, nivel)
    except _Faltam as e:
        from . import folhas

        # O toque em Começar refaz a folha com erro. Se a folha do nó já está pronta e mesmo assim faltam
        # questões (o aluno já viu as dela), pede a seguinte, com questões novas.
        with folhas.urgentes():  # o aluno tocou em Começar e espera na tela (achado Q17)
            novas = [folhas.garantir(i, e.folha, versao=_versao_para(i, e.folha), por=aluno, forcar=True) for i in e.nos]
        if any(f.situacao == "limite" for f in novas):
            raise ValueError("você chegou ao limite de folhas novas de hoje. A prova fica pronta a partir de amanhã")
        if any(f.situacao == "erro" for f in novas):
            raise ValueError(MSG_ERRO_IA)
        raise ValueError(f"as questões da prova ainda estão sendo preparadas ({len(e.nos)} nós)")


def _nivel(tipo, nivel):
    return int(nivel) if tipo in ("entrada", "nivel") else None


def _na_vez(aluno, tipo, nivel):
    """A prova é a que a sessão oferece agora (achado N3 da auditoria de 28/12, noite)? A diagnóstica inicial
    vale uma vez só; o teste de entrada e o de nível, só quando o pomodoro de nó novo pede aquele nível.
    Antes dava para refazer a diagnóstica e o teste de entrada à vontade, até de um nível do fim do mapa,
    e cada acerto (no chute também) virava nó dominado, até de nó travado."""
    from .models import Diagnostica

    if tipo == "inicial":
        if Diagnostica.objects.filter(aluno=aluno, tipo="inicial", situacao="concluida").exists():
            raise ValueError("a diagnóstica inicial já foi feita")
        return
    from .sessao import montar

    no = montar(aluno).get("no") or {}
    if no.get("tipo") != {"entrada": "teste_entrada", "nivel": "teste_nivel"}[tipo] or no.get("nivel") != nivel:
        raise ValueError("esse teste não é o da sua sessão agora")


def _nos_da_prova(aluno, tipo, nivel, checar_vez=False):
    """(mapa, nível, nós) da prova pedida, ou ValueError se ela não cabe agora. checar_vez: só a que a sessão
    oferece (o Começar); a tela que só mostra o preparo da prova da sessão não precisa conferir de novo."""
    from .models import NoAluno

    m = fila.mapa_do_aluno(aluno)
    if not m:
        raise ValueError("escolha o alvo antes")
    if tipo not in ("inicial", "entrada", "nivel"):
        raise ValueError("tipo de prova desconhecido")
    if checar_vez:
        _na_vez(aluno, tipo, _nivel(tipo, nivel))
    por_id = fila._por_id()
    if tipo == "entrada":
        nivel = int(nivel)
        if not nivel_precisa_entrada(por_id, m.nos, nivel):
            raise ValueError("esse nível não tem teste de entrada")
    elif tipo == "nivel":
        nivel = int(nivel)
        estados = dict(NoAluno.objects.filter(aluno=aluno).values_list("no", "situacao"))
        nos_nv = [i for i in m.nos if por_id[i]["nivel"] == nivel]
        if not nos_nv or any(estados.get(i) != "dominado" for i in nos_nv):
            raise ValueError("o nível ainda não está todo dominado")
    elif tipo == "inicial":
        nivel = None
    else:
        raise ValueError("tipo de prova desconhecido")
    if tipo == "inicial":
        nos = nos_da_inicial(por_id, m.nos)
    elif tipo == "nivel":
        nos = nos_nv
    else:
        estados = dict(NoAluno.objects.filter(aluno=aluno).values_list("no", "situacao"))
        nos = nos_da_entrada(por_id, m.nos, nivel, estados)
    return m, nivel, nos


@transaction.atomic
def _iniciar(aluno, tipo, nivel):
    from .models import Diagnostica, MapaAluno

    # Trava o mapa do aluno: dois toques em Começar ao mesmo tempo não abrem duas provas (achado B18).
    MapaAluno.objects.select_for_update().filter(aluno=aluno).first()
    if tipo not in POR_NO:
        raise ValueError("tipo de prova desconhecido")
    d = atual(aluno)
    if d:  # a prova aberta continua (antes de conferir a vez: com ela aberta, a sessão só pede para terminar)
        if d.tipo != tipo or d.nivel != _nivel(tipo, nivel):
            raise ValueError("termine a prova que está aberta")
        return d
    m, nivel, nos = _nos_da_prova(aluno, tipo, nivel, checar_vez=True)
    itens, usadas = [], []
    for i in nos:
        for _ in range(POR_NO[tipo]):
            q = _questao(i, usadas, FOLHAS[tipo], aluno, tipo)
            usadas += [q] if q else []
            itens.append(dict(no=i, questao=q, certo=None, segundos=None))
    faltam = sorted({it["no"] for it in itens if not it["questao"]})
    if faltam:
        raise _Faltam(faltam, FOLHAS[tipo][0])
    if tipo in MISTURA:
        itens = misturar(itens, f"{aluno.pk}:{tipo}:{nivel}:{Diagnostica.objects.filter(aluno=aluno, tipo=tipo).count()}")
    d = Diagnostica.objects.create(aluno=aluno, alvo=m.alvo, tipo=tipo, nivel=nivel, itens=itens)
    if not itens:
        _concluir(d)
        d.save()
    return d


def _faltam(aluno, tipo, nos):
    """Nós sem questões suficientes para a prova, com os mesmos filtros de _questao (sem sortear)."""
    from django.db.models import Count

    from .duvidas import _fora
    from .models import Questao

    base = _ja_vistas(Questao.objects.filter(no__in=nos, folha__in=FOLHAS[tipo]).exclude(pk__in=_fora()), aluno)
    if tipo == "nivel":
        base = _ja_respondidas(base, aluno)
    cont = dict(base.order_by().values("no").annotate(n=Count("pk")).values_list("no", "n"))
    return [i for i in nos if cont.get(i, 0) < POR_NO[tipo]]


def preparo(aluno, tipo="inicial", nivel=None):
    """Situação das questões da prova antes de ela abrir, lida do servidor (folhas na fila do worker),
    para a tela mostrar o andamento mesmo depois de o aluno fechar e abrir o app de novo. Só lê: não
    põe nada na fila nem gasta IA (quem pede é o "Começar", em iniciar).

    {total, prontos, preparando, paradas, pedida, teto}: nós da prova, nós com questão, nós com folha
    na fila ou gerando, nós sem questão e sem folha na fila (folha com erro ou nunca pedida), se já
    houve pedido de folha para algum nó da prova e se o aluno passou do teto do dia (a fila dele espera)."""
    from .models import FolhaGerada

    if atual(aluno):
        return None
    try:
        _, nivel, nos = _nos_da_prova(aluno, tipo, nivel)
    except ValueError:
        return None
    faltam = _faltam(aluno, tipo, nos)
    folhas = FolhaGerada.objects.filter(no__in=nos, tipo=FOLHAS[tipo][0], numero=0, etiqueta="", aluno=None)
    andando = set(folhas.filter(no__in=faltam, situacao__in=("pendente", "gerando")).values_list("no", flat=True))
    teto = False
    if andando:
        from .gasto import aluno_atingiu

        teto = bool(aluno_atingiu(aluno))
    return dict(total=len(nos), prontos=len(nos) - len(faltam), preparando=len(andando),
                paradas=len(faltam) - len(andando), pedida=folhas.exists(), teto=teto)


def pendentes(d):
    return [k for k, it in enumerate(d.itens) if it["certo"] is None]


def _tempo(no):
    return fila._por_id()[no]["tempo"] or 0


@transaction.atomic
def marcar_abertas(aluno, ids):
    """A tela abriu estas questões: as que são da prova aberta do aluno e ainda não têm hora ganham a hora de agora.
    Só a primeira abertura conta, para o tempo não recomeçar quando a questão é pedida de novo (achado A2).
    Devolve, por questão, os segundos desde a primeira abertura: a tela começa o relógio dali, e não do zero, ao
    tocar em "Continuar" (achado Q11 da auditoria de 30/12)."""
    from datetime import datetime

    from .models import Diagnostica

    d = Diagnostica.objects.select_for_update().filter(aluno=aluno, situacao="andamento").first()
    if not d or not ids:
        return {}
    agora, mudou, decorrido = timezone.now(), False, {}
    for it in d.itens:
        if it["questao"] in ids and it["certo"] is None:
            if not it.get("aberta_em"):
                it["aberta_em"], mudou = agora.isoformat(), True
            decorrido[it["questao"]] = max(0, int((agora - datetime.fromisoformat(it["aberta_em"])).total_seconds()))
    if mudou:
        d.save(update_fields=["itens"])
    return decorrido


@transaction.atomic
def responder(d, indice, certo, segundos, exigir_abertura=False, extra=None):
    """Grava a resposta do item. Certo só vale dentro do tempo-alvo do nó. O tempo é o maior entre o que o
    navegador diz e o que o servidor mediu desde que a questão foi aberta; questão nunca aberta não é aceita.
    extra: o que mais o item guarda (no simulado: alternativa marcada, etiqueta do erro e se ficou em branco)."""
    from datetime import datetime

    from .models import Diagnostica

    d = Diagnostica.objects.select_for_update().get(pk=d.pk)
    if d.situacao != "andamento":
        raise ValueError("a prova já terminou")
    it = d.itens[indice]
    if it["certo"] is not None:
        raise ValueError("questão já respondida")
    if it.get("aberta_em"):
        medido = (timezone.now() - datetime.fromisoformat(it["aberta_em"])).total_seconds()
        segundos = max(int(segundos or 0), int(medido))
    elif exigir_abertura:
        raise ValueError("abra a questão antes de responder")
    t = _tempo(it["no"])
    # no teste de nível e no simulado o tempo é o da prova inteira (soma dos tempos-alvo), conferido no fim
    it["certo"] = bool(certo) and (d.tipo in ("nivel", "simulado") or not t or int(segundos) <= t)
    it["acertou"] = bool(certo)  # a alternativa certa, mesmo fora do tempo (precisão e velocidade, 29/12)
    it["segundos"] = int(segundos)
    it.update(extra or {})
    if not pendentes(d):
        _concluir(d)
    d.save()
    return d


def _concluir_nivel(d):
    """Teste de nível: meta 90% e tempo total até a soma dos tempos-alvo. Reprovou: volta só aos nós
    que errou, pela folha C, e o teste é feito de novo depois."""
    from .models import MapaAluno

    total, certas = len(d.itens), sum(bool(it["certo"]) for it in d.itens)
    tempo = sum(int(it["segundos"] or 0) for it in d.itens)
    limite = sum(_tempo(it["no"]) for it in d.itens)
    import math

    bateu = certas >= math.ceil(META_NIVEL * total - 1e-9)
    passou = bateu and tempo <= limite
    errados = list(dict.fromkeys(it["no"] for it in d.itens if not it["certo"]))
    lentos = []
    if bateu and not passou:
        # Reprovado só pelo tempo (César, 29/12: "Entram as duas"): refazem a folha C só os nós que passaram
        # do tempo-alvo nas questões deles, com a folha de velocidade antes. Sem nó lento (o tempo estourou
        # espalhado), o nível inteiro, como antes.
        gasto, alvo = {}, {}
        for it in d.itens:
            gasto[it["no"]] = gasto.get(it["no"], 0) + int(it["segundos"] or 0)
            alvo[it["no"]] = alvo.get(it["no"], 0) + _tempo(it["no"])
        lentos = [i for i in dict.fromkeys(it["no"] for it in d.itens) if gasto[i] > alvo[i]]
    d.resultado = dict(passou=passou, certas=certas, total=total, tempo=tempo, limite=limite, errados=errados,
                       lentos=lentos)
    d.situacao, d.concluida_em = "concluida", timezone.now()
    # Selo (César, 29/12): nó que acertou as 2 questões dele no teste de nível fica comprovado (antes do refazer).
    fila.comprovar(d.aluno, [i for i in dict.fromkeys(it["no"] for it in d.itens)
                             if i not in errados and i not in lentos])
    if passou:
        m = MapaAluno.objects.select_for_update().get(aluno=d.aluno)
        m.niveis_fechados = sorted(set(m.niveis_fechados or []) | {d.nivel})
        m.save(update_fields=["niveis_fechados", "atualizado"])
    else:
        from .sessao import _refazer_c

        if bateu and lentos:
            for i in dict.fromkeys([*errados, *lentos]):
                _refazer_c(d.aluno, i)
            for i in lentos:
                fila.pedir_velocidade(d.aluno, i, motivo="lento_teste_nivel")
        else:
            for i in errados or list(dict.fromkeys(it["no"] for it in d.itens)):  # estourou o tempo espalhado: o nível inteiro
                _refazer_c(d.aluno, i)
    fila._registrar(d.aluno, "", "teste_nivel", nivel=d.nivel, passou=passou, errados=errados, lentos=lentos)


def _concluir(d):
    from .models import MapaAluno, NoAluno

    if d.tipo == "nivel":
        return _concluir_nivel(d)
    if d.tipo == "simulado":
        from . import simulado

        return simulado.concluir(d)

    dominados, na_fila = dominados_e_fila(d.itens, POR_NO[d.tipo])
    leituras = leituras_por_no(d.itens)
    # Acertou tudo do nó, mas fora do tempo (César, 29/12): quando chegar a vez dele, começa pela folha C, com a folha
    # de velocidade antes.
    lentos = [i for i in na_fila if leituras.get(i) == "lento" and len([it for it in d.itens if it["no"] == i]) == POR_NO[d.tipo]]
    grupos = fila.dominar_em_grupo(d.aluno, dominados, escalonar=d.tipo == "inicial")
    for i in lentos:
        fila.marcar_lento(d.aluno, i, motivo=f"lento_{d.tipo}")
    d.resultado = dict(dominados=dominados, fila=na_fila, lentos=lentos, leituras=leituras,
                       grupos=[dict(nivel=g.nivel, nos=g.nos) for g in grupos])
    d.situacao, d.concluida_em = "concluida", timezone.now()
    fila._registrar(d.aluno, "", f"diagnostica_{d.tipo}", nivel=d.nivel, dominados=len(dominados), fila=len(na_fila))
    if d.tipo == "inicial":
        m = fila.mapa_do_aluno(d.aluno)
        estados = dict(NoAluno.objects.filter(aluno=d.aluno).values_list("no", "situacao"))
        por_id = fila._por_id()
        inicio = next((por_id[i]["nivel"] for i in m.nos if estados.get(i) != "dominado"), None)
        d.resultado["nivel_inicio"] = inicio
        MapaAluno.objects.filter(aluno=d.aluno).update(nivel_inicio=inicio)


def resumo(d):
    if not d:
        return None
    saida = dict(id=d.pk, tipo=d.tipo, nivel=d.nivel, situacao=d.situacao,
                 respondidas=sum(it["certo"] is not None for it in d.itens), total=len(d.itens),
                 pendentes=[dict(indice=k, no=d.itens[k]["no"], questao=d.itens[k]["questao"], tempo=_tempo(d.itens[k]["no"]))
                            for k in pendentes(d)],
                 resultado=d.resultado or None)
    if d.tipo == "simulado":
        from . import simulado

        plano = (d.resultado or {}).get("plano") or {}
        saida.update(escopo=d.escopo, versao=d.versao, nome=plano.get("nome", "Simulado"), banca=plano.get("banca", ""),
                     certo_errado=bool(plano.get("certo_errado")), limite=plano.get("limite", 0),
                     usado=sum(int(it.get("segundos") or 0) for it in d.itens if it["certo"] is not None),
                     gabarito=simulado.gabarito(d))
        if d.situacao != "concluida":
            saida["resultado"] = None  # o plano fica no servidor; a nota só depois de entregar
    return saida


# Rotas ---------------------------------------------------------------------------------


@login_required
def rota(r):
    """GET: a prova aberta (ou a última). POST {acao: "iniciar", tipo, nivel} ou {indice, alternativa, segundos}."""
    from .models import Diagnostica

    if r.method == "GET":
        d = atual(r.user) or Diagnostica.objects.filter(aluno=r.user).first()
        return JsonResponse(dict(diagnostica=resumo(d)))
    if r.method != "POST":
        return HttpResponseBadRequest()
    try:
        corpo = ler_json(r.body or b"{}")
        if corpo.get("acao") == "iniciar":
            d = iniciar(r.user, corpo.get("tipo") or "inicial", corpo.get("nivel"))
        else:
            d = atual(r.user)
            if not d:
                raise ValueError("nenhuma prova aberta")
            k = int(corpo["indice"])
            if not 0 <= k < len(d.itens):
                raise ValueError("questão fora da prova")
            q = d.itens[k]["questao"]
            if not q:
                raise ValueError("questão ainda não gerada")
            from .models import Questao
            from .sessao import _alternativa

            from . import respostas_metodo

            questao = Questao.objects.get(pk=q)
            a = _alternativa(questao, corpo)
            extra = None
            if d.tipo == "simulado":
                extra = dict(marcada=a.ordem if a else None, branco=a is None,
                             etiqueta=(a.etiqueta or "") if a and not a.correta else "")
            with transaction.atomic():
                d = responder(d, k, bool(a and a.correta), int(corpo.get("segundos") or 0), exigir_abertura=True, extra=extra)
                # Registro para Desempenho, Dúvidas e Perfil; a prova inteira conta como uma entrega.
                # Sem gabarito na prova: a conversa com a IA não abre nessas questões.
                respostas_metodo.gravar(r.user, [dict(questao=questao, alternativa=a, segundos=corpo.get("segundos"))], "prova",
                                        respostas_metodo.rotulo_prova(d.tipo, d.nivel, d.escopo), f"prova-{d.pk}", viu_gabarito=False)
                if d.tipo == "simulado" and d.situacao == "concluida":
                    # O resultado do simulado mostra o gabarito e a resolução: a conversa com a IA abre nessas questões.
                    from .models import RespostaMetodo

                    RespostaMetodo.objects.filter(aluno=r.user, entrega=f"prova-{d.pk}").update(viu_gabarito=True)
    except (ValueError, KeyError, IndexError, TypeError, AttributeError) as e:
        return JsonResponse(dict(erro=str(e) or "pedido inválido"), status=400)
    return JsonResponse(dict(diagnostica=resumo(d)))


def exportar(aluno):
    from .models import Diagnostica

    return [dict(tipo=d.tipo, nivel=d.nivel, escopo=d.escopo, versao=d.versao, criada=d.criada.isoformat(),
                 situacao=d.situacao, itens=d.itens, resultado=d.resultado) for d in Diagnostica.objects.filter(aluno=aluno)]
