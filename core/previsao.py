"""Previsão do estudo pelo ritmo do aluno (pedido do César, 27/12).

O aluno estima quantas horas por semana tem para estudar e, se quiser, a data da prova. O ciclo
de pomodoros é a unidade: 1 ciclo = 2 pomodoros de 25 min = 1 hora (palavras dele). O que entra em
cada pomodoro (revisão ou nó novo) muda com a época; a conta só olha quantos pomodoros faltam.

Pomodoros que faltam para zerar o mapa do alvo:
- folhas: cada nó não dominado ainda tem as folhas que faltam (A, B e C; travado refaz a C) vezes
  os pomodoros que cada folha custa. Até o aluno aprovar 3 folhas vale o padrão: 30% das folhas
  são reprovadas e cada reprovação custa 2 pomodoros a mais para recuperar (P1, desvio, P2), ou
  seja 1,6 pomodoro por folha. Depois, a média dele (folhas corrigidas ÷ folhas aprovadas).
- provas: a diagnóstica ainda não feita (2 pomodoros), 1 pomodoro por nível sem o teste de nível e
  2 pomodoros (um ciclo) por simulado que falta: o do núcleo, se o mapa vai além da camada 1 e ele ainda
  pode vir (algum nó do núcleo não foi dado como dominado pela diagnóstica e o mapa não está todo dominado), e o final
  enquanto ele não bate a meta (core/simulado.py).
- revisões: as R1 a R4 que faltam, no tempo de cada revisão (core/sessao.py), somadas em pomodoros
  de 25 min.
Ciclos = metade dos pomodoros. Como hoje cada sessão tem 1 pomodoro de nó novo, as folhas e provas
ocupam um ciclo cada, e a última revisão vem 21 sessões depois do último nó dominado: o número de
ciclos nunca fica abaixo disso.

Com as horas por semana: semanas para zerar (1 hora = 1 ciclo). Com a data da prova: quantos ciclos
por semana (e a média por dia) seriam precisos para terminar até lá.
"""

import math
from datetime import date

from django.utils import timezone

PADRAO_FALHA = 0.3  # parte das folhas que o aluno reprova, até ter os próprios dados
PADRAO_RECUPERACAO = 2  # pomodoros a mais para recuperar uma folha reprovada
MIN_FOLHAS = 3  # folhas aprovadas para usar a média do próprio aluno
POMODOROS_DIAGNOSTICA = 2
POMODOROS_TESTE_NIVEL = 1
POMODOROS_SIMULADO = 2
MAX_HORAS = 100


def horas_semana(perfil):
    """Horas por semana do cadastro. Cadastro antigo (dias por semana e minutos por dia) vira horas."""
    perfil = perfil or {}
    h = str(perfil.get("horas_semana") or "")
    if h.isdigit() and int(h) > 0:
        return int(h)
    d, m = str(perfil.get("dias") or ""), str(perfil.get("minutos") or "")
    if d.isdigit() and m.isdigit() and int(d) and int(m):
        return max(1, round(int(d) * int(m) / 60))
    return None


def data_prova(perfil):
    try:
        return date.fromisoformat(str((perfil or {}).get("prova_data") or ""))
    except ValueError:
        return None


