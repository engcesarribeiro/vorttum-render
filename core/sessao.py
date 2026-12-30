"""Sessão (um ciclo de 2 pomodoros, sem data) e correção com a regra de falha (fila do aluno, passos 3 e 4). Regras do César, 26/12.

Sessão = 2 pomodoros de 25 min, contada quando o aluno termina os dois, sem olhar o dia.
Abre pelo pomodoro de revisão e depois vem o de nó novo.

Pomodoro de revisão: no máximo 25 min (o que não cabe abre a sessão seguinte), sempre com pelo
menos uma folha. Primeiro os desvios que destravam um nó (mini-folha M, folha V e RX pedida pela
regra de falha), depois a RX do próprio nó que falhou numa revisão, depois as R da mais atrasada
para a mais recente (no empate, a rodada mais baixa). Revisão de nó: 10 questões no nó curto
(t abaixo de 90 s) e 5 no longo (90 s ou mais), 0,75 × t cada, meta 80%. Revisão do nível: 10 questões, meta 80%.

Pomodoro de nó novo, nesta ordem: o nó em andamento (próxima tentativa da folha: original, P1, P2,
P3); o teste de nível do nível que ficou todo dominado; o simulado (core/simulado.py: o do núcleo ao
fechar a camada 1 e o final no fim do mapa; ele ocupa a sessão inteira e as revisões esperam); o teste de entrada do próximo nível das
camadas 2 e 3; o próximo nó não feito cujos pré-requisitos estão dominados. Nó que depende de um
nó travado espera; o aluno segue nos que não dependem dele.

Correção (ficha). Folha A, B ou C: meta 90% (arredondada para cima) dentro de 25 min. Falhar é não
bater a meta de acerto ou estourar o tempo. Diagnóstico pela etiqueta das respostas erradas (S ou
vazio não entra): lento (bateu o acerto, passou do tempo); concentrado (metade ou mais dos erros
com etiqueta numa etiqueta do próprio nó); herdado (metade ou mais numa etiqueta de outro nó);
espalhado (nenhuma etiqueta junta metade).
1ª falha: P1 na sessão seguinte, sem desvio. 2ª falha: desvio e depois P2 (lento: folha V daquela
folha; concentrado: mini-folha M da etiqueta; herdado: RX do nó dono da etiqueta, que pode ser um
pré-requisito ou um nó ferramenta sem seta no mapa (etiqueta F03-f, mapa 352j); espalhado: RX de
cada pré-requisito direto, uma por sessão; nó sem pré-requisito pula o desvio). Desvio do nó de
baixo que já teve RX nesta falha, ou que não está dominado: ele refaz a folha C e o nó de cima
espera. 3ª falha: o nó trava; o pomodoro de revisão traz a RX de cada pré-requisito direto, um por
sessão (o que já teve RX nesta falha fica de fora); passou em todos, volta com a P3; falhou numa,
esse pré-requisito refaz a folha C e a mesma regra vale para ele. Se a 3ª falha (ou a RX do próprio nó
reprovada) vem herdada de novo do nó que já teve RX nesta falha, esse nó refaz a folha C e o nó travado
espera por ele antes das RX dos outros. Nó sem pré-requisito que trava,
ou P3 reprovada: chama ajuda (conversa com a IA, tutor se houver). Falha não volta folha.
Revisão reprovada: o nó perde o selo, faz o desvio do diagnóstico e depois a RX do próprio nó;
passou, volta a dominado e recomeça na R1; falhou a RX, trava.
Nó dominado pela diagnóstica que falha fica registrado, para ajustar a diagnóstica com o tempo.
"""

import json
import math
from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import HttpResponseBadRequest, JsonResponse
from django.utils import timezone

from . import fila
from .entrada import ler_json

POMODORO = 25 * 60
META_FOLHA = 0.9
META_REVISAO = 0.8
FATOR = dict(A=0.5, B=0.75, C=1.0)
VERSOES = ("original", "P1", "P2", "P3")


# Contas -------------------------------------------------------------------------------


def _t(no):
    return fila._por_id()[no]["tempo"] or 60