def pomodoros_que_faltam(aluno):
    """Quanto falta para zerar o mapa do alvo, em pomodoros, e com que base a conta foi feita."""
    from . import fila
    from .models import Diagnostica, GrupoRevisao, MovimentoNo, NoAluno
    from .sessao import tempo_da_revisao, tempo_da_revisao_do_nivel, POMODORO

    m = fila.mapa_do_aluno(aluno)
    if not m:
        return None
    por = fila._por_id()
    nos = [i for i in m.nos if i in por]
    estados = {n.no: n for n in NoAluno.objects.filter(aluno=aluno, no__in=nos)}

    fichas = MovimentoNo.objects.filter(aluno=aluno, tipo="ficha").count()
    aprovadas = MovimentoNo.objects.filter(aluno=aluno, tipo="passou", folha__in=fila.FOLHAS).count()
    if aprovadas >= MIN_FOLHAS:
        por_folha, base = max(1.0, fichas / aprovadas), "sua"
    else:
        por_folha, base = 1 + PADRAO_FALHA * PADRAO_RECUPERACAO, "padrao"

    sessao = fila.sessao_atual(aluno)
    folhas = faltam = cauda = 0
    revisao = 0.0
    for i in nos:
        n = estados.get(i)
        if n is None or n.situacao == "nao_feito":
            folhas += len(fila.FOLHAS)
        elif n.situacao == "andamento":
            folhas += len(fila.FOLHAS) - fila.FOLHAS.index(n.folha) if n.folha in fila.FOLHAS else 1
        elif n.situacao == "travado":
            folhas += 1 + PADRAO_RECUPERACAO  # refaz a C depois de destravar os pré-requisitos
        if n is None or n.situacao != "dominado":
            faltam += 1
            revisao += len(fila.REVISOES) * tempo_da_revisao(i)
            continue
        if n.grupo_id:
            continue  # revisão por nível: conta no grupo
        resto = max(0, len(fila.REVISOES) - n.revisoes)
        revisao += resto * tempo_da_revisao(i)
        if resto and n.revisao_sessao:
            cauda = max(cauda, max(0, n.revisao_sessao - sessao) + fila.REVISOES[-1] - fila.REVISOES[n.revisoes])
    for g in (g for g in GrupoRevisao.objects.filter(aluno=aluno) if g.nos):
        resto = max(0, len(fila.REVISOES) - g.revisoes)
        revisao += resto * tempo_da_revisao_do_nivel(g.nos)
        if resto and g.revisao_sessao:
            cauda = max(cauda, max(0, g.revisao_sessao - sessao) + fila.REVISOES[-1] - fila.REVISOES[g.revisoes])

    provas = 0
    diagnostica = Diagnostica.objects.filter(aluno=aluno, tipo="inicial", situacao="concluida").exists()
    if not diagnostica:
        provas += POMODOROS_DIAGNOSTICA
    fechados = set(m.niveis_fechados or [])
    # Nível todo dominado pela diagnóstica não tem teste de nível (achado Q28 da auditoria de 30/12: a previsão
    # nunca chegava a zero para quem tinha um nível assim).
    pela_diag = lambda i: estados.get(i) is not None and estados[i].situacao == "dominado" and estados[i].pela_diagnostica
    niveis = {por[i]["nivel"] for i in nos if por[i].get("nivel")} - fechados
    provas += POMODOROS_TESTE_NIVEL * sum(
        1 for nv in niveis if not all(pela_diag(i) for i in nos if por[i].get("nivel") == nv))
    simulados = Diagnostica.objects.filter(aluno=aluno, tipo="simulado", alvo=m.alvo)
    if not simulados.filter(escopo="final", situacao="concluida", resultado__passou=True).exists():
        provas += POMODOROS_SIMULADO
    # O do núcleo só conta enquanto ainda pode vir (achado V15 da auditoria de 30/12, tarde): core/simulado.proximo só
    # o oferece com o mapa indo além da camada 1, ainda não todo dominado, e com algum nó do núcleo vencido por folha.
    # Quem acertou o núcleo todo na diagnóstica nunca recebe esse simulado, e a previsão não chegava a zero.
    nucleo = [i for i in nos if por[i]["camada"] == 1]
    if (nucleo and len(nucleo) < len(nos) and faltam and not all(pela_diag(i) for i in nucleo)
            and not simulados.filter(escopo="camada1").exists()):
        provas += POMODOROS_SIMULADO

    novo = math.ceil(folhas * por_folha) + provas
    rev = math.ceil(revisao / POMODORO)
    if faltam:
        cauda = fila.REVISOES[-1]
    ciclos = max(math.ceil((novo + rev) / 2), novo + cauda) if (novo or rev or cauda) else 0
    return dict(nos_faltam=faltam, nos_total=len(nos), pomodoros_novo=novo, pomodoros_revisao=rev, ciclos=ciclos,
                por_folha=round(por_folha, 1), base=base, diagnostica_feita=diagnostica)


def calcular(aluno, perfil):
    """Previsão para o Início e o Perfil. None sem mapa (o aluno ainda não tem alvo)."""
    p = pomodoros_que_faltam(aluno)
    if p is None:
        return None
    horas = horas_semana(perfil)
    hoje = timezone.localdate()
    out = dict(p, horas_semana=horas)
    if horas and p["ciclos"]:
        semanas = p["ciclos"] / horas  # 1 hora = 1 ciclo
        out.update(semanas=math.ceil(semanas), termina_em=date.fromordinal(hoje.toordinal() + math.ceil(semanas * 7)).isoformat())
    prova = data_prova(perfil)
    if prova:
        dias = (prova - hoje).days
        info = dict(data=prova.isoformat(), dias=dias)
        if dias > 0 and p["ciclos"]:
            semanas = dias / 7
            por_semana = math.ceil(p["ciclos"] / semanas)
            info.update(semanas=round(semanas, 1), ciclos_semana=por_semana,
                        ciclos_dia=round(p["ciclos"] / dias, 1),
                        da_tempo=None if not horas else horas >= por_semana)
        out["prova"] = info
    return out