def questoes_da_folha(no, folha):
    return int(POMODORO // (FATOR[folha] * _t(no)))


def questoes_da_revisao(no):
    return 5 if _t(no) >= fila.NO_LONGO else 10


def tempo_da_revisao(no):
    return questoes_da_revisao(no) * 0.75 * _t(no)


def tempo_da_revisao_do_nivel(nos):
    return 10 * 0.75 * (sum(_t(i) for i in nos) / len(nos)) if nos else 0


def tempo_do_item(it):
    if it["tipo"] == "M":
        from .folhas import quantas

        return quantas(it["no"], "M") * 0.5 * _t(it["no"])  # 5 questões (achado Q32: reservava o tempo de 6)
    if it["tipo"] == "V":
        return 10 * FATOR.get(it.get("folha"), 1.0) * _t(it["no"])
    if it["tipo"] == "R_nivel":
        return tempo_da_revisao_do_nivel(it["nos"])
    return tempo_da_revisao(it["no"])


def dono(etiqueta):
    """G01-a é do G01; N02-a numa folha do G01 é do N02."""
    return etiqueta.rsplit("-", 1)[0] if "-" in etiqueta else ""


def ficha(no, respostas, meta, limite, decorrido=0):
    """Ficha de correção de uma folha. respostas: [{certo, segundos, etiqueta}]. decorrido: tempo medido pelo
    servidor entre abrir e entregar; o tempo da ficha nunca é menor que ele (o do navegador sozinho não vale)."""
    total = len(respostas)
    acertos = sum(bool(r.get("certo")) for r in respostas)
    alvo = math.ceil(meta * total - 1e-9)
    tempo = max(sum(int(r.get("segundos") or 0) for r in respostas), int(decorrido or 0))
    etiquetas = {}
    for r in respostas:
        e = (r.get("etiqueta") or "").strip()
        if not r.get("certo") and e and e.upper() != "S":
            etiquetas[e] = etiquetas.get(e, 0) + 1
    passou = acertos >= alvo and tempo <= limite
    f = dict(no=no, acertos=acertos, total=total, meta=alvo, tempo=tempo, limite=int(limite),
             erros_por_etiqueta=etiquetas, passou=passou, diagnostico=None, etiqueta=None, dono=None)
    if passou:
        return f
    if acertos >= alvo:
        f["diagnostico"] = "lento"
        return f
    com_etiqueta = sum(etiquetas.values())
    topo = max(etiquetas, key=etiquetas.get) if etiquetas else None
    if topo and 2 * etiquetas[topo] >= com_etiqueta:
        f["etiqueta"], f["dono"] = topo, dono(topo)
        f["diagnostico"] = "concentrado" if f["dono"] == no else "herdado"
    else:
        f["diagnostico"] = "espalhado"
    return f


# Regra de falha -----------------------------------------------------------------------


def _rx_de_baixo_nesta_sessao(aluno, no):
    from .models import MovimentoNo

    return MovimentoNo.objects.filter(aluno=aluno, no=no, tipo="rx_de_baixo_aprovada",
                                      sessao=fila.sessao_atual(aluno)).exists()


def _pedir_proxima_rx(aluno, n):
    """Pede a RX do primeiro passo da fila, se for RX (uma por sessão). Se o nó de baixo já não está dominado,
    o passo vira espera: ele refaz a folha C e o nó de cima anda quando ele dominar (achados Q1 e Q2)."""
    if n.passos and n.passos[0].get("tipo") == "RX":
        if n.situacao == "travado" and _rx_de_baixo_nesta_sessao(aluno, n.no):
            # 3ª falha: as RX dos pré-requisitos vêm uma por sessão (achado Q27 da auditoria de 30/12). A seguinte
            # é pedida ao montar a sessão que vem (consertar_passos). Na 2ª falha seguem na mesma sessão, com a P2.
            return
        x = n.passos[0]["no"]
        if fila._no(aluno, x).situacao != "dominado":
            n.passos = [dict(tipo="espera", no=x), *n.passos[1:]]
            n.save()
            return
        fila.pedir_rx(aluno, x, pedida_por=n.no)


@transaction.atomic
def consertar_passos(aluno):
    """Rede de segurança da regra de falha, rodada ao montar a sessão (achados Q1 e Q2 da auditoria de 30/12): passo
    RX cujo nó de baixo está dominado sem a RX pedida volta a pedir; travado sem passos e sem ajuda volta com a P3.
    Também destrava quem já ficou preso antes da correção."""
    from .models import NoAluno

    sessao = fila.sessao_atual(aluno)
    for m in NoAluno.objects.select_for_update().filter(aluno=aluno, situacao__in=["andamento", "travado"]):
        if _tirar_passos_do_proprio_no(m):
            m.save()
        if m.situacao == "travado" and not m.passos and not m.ajuda:
            _voltar_com_p3(aluno, m)
            continue
        if m.situacao == "travado" and m.ajuda and (m.travado_sessao or 0) < sessao:
            # Na sessão seguinte à ajuda, o nó volta com uma P3 nova; travando de novo, volta para a ajuda
            # (achado Q4 da auditoria de 30/12, César: "Pode seguir as 4"). Antes ficava parado para sempre.
            m.situacao, m.ajuda, m.falhas, m.travado_sessao, m.passos = "andamento", False, 3, None, []
            m.save()
            fila._registrar(aluno, m.no, "voltou_da_ajuda", m.folha, versao="P3")
            continue
        if not m.passos or m.passos[0].get("tipo") != "RX":
            continue
        x = fila._no(aluno, m.passos[0]["no"])
        if x.situacao != "dominado" or not x.rx_pendente:
            _pedir_proxima_rx(aluno, m)


def _tirar_passos_do_proprio_no(m):
    """Espera ou RX do próprio nó é passo vencido (achado V4 da auditoria de 30/12, tarde): a junção de nós do
    mapa 352n trocou A15 por D12 dentro dos passos de quem estava no A15 com a RX do D12 pedida, e o D12 ficou
    esperando ele mesmo, para sempre. Tira esses passos, o próprio nó do rx_ja e o pedido de RX feito por ele
    mesmo. Não salva: devolve se mudou (quem chama salva). M e V do próprio nó são desvios de verdade e ficam."""
    passos = [p for p in (m.passos or []) if not (p.get("no") == m.no and p.get("tipo") in ("espera", "RX"))]
    mudou = passos != (m.passos or [])
    if mudou:
        m.passos = passos
    if m.no in (m.rx_ja or []):
        m.rx_ja, mudou = [i for i in m.rx_ja if i != m.no], True
    if m.rx_pedida_por == m.no:
        m.rx_pendente, m.rx_pedida_por, mudou = False, "", True
    return mudou


def _refazer_c(aluno, no):
    """O nó de baixo volta para a folha C (sai do grupo, perde o selo), pela mesma regra de falha."""
    x = fila._no(aluno, no)
    if x.situacao == "dominado":
        if x.grupo_id:  # sai também da lista do nível, senão a revisão do nível continua trazendo o nó (achado Q6)
            g = fila._grupo(aluno, x.grupo_id)
            g.nos = [i for i in g.nos if i != no]
            g.save()
        x.situacao, x.folha, x.falhas, x.grupo = "andamento", "C", 0, None
        x.revisoes, x.revisao_sessao, x.dominado_sessao, x.dominado_em = 0, None, None, None
        x.rx_pendente, x.rx_pedida_por, x.passos, x.rx_ja = False, "", [], []
        x.voltas_c += 1  # versão nova da C (Q9)
        x.save()
        fila.saiu_do_dominio(aluno, no)
        fila._registrar(aluno, no, "volta_folha_c", "C")


def _desvios(aluno, n, f):
    """Passos do desvio depois da 2ª falha (ou de uma revisão reprovada)."""
    por_id = fila._por_id()
    d = f["diagnostico"]
    if d == "lento":
        return [dict(tipo="V", no=n.no, folha=n.folha if n.folha in FATOR else "C")]
    if d == "concentrado":
        return [dict(tipo="M", no=n.no, etiqueta=f["etiqueta"])]
    if d == "herdado" and f["dono"] in por_id:
        x = f["dono"]
        estado = fila._no(aluno, x)
        if x in n.rx_ja or estado.situacao != "dominado":
            _refazer_c(aluno, x)
            return [dict(tipo="espera", no=x)]
        n.rx_ja = [*n.rx_ja, x]
        return [dict(tipo="RX", no=x)]
    # espalhado (ou etiqueta de nó que não existe): RX de cada pré-requisito direto, um por sessão
    pres = [p for p in por_id[n.no]["pre"] if p not in n.rx_ja and fila._no(aluno, p).situacao == "dominado"]
    n.rx_ja = [*n.rx_ja, *pres]
    return [dict(tipo="RX", no=p) for p in pres]


def _de_baixo_de_novo(aluno, n, f):
    """3ª falha (ou RX do próprio nó reprovada) com o erro herdado de novo do nó anterior que já teve RX nesta falha,
    ou que não está dominado: pela regra (26/12, "Passou na RX mas erra pelo mesmo nó anterior → refaz folha C desse
    nó"), esse nó refaz a folha C e o nó travado espera por ele (achado V1 da auditoria de 30/12, tarde: antes a
    trava só pedia RX dos outros pré-requisitos, e o nó de baixo seguia dominado). Devolve o nó de baixo ou None."""
    if not f or f.get("diagnostico") != "herdado":
        return None
    x = f.get("dono")
    if x not in fila._por_id() or x == n.no:
        return None
    if x in n.rx_ja or fila._no(aluno, x).situacao != "dominado":
        _refazer_c(aluno, x)
        return x
    return None


def _travar(aluno, n, f=None):
    """3ª falha: trava; RX de cada pré-requisito direto, um por sessão; sem nenhum, chama ajuda.
    f: a ficha que travou. Erro herdado de novo do nó anterior que já teve RX: ele refaz a C e vem primeiro."""
    por_id = fila._por_id()
    n.situacao, n.travado_sessao = "travado", fila.sessao_atual(aluno)
    de_baixo = _de_baixo_de_novo(aluno, n, f)
    pres = [p for p in por_id[n.no]["pre"] if p not in n.rx_ja and p != de_baixo]
    espera = [dict(tipo="espera", no=de_baixo)] if de_baixo else []
    for p in pres:
        if fila._no(aluno, p).situacao != "dominado":
            espera.append(dict(tipo="espera", no=p))
    rx = [dict(tipo="RX", no=p) for p in pres if not any(e["no"] == p for e in espera)]
    n.rx_ja = [*n.rx_ja, *[r["no"] for r in rx]]
    n.passos = espera + rx
    n.ajuda = not por_id[n.no]["pre"] and not de_baixo
    n.save()
    fila._registrar(aluno, n.no, "travou", n.folha, falhas=n.falhas, ajuda=n.ajuda)
    if not n.ajuda and not n.passos:
        _voltar_com_p3(aluno, n)
    else:
        _pedir_proxima_rx(aluno, n)


def _voltar_com_p3(aluno, n):
    n.situacao, n.falhas, n.travado_sessao, n.passos = "andamento", 3, None, []
    n.save()
    fila._registrar(aluno, n.no, "destravou", n.folha, versao="P3")


def _falhou(aluno, n, f):
    """Aplica a regra de falha numa folha A, B ou C."""
    if n.pela_diagnostica:
        fila._registrar(aluno, n.no, "diagnostica_errou", n.folha)
    if n.falhas >= 3:  # a P3 sob medida também falhou
        n.situacao, n.ajuda, n.travado_sessao = "travado", True, fila.sessao_atual(aluno)
        n.save()
        fila._registrar(aluno, n.no, "pediu_ajuda", n.folha)
        return "ajuda"
    n.falhas += 1
    if n.falhas == 1:
        n.save()
        return "P1"
    if n.falhas == 2:
        n.passos = _desvios(aluno, n, f)
        n.save()
        _pedir_proxima_rx(aluno, n)
        return "desvio"
    _travar(aluno, n, f)
    return "travou"


@transaction.atomic
def corrigir_folha(aluno, no, respostas, decorrido=0):
    """Corrige a folha A, B ou C da tentativa atual do nó e decide o próximo passo."""
    n = fila._no(aluno, no)
    if n.situacao != "andamento" or n.folha not in FATOR:
        raise ValueError("o nó não está numa folha A, B ou C")
    if n.passos:  # o desvio da 2ª falha vem antes da P2 (achado N4)
        raise ValueError("o nó espera um desvio antes da próxima tentativa")
    f = ficha(no, respostas, META_FOLHA, POMODORO, decorrido)
    f["folha"], f["versao"] = n.folha, VERSOES[min(n.falhas, 3)]
    fila._registrar(aluno, no, "ficha", n.folha, ficha={k: v for k, v in f.items() if k != "no"})
    if f["passou"]:
        fila.passar_folha(aluno, no)
        f["proximo"] = "dominou" if n.folha == "C" else "proxima_folha"
    else:
        f["proximo"] = _falhou(aluno, n, f)
    return f


def _bloqueado(n):
    """Espera desvio que ainda não cabe nesta sessão (mais de um passo, ou espera de nó de baixo)."""
    return any(p.get("tipo") == "espera" for p in n.passos) or len(n.passos) > 1


@transaction.atomic
def corrigir_revisao(aluno, item, respostas, decorrido=0):
    """Corrige um item do pomodoro de revisão (M, V, RX, RX do próprio nó, R ou R do nível)."""
    tipo = item.get("tipo")
    if tipo in ("M", "V"):
        n = fila._no(aluno, item["no"])
        if not n.passos or n.passos[0].get("tipo") != tipo:
            raise ValueError("esse desvio não está pendente")
        # Achado Q31 da auditoria de 30/12 (César: "Pode seguir"): a folha V só passa com a meta no tempo da folha B,
        # e a mini-folha só com todas as questões respondidas. Reprovou: refaz a mesma, sem contar falha.
        if tipo == "V":
            f = ficha(n.no, respostas, META_FOLHA, len(respostas) * FATOR["B"] * _t(n.no), decorrido)
        else:
            em_branco = sum(1 for r in respostas if (r.get("etiqueta") or "").upper() == "S")
            f = dict(no=n.no, acertos=sum(bool(r.get("certo")) for r in respostas), total=len(respostas),
                     em_branco=em_branco, passou=not em_branco)
        f["tipo"] = tipo
        if not f["passou"]:
            fila._registrar(aluno, n.no, "desvio_reprovado", tipo, ficha={k: v for k, v in f.items() if k != "no"})
            f["proximo"] = "refazer_" + tipo
            return f
        n.passos = n.passos[1:]
        n.save()
        fila._registrar(aluno, n.no, "desvio_feito", tipo, etiqueta=item.get("etiqueta", ""))
        # a V de quem foi lento na prova leva de volta à folha da vez
        f.update(proximo="P2" if n.falhas >= 2 else "volta_folha", folha=n.folha)
        return f
    if tipo == "R_nivel":
        errados = sorted({r["no"] for r in respostas if not r.get("certo") and r.get("no")})
        g = fila.registrar_revisao_grupo(aluno, int(item["grupo"]), errados)
        return dict(tipo=tipo, errados=errados, nivel=g.nivel, proximo="segue")
    n = fila._no(aluno, item["no"])
    f = ficha(n.no, respostas, META_REVISAO, tempo_da_revisao(n.no), decorrido)
    f["tipo"] = tipo
    fila._registrar(aluno, n.no, "ficha_revisao", tipo, ficha={k: v for k, v in f.items() if k != "no"})
    if tipo == "RX_proprio":
        if n.situacao != "andamento" or n.folha != "RX" or n.passos:
            raise ValueError("a RX do próprio nó não está pendente")
        n.revisado_sessao = fila.sessao_atual(aluno)
        n.save(update_fields=["revisado_sessao", "atualizado"])
        if f["passou"]:
            fila.passar_folha(aluno, n.no)
            f["proximo"] = "dominou"
        elif n.falhas >= 3:
            # Já travou e voltou depois das RX dos pré-requisitos: reprovar de novo pede ajuda, como a P3 reprovada
            # (achado Q7 da auditoria de 30/12: antes travava e voltava sem fim).
            n.situacao, n.ajuda, n.travado_sessao, n.passos = "travado", True, fila.sessao_atual(aluno), []
            n.save()
            fila._registrar(aluno, n.no, "pediu_ajuda", n.folha)
            f["proximo"] = "ajuda"
        else:
            _travar(aluno, n, f)
            f["proximo"] = "travou"
        return f
    if tipo not in ("RX", "R"):
        raise ValueError("tipo de revisão desconhecido")
    quem = n.rx_pedida_por if n.rx_pendente else ""
    n = fila.registrar_revisao(aluno, n.no, f["passou"])
    if not f["passou"] and not quem:  # R (ou RX solta) reprovada: desvio e depois a RX do próprio nó
        n.passos = _desvios(aluno, n, f) if f["diagnostico"] else []
        n.save()
        _pedir_proxima_rx(aluno, n)
    if quem:
        # Quem pediu pode não ser um nó: o simulado pede RX com pedida_por="simulado" (achado N1 da auditoria
        # de 28/12, noite). Aí não há nó de cima para avisar; a RX segue como as outras (reprovada, folha C).
        de_cima = [quem] if quem in fila._por_id() else []
        for m in [*de_cima, *_outros_esperando_rx(aluno, n.no, quem)]:
            _avisar_de_cima(aluno, m, n.no, f["passou"])
    f["proximo"] = "segue" if f["passou"] else ("folha_c" if quem else "desvio")
    return f


def _outros_esperando_rx(aluno, no, quem):
    """Outros nós cujo próximo passo é a RX deste nó. Acontece com nó ferramenta, que vários nós de cima
    pedem ao mesmo tempo: uma RX só serve a todos (no máximo 1 revisão por nó por sessão)."""
    from .models import NoAluno

    alvo = dict(tipo="RX", no=no)
    return [m.no for m in NoAluno.objects.filter(aluno=aluno, situacao__in=["andamento", "travado"]).exclude(no__in=[no, quem])
            if m.passos and m.passos[0] == alvo]


def _avisar_de_cima(aluno, quem, no, passou):
    """O nó de cima que pediu a RX anda: tira o passo; falhou, espera o de baixo refazer a C."""
    m = fila._no(aluno, quem)
    if not m.passos or m.passos[0] != dict(tipo="RX", no=no):
        return
    m.passos = m.passos[1:] if passou else [dict(tipo="espera", no=no), *m.passos[1:]]
    m.save()
    if passou and m.situacao == "travado":
        fila._registrar(aluno, m.no, "rx_de_baixo_aprovada", m.folha, no_de_baixo=no)
    if m.situacao == "travado" and not m.passos:
        _voltar_com_p3(aluno, m)
    else:
        _pedir_proxima_rx(aluno, m)


# Montar a sessão ------------------------------------------------------------------------


def itens_de_revisao(aluno):
    """Tudo que pode entrar no pomodoro de revisão, na ordem do método."""
    from .models import NoAluno

    desvios, proprios = [], []
    sessao = fila.sessao_atual(aluno)
    m = fila.mapa_do_aluno(aluno)
    no_alvo = set(m.nos) if m else set()
    for n in NoAluno.objects.filter(aluno=aluno, situacao__in=["andamento", "travado"]):
        if n.passos and n.passos[0].get("tipo") in ("M", "V"):
            if n.no not in no_alvo:
                # Nó que saiu do alvo no meio de uma falha: o desvio espera e volta se o alvo voltar, porque a P2
                # só aparece para nó do alvo (achado Q35 da auditoria de 30/12, César: "Pode seguir").
                continue
            desvios.append(dict(n.passos[0], no=n.no, revisao=n.passos[0]["tipo"]))
        elif n.situacao == "andamento" and n.folha == "RX" and not n.passos and n.revisado_sessao != sessao:
            proprios.append(dict(tipo="RX_proprio", no=n.no, revisao=f"RX{n.rx_feitas + 1}"))
    devidas = []
    for d in fila.revisoes_devidas(aluno):
        if d.get("grupo"):
            devidas.append(dict(tipo="R_nivel", grupo=d["grupo"], nivel=d["nivel"], nos=d["nos"], revisao=d["revisao"],
                                atraso=d["atraso"]))
        else:
            devidas.append(dict(tipo="RX" if d["revisao"].startswith("RX") else "R", no=d["no"], revisao=d["revisao"],
                                atraso=d["atraso"]))
    rx = [d for d in devidas if d["tipo"] == "RX"]
    resto = [d for d in devidas if d["tipo"] != "RX"]
    return desvios + rx + proprios + resto


def pomodoro_de_revisao(aluno):
    """O que cabe em 25 min (pelo menos uma folha); o resto abre a sessão seguinte."""
    cabem, usado, sobra = [], 0, []
    for it in itens_de_revisao(aluno):
        t = tempo_do_item(it)
        if not cabem or usado + t <= POMODORO:
            it["tempo"] = int(t)
            cabem.append(it)
            usado += t
        else:
            sobra.append(it)
    return dict(itens=cabem, tempo=int(usado), ficam_para_depois=len(sobra))


def _depende_de(por_id, no, travados):
    return bool(travados & ({no} | _antes(por_id, no)))


def _antes(por_id, no):
    fecho, pilha = set(), list(por_id[no]["pre"])
    while pilha:
        i = pilha.pop()
        if i not in fecho:
            fecho.add(i)
            pilha += por_id[i]["pre"]
    return fecho


def pomodoro_de_no(aluno, revisao_da_sessao=()):
    """A folha (ou o teste) do pomodoro de nó novo."""
    from .diagnostica import nivel_precisa_entrada
    from .models import Diagnostica, NoAluno

    m = fila.mapa_do_aluno(aluno)
    por_id = fila._por_id()
    estados = {n.no: n for n in NoAluno.objects.filter(aluno=aluno)}
    sit = lambda i: estados[i].situacao if i in estados else "nao_feito"
    travados = {i for i in m.nos if sit(i) == "travado"}
    nesta = {(it.get("tipo"), it.get("no")) for it in revisao_da_sessao}
    # Uma folha de nó novo por sessão (achado Q10 da auditoria de 30/12, César: "Pode seguir as 4"): depois da ficha
    # desta sessão, o pomodoro de nó novo espera o "Terminei os 2 pomodoros". A exceção é a P2 da 2ª falha, que vem
    # na mesma sessão, depois do desvio (regra de 26/12).
    from .models import MovimentoNo

    feitas = set(MovimentoNo.objects.filter(aluno=aluno, tipo="ficha", sessao=fila.sessao_atual(aluno))
                 .values_list("no", flat=True))

    # 1. nó em andamento: próxima tentativa. Com desvio pendente (2ª falha), a P2 só vem depois dele: se o desvio
    # está na revisão desta sessão, o pomodoro de nó novo espera por ele e a P2 aparece quando ele for entregue
    # (achado N4 da auditoria de 28/12, noite: antes a P2 vinha junto e o desvio podia ser pulado).
    for i in m.nos:
        n = estados.get(i)
        if not n or n.situacao != "andamento" or n.folha not in FATOR:
            continue
        if feitas and not (i in feitas and n.falhas == 2):
            continue
        if n.passos:
            p = n.passos[0]
            if not _bloqueado(n) and (p.get("tipo"), p.get("no")) in nesta:
                return dict(tipo="desvio", no=i, folha=n.folha, versao=VERSOES[min(n.falhas, 3)], desvio=p.get("tipo"),
                            desvio_no=p.get("no"), motivo=p.get("motivo", ""), questoes=questoes_da_folha(i, n.folha),
                            tempo=POMODORO)
            continue
        return dict(tipo="folha", no=i, folha=n.folha, versao=VERSOES[min(n.falhas, 3)], questoes=questoes_da_folha(i, n.folha),
                    tempo=POMODORO)
    if feitas:
        return _ajuda(aluno, travados, estados) or dict(tipo="feito", nos=sorted(feitas))
    # 2. teste de nível do nível todo dominado em que houve folha
    fechados = set(m.niveis_fechados or [])
    niveis = sorted({por_id[i]["nivel"] for i in m.nos})
    for nv in niveis:
        nos_nv = [i for i in m.nos if por_id[i]["nivel"] == nv]
        if nv in fechados or not all(sit(i) == "dominado" for i in nos_nv):
            continue
        if any(not estados[i].pela_diagnostica for i in nos_nv):
            return dict(tipo="teste_nivel", nivel=nv, nos=nos_nv, questoes=2 * len(nos_nv),
                        tempo=sum(2 * _t(i) for i in nos_nv))
    # Simulado (core/simulado.py): o do núcleo ao fechar a camada 1 e o final no fim do mapa.
    from . import simulado

    sim = simulado.proximo(aluno, m, estados)
    if sim:
        return sim
    # 3 e 4. próximo nó não feito (com teste de entrada antes do nível das camadas 2 e 3)
    entradas = set(Diagnostica.objects.filter(aluno=aluno, tipo="entrada").values_list("nivel", flat=True))
    for i in m.nos:
        if sit(i) != "nao_feito" or _depende_de(por_id, i, travados):
            continue
        if not all(sit(p) == "dominado" for p in por_id[i]["pre"]):
            continue
        nv = por_id[i]["nivel"]
        comecou = any(sit(j) != "nao_feito" for j in m.nos if por_id[j]["nivel"] == nv)
        if nv not in entradas and not comecou and nivel_precisa_entrada(por_id, m.nos, nv):
            return dict(tipo="teste_entrada", nivel=nv)
        return dict(tipo="folha", no=i, folha="A", versao="original", questoes=questoes_da_folha(i, "A"), tempo=POMODORO,
                    novo=True)
    ajuda = _ajuda(aluno, travados, estados)
    if ajuda:
        return ajuda
    # Nó em andamento esperando desvio ou RX de outro nó também é espera, não fim do mapa (achado Q1, 30/12).
    esperando = {i for i in m.nos if sit(i) == "andamento"}
    if travados or esperando:
        return dict(tipo="espera", nos=sorted(travados | esperando))
    return dict(tipo="fim", simulado=simulado.ultimo(aluno, m))


def _ajuda(aluno, travados, estados):
    if not any(estados[i].ajuda for i in travados):
        return None
    from .respostas_metodo import erradas_dos_nos

    nos = sorted(i for i in travados if estados[i].ajuda)
    # As questões que ele errou nesses nós e já viu o gabarito: a conversa com a IA abre nelas.
    return dict(tipo="ajuda", nos=nos, erradas=erradas_dos_nos(aluno, nos))


def montar(aluno):
    """A sessão em curso, um ciclo de pomodoros: o de revisão (primeiro) e o de nó novo. Nada aqui depende de data."""
    from .diagnostica import atual
    from .models import Diagnostica

    m = fila.acompanhar_mapa_mestre(aluno)
    if not m:
        return dict(falta="alvo")
    aberta = atual(aluno)
    if aberta:
        return dict(falta="terminar_prova", prova=dict(tipo=aberta.tipo, nivel=aberta.nivel))
    if not Diagnostica.objects.filter(aluno=aluno, tipo="inicial", situacao="concluida").exists():
        return dict(falta="diagnostica")
    consertar_passos(aluno)
    previa = pomodoro_de_no(aluno, ())
    if previa.get("tipo") == "folha" and previa.get("novo"):
        from .models import NoAluno

        # Nó que ele acertou na prova fora do tempo (César, 29/12): na vez dele, começa pela folha C, com a
        # folha de velocidade no pomodoro de revisão desta mesma sessão.
        if fila.marcado_lento(NoAluno.objects.filter(aluno=aluno, no=previa["no"]).first()):
            fila.comecar_pela_velocidade(aluno, previa["no"])
    rev = pomodoro_de_revisao(aluno)
    no = pomodoro_de_no(aluno, rev["itens"])
    if no.get("tipo") == "simulado":
        # O simulado ocupa a sessão inteira (os 2 pomodoros): as revisões ficam para o ciclo seguinte.
        rev = dict(itens=[], tempo=0, ficam_para_depois=len(itens_de_revisao(aluno)))
    return dict(sessao=fila.sessao_atual(aluno), revisao=rev, no=no)


def _nada_para_entregar(sessao):
    """A sessão montada não tem folha, revisão nem teste para fazer (fim do mapa, espera ou ajuda)."""
    if sessao.get("falta"):
        return False
    return not sessao["revisao"]["itens"] and (sessao.get("no") or {}).get("tipo") in ("fim", "espera", "ajuda")


# Rotas ---------------------------------------------------------------------------------


def _alternativa(q, r):
    """A alternativa marcada: pelo id (alternativa) ou pela posição na tela (alternativa_indice, 0 a 4)."""
    from .models import Alternativa

    if r.get("alternativa") is not None:
        return Alternativa.objects.filter(pk=r["alternativa"], questao=q).first()
    k = r.get("alternativa_indice")
    if k is None or k == "":
        return None
    return Alternativa.objects.filter(questao=q, ordem=int(k)).first()


def _respostas(lista):
    """[{questao, alternativa, segundos}] → [{certo, segundos, etiqueta, no}] pelas alternativas do banco."""
    from .models import Alternativa, Questao

    saida = []
    for r in lista:
        q = Questao.objects.filter(pk=r.get("questao")).first()
        if not q:
            raise ValueError("questão desconhecida")
        a = _alternativa(q, r)
        saida.append(dict(certo=bool(a and a.correta), segundos=int(r.get("segundos") or 0),
                          etiqueta=(a.etiqueta if a and not a.correta else "") or ("" if a else "S"), no=q.no,
                          questao=q, alternativa=a))
    return saida


# Folha aberta: o servidor entrega as questões e corrige só elas (achados A2 e A3, 27/12) ----------


def _chave(modo, item):
    if modo == "folha":
        return f"folha:{item.get('no')}"
    return f"rev:{item.get('tipo')}:{item.get('grupo') if item.get('tipo') == 'R_nivel' else item.get('no')}"[:80]


def _item_pendente(aluno, modo, pedido):
    """O item da sessão em curso que o aluno pediu, do jeito que o servidor monta (nunca o que veio do navegador)."""
    if modo == "folha":
        it = montar(aluno).get("no") or {}
        if it.get("tipo") != "folha" or it.get("no") != str(pedido.get("no")):
            raise ValueError("essa folha não é a da sua sessão")
        return it
    if modo == "revisao":
        alvo = _chave("revisao", pedido)
        it = next((x for x in itens_de_revisao(aluno) if _chave("revisao", x) == alvo), None)
        if it is None:
            raise ValueError("essa revisão não está pendente")
        return it
    raise ValueError("modo desconhecido")


def _ids_agora(aluno, it, limpar=True):
    """Questões do item agora, pelas mesmas regras de folhas.preparar ([] se a folha não está pronta)."""
    from . import folhas
    from .reportes import fora

    # Questão reportada (pelo aluno, por 2 alunos, pela equipe ou com erro confirmado) sai da folha (achado N8).
    tirar = set(fora(aluno).values_list("questao_id", flat=True)) if limpar else set()
    limpa = lambda ids: [i for i in ids if i not in tirar]  # noqa: E731
    if it["tipo"] == "R_nivel":
        fs = folhas.folhas_do_nivel(aluno, it)
        if not all(f.situacao == "pronta" for f in fs.values()):
            return []
        listas = [limpa(folhas.questoes(f)) for f in fs.values()]
        # para conferir a entrega, todas as questões das folhas (a mistura muda quando uma sai por reporte)
        return folhas._misturar(listas, 10, folhas.giro_do_nivel(it)) if limpar else [i for l in listas for i in l]
    if it["tipo"] == "V":
        n_ = fila._no(aluno, it["no"])
        f = folhas.garantir(it["no"], it.get("folha", "C"), versao=fila.versao_da_folha(n_, max(n_.falhas - 1, 0)), por=aluno)
        return limpa(folhas.questoes(f))[:10] if limpar else folhas.questoes(f)
    f = folhas.folha_do_item(aluno, it)
    return limpa(folhas.questoes(f)) if f else []


ABERTURA_VALE = timedelta(hours=12)


@transaction.atomic
def abrir(aluno, modo, pedido):
    """O aluno abriu a folha ou a revisão: guarda as questões entregues e a hora. Devolve (ids, segundos desde a
    primeira abertura). Abrir de novo a mesma folha mantém a hora da primeira abertura (achado N5 da auditoria de
    28/12, noite: reabrir zerava o relógio e o limite de 25 minutos deixava de valer). A contagem só recomeça
    quando as questões mudam ou a abertura tem mais de ABERTURA_VALE (o aluno largou a folha e voltou outro dia)."""
    from .models import FolhaAberta

    it = _item_pendente(aluno, modo, pedido)
    ids = _ids_agora(aluno, it)
    if not ids:
        raise ValueError("a folha ainda está sendo preparada")
    if modo == "folha" and it.get("novo"):
        # Nó novo: começa aqui, pela folha A. Antes, nada no app começava o nó e a entrega da primeira
        # folha A dava "o nó não está numa folha A, B ou C" (achado ao planejar os 4 recursos, 29/12).
        fila.iniciar(aluno, it["no"])
    agora, chave = timezone.now(), _chave(modo, it)
    ab = FolhaAberta.objects.select_for_update().filter(aluno=aluno, chave=chave).first()
    if ab and ab.ids == ids and ab.aberta_em > agora - ABERTURA_VALE:
        ab.item = it
        ab.save(update_fields=["item"])
    else:
        ab, _ = FolhaAberta.objects.update_or_create(aluno=aluno, chave=chave, defaults=dict(item=it, ids=ids, aberta_em=agora))
    return ids, max(0, int((agora - ab.aberta_em).total_seconds()))


def _entrega(aluno, modo, pedido, lista):
    """Confere a entrega contra a folha aberta: só as questões dela, cada uma uma vez; a que não veio conta em
    branco (erro). Devolve (item do servidor, ids, respostas, segundos desde que abriu). Chamar dentro de transação."""
    from .models import FolhaAberta

    it = _item_pendente(aluno, modo, pedido)
    ab = FolhaAberta.objects.select_for_update().filter(aluno=aluno, chave=_chave(modo, it)).first()
    # As questões abertas têm que ser da folha de agora; uma reportada depois de abrir continua valendo nesta entrega.
    if ab is None or not set(ab.ids) <= set(_ids_agora(aluno, it, limpar=False)):
        raise ValueError("abra a folha de novo pela sessão")
    por_id = {}
    for r in lista:
        try:
            q = int(r.get("questao"))
        except (TypeError, ValueError):
            raise ValueError("questão desconhecida")
        if q not in ab.ids:
            raise ValueError("questão fora desta folha")
        if q in por_id:
            raise ValueError("questão repetida")
        por_id[q] = r
    resp = _respostas([por_id.get(q) or dict(questao=q) for q in ab.ids])
    decorrido = max(0, int((timezone.now() - ab.aberta_em).total_seconds()))
    ab.delete()  # uma entrega por abertura
    return it, list(ab.ids), resp, decorrido


@transaction.atomic
def _sessao_preparada(aluno):
    """A sessão em curso com as folhas na fila. Numa transação só: preparar trava os nós do aluno
    (select_for_update), o que o PostgreSQL só aceita dentro de transação (achado A1, 27/12)."""
    from . import folhas, raio_x

    # "Por que agora" em cada item (raio-x, César, 29/12): só texto, depois de montar.
    return _com_nomes(raio_x.explicar(aluno, folhas.preparar(aluno, montar(aluno))))


def _com_nomes(sessao):
    """O nome de cada nó vai junto no item da sessão (achado V20 da auditoria de 30/12): a revisão de um nó que ficou
    fora do alvo depois da troca não está no mapa da tela, que mostrava o código do nó. Só texto: o servidor acha o
    item pela chave (_chave), então o nome a mais não muda nada na abertura nem na correção."""
    if sessao.get("falta"):
        return sessao
    por_id = fila._por_id()

    def nome(i):
        return (por_id.get(i) or {}).get("nome", "")

    for it in [*(sessao.get("revisao") or {}).get("itens", []), sessao.get("no") or {}]:
        if it.get("no") and it.get("tipo") != "simulado":
            it.setdefault("nome", nome(it["no"]))
        if it.get("desvio_no"):
            it.setdefault("desvio_nome", nome(it["desvio_no"]))
        if it.get("nos"):
            it.setdefault("nomes", [nome(x) for x in it["nos"]])
    return sessao


@login_required
def rota(r):
    """GET: a sessão em curso. POST {acao: "abrir", modo: "folha", no} | {acao: "abrir", modo: "revisao", item}
    (devolve as questões e guarda a abertura) | {acao: "corrigir_folha", no, respostas} | {acao: "corrigir_revisao",
    item, respostas} | {acao: "concluir"} (terminou os 2 pomodoros). Corrigir só vale depois de abrir."""
    from . import folhas

    if r.method == "GET":
        if r.GET.get("tentar") == "1":
            with folhas.forcando():
                return JsonResponse(_sessao_preparada(r.user))
        return JsonResponse(_sessao_preparada(r.user))
    if r.method != "POST":
        return HttpResponseBadRequest()
    from . import respostas_metodo

    try:
        corpo = ler_json(r.body or b"{}")
        acao = corpo.get("acao")
        ids = []
        if acao == "abrir":
            modo = corpo.get("modo")
            ids, decorrido = abrir(r.user, modo, dict(no=corpo.get("no")) if modo == "folha" else dict(corpo.get("item") or {}))
            return JsonResponse(dict(questoes=_questoes_para_aluno(ids), decorrido=decorrido))
        if acao == "corrigir_folha":
            with transaction.atomic():
                _, ids, resp, decorrido = _entrega(r.user, "folha", dict(no=str(corpo["no"])), corpo.get("respostas") or [])
                res = corrigir_folha(r.user, str(corpo["no"]), resp, decorrido)
                # Cada resposta vai também para Desempenho, Dúvidas e Perfil (só registro, não mexe no nó).
                respostas_metodo.gravar(r.user, resp, "folha", respostas_metodo.rotulo_folha(str(corpo["no"]), res.get("folha", ""), res.get("versao", "")),
                                        respostas_metodo.nova_entrega(), viu_gabarito=True)
        elif acao == "corrigir_revisao":
            with transaction.atomic():
                item, ids, resp, decorrido = _entrega(r.user, "revisao", dict(corpo["item"]), corpo.get("respostas") or [])
                res = corrigir_revisao(r.user, item, resp, decorrido)
                respostas_metodo.gravar(r.user, resp, "revisao", respostas_metodo.rotulo_revisao(item),
                                        respostas_metodo.nova_entrega(), viu_gabarito=True)
        elif acao == "concluir":
            # Achado B10: só conta com alguma entrega neste ciclo. Sem isso, cada toque em "Terminei os
            # 2 pomodoros" adiantava o calendário das revisões. Sessão sem nada para entregar (fim do
            # mapa ou só espera) conta, para o ciclo andar e as revisões chegarem.
            # A conferência fica dentro da trava do mapa (achado Q36 da auditoria de 30/12): dois toques ao mesmo
            # tempo passavam pela conferência antes de qualquer um gravar e a sessão subia 2.
            from .models import MapaAluno

            with transaction.atomic():
                from .models import MovimentoNo

                res = None
                mapa = MapaAluno.objects.select_for_update().filter(aluno=r.user).first()
                ultima = (MovimentoNo.objects.filter(aluno=r.user, tipo="sessao").order_by("-em")
                          .values_list("em", flat=True).first())
                if not fila.entregou_na_sessao(r.user):
                    if not _nada_para_entregar(montar(r.user)):
                        raise ValueError(fila.MSG_SESSAO_VAZIA)
                    if mapa and ultima and timezone.now() - ultima < timedelta(seconds=10):
                        res = dict(sessoes=mapa.sessoes)  # sem nada para entregar: o mesmo toque repetido já contou
                if res is None:
                    res = dict(sessoes=fila.concluir_sessao(r.user))
        else:
            raise ValueError("ação desconhecida")
    except (ValueError, KeyError, TypeError, AttributeError) as e:
        return JsonResponse(dict(erro=str(e) or "pedido inválido"), status=400)
    return JsonResponse(dict(resultado=res, gabarito=gabarito(ids, r.user), sessao=_sessao_preparada(r.user)))


def gabarito(ids, aluno=None):
    """Depois de corrigir: a alternativa certa e a resolução de cada questão da folha que o servidor entregou
    (ids vêm da folha aberta, nunca do navegador). Questão de prova aberta do aluno nunca entra."""
    from .diagnostica import atual
    from .models import Questao

    prova = atual(aluno) if aluno else None
    fora = {it["questao"] for it in prova.itens} if prova else set()
    saida = {}
    for q in (Questao.objects.filter(pk__in=[i for i in ids if i and i not in fora]).exclude(no="")
              .prefetch_related("alternativa_set")):
        alts = sorted(q.alternativa_set.all(), key=lambda a: a.ordem)
        saida[q.pk] = dict(correta=next((k for k, a in enumerate(alts) if a.correta), None), resolucao=q.resolucao)
    return saida


@login_required
def rota_questoes(r):
    """GET ?ids=1,2,3: as questões do método (sem gabarito), no formato das listas do app."""
    if r.method != "GET":
        return HttpResponseBadRequest()
    try:
        ids = [int(x) for x in (r.GET.get("ids") or "").split(",") if x.strip()][:120]
    except ValueError:
        return HttpResponseBadRequest()
    from .diagnostica import marcar_abertas

    ids = _permitidas(r.user, ids)
    decorrido = marcar_abertas(r.user, ids)  # a prova mede o tempo de cada questão a partir daqui
    return JsonResponse(dict(questoes=_questoes_para_aluno(ids), decorrido={str(k): v for k, v in decorrido.items()}))


def _permitidas(aluno, ids):
    """Os ids que o aluno pode ler (achado M10 da auditoria de 28/12): os da folha ou revisão que ele abriu,
    os da prova dele (a aberta ou uma já feita, como o simulado no resultado) e os que ele já respondeu no
    Método (as questões que errou, no nó travado). Antes a rota devolvia o enunciado de qualquer questão do
    Método pelo número, inclusive da prova antes de ela abrir e do simulado compartilhado."""
    from .models import Diagnostica, FolhaAberta, RespostaMetodo

    pedidos = set(ids)
    if not pedidos:
        return []
    ok = set()
    for lista in FolhaAberta.objects.filter(aluno=aluno).values_list("ids", flat=True):
        ok |= pedidos & set(lista or [])
    for itens in Diagnostica.objects.filter(aluno=aluno).values_list("itens", flat=True):
        ok |= pedidos & {it.get("questao") for it in itens or []}
    faltam = pedidos - ok
    if faltam:
        ok |= set(RespostaMetodo.objects.filter(aluno=aluno, questao_id__in=faltam).values_list("questao_id", flat=True))
    return [i for i in ids if i in ok]


def _questoes_para_aluno(ids):
    """As questões do método (sem gabarito), na ordem de ids, no formato das listas do app."""
    from .duvidas import questao_para_aluno
    from .models import Questao

    qs = {q.pk: q for q in Questao.objects.filter(pk__in=ids).exclude(no="").prefetch_related("alternativa_set", "imagens")}
    return [questao_para_aluno(qs[i]) for i in ids if i in qs]
