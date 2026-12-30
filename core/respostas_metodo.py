"""Respostas do método Vortte nas outras abas (pedido do César, 27/12: "Conserte os furos").

Cada resposta de folha, revisão, diagnóstica ou teste vira uma RespostaMetodo. Com elas:
- Banco de Dúvidas: errou uma questão do método, ela entra no banco; acertou, sai, como nas listas e
  treinos. Em branco não é tentativa (mesma regra das listas). A escada de dúvidas não mexe no nó:
  quem domina, trava ou destrava nó é só a fila do método (core/fila.py e core/sessao.py).
- Desempenho e resumo do Perfil: cada entrega do método conta (a diagnóstica e cada teste contam como
  uma entrega só). O acerto aqui é a alternativa certa, mesmo fora do tempo-alvo; o tempo fica no
  próprio número de segundos.
- Conversa com a IA: abre nas questões do método em que o aluno já viu o gabarito (folhas e revisões).
"""

import uuid

from django.db import transaction
from django.utils import timezone

NOMES_REVISAO = dict(M="Mini-folha", V="Folha de velocidade", RX="Revisão extra", RX_proprio="Revisão extra do nó",
                     R="Revisão", R_nivel="Revisão do nível")


def rotulo_folha(no, folha, versao):
    return f"{no} · Folha {folha}" + ("" if versao in ("", "original") else f" · {versao}")


def rotulo_revisao(item):
    nome = NOMES_REVISAO.get(item.get("tipo"), "Revisão")
    if item.get("tipo") == "R_nivel":
        return f"{nome} {item.get('nivel', '')}".strip()
    rodada = item.get("revisao") if item.get("tipo") not in ("M", "V") else ""
    return " · ".join(x for x in [f"{nome} {rodada or ''}".strip(), item.get("no", "")] if x)


def rotulo_prova(tipo, nivel, escopo=""):
    if tipo == "simulado":
        return "Simulado do núcleo" if escopo == "camada1" else "Simulado final"
    if tipo == "entrada":
        return f"Teste de entrada · nível {nivel}"
    if tipo == "nivel":
        return f"Teste do nível {nivel}"
    return "Diagnóstica"


def nova_entrega():
    return uuid.uuid4().hex


@transaction.atomic
def gravar(aluno, itens, origem, rotulo, entrega, viu_gabarito):
    """itens: [{questao (objeto), alternativa (objeto ou None), segundos}]. Grava e aplica ao Banco de Dúvidas."""
    from .duvidas import registrar
    from .models import RespostaMetodo

    from . import fila

    agora = timezone.now()
    sessao = fila.sessao_atual(aluno)  # o raio-x conta por sessão, não por dia (César, 29/12)
    for it in itens:
        q, a = it["questao"], it.get("alternativa")
        certo = bool(a and a.correta)
        RespostaMetodo.objects.create(aluno=aluno, questao=q, alternativa=a, certo=certo,
                                      segundos=max(0, min(int(it.get("segundos") or 0), 6 * 3600)),
                                      no=q.no or "", origem=origem, rotulo=rotulo[:120], entrega=entrega,
                                      viu_gabarito=viu_gabarito, sessao=sessao)
        if a is not None:
            registrar(aluno, q.pk, certo, quando=agora)


def tentativas(aluno):
    """(questao_id, criada) de cada resposta tentada (com alternativa) do método."""
    from .models import RespostaMetodo

    return RespostaMetodo.objects.filter(aluno=aluno, alternativa__isnull=False).values_list("questao_id", "criada")


def viu_gabarito(aluno, questao):
    from .models import RespostaMetodo

    return RespostaMetodo.objects.filter(aluno=aluno, questao=questao, viu_gabarito=True).exists()


def ultima(aluno, questao):
    from .models import RespostaMetodo

    return RespostaMetodo.objects.filter(aluno=aluno, questao=questao).select_related("alternativa").order_by("-criada", "-pk").first()


def erradas_dos_nos(aluno, nos, limite=6):
    """Questões do método que o aluno errou nesses nós e já viu o gabarito, da mais recente para a mais antiga."""
    from .models import RespostaMetodo

    ids = []
    for qid in (RespostaMetodo.objects.filter(aluno=aluno, no__in=list(nos), certo=False, viu_gabarito=True)
                .order_by("-criada", "-pk").values_list("questao_id", flat=True)):
        if qid not in ids:
            ids.append(qid)
        if len(ids) >= limite:
            break
    return ids


def entregas(aluno):
    """Para o Desempenho: uma entrega por folha, revisão ou prova, e as respostas para somar por assunto."""
    from .models import RespostaMetodo

    saida, por_chave = [], {}
    respostas = list(RespostaMetodo.objects.filter(aluno=aluno).select_related("questao").order_by("criada", "pk"))
    for x in respostas:
        e = por_chave.get(x.entrega)
        if e is None:
            e = por_chave[x.entrega] = dict(id="m" + x.entrega, data=x.criada.isoformat(), titulo=x.rotulo, tipo="Método",
                                            n=0, acertos=0, branco=0, nao_sei=0, segundos=0)
            saida.append(e)
        e["n"] += 1
        e["acertos"] += x.certo
        e["branco"] += x.alternativa_id is None
        e["segundos"] += x.segundos
    return saida, respostas


def exportar(aluno):
    from .models import RespostaMetodo

    # A alternativa marcada vai em texto, como nas listas antigas (achado Q26 da auditoria de 30/12).
    return [dict(questao=x.questao_id, no=x.no, origem=x.origem, entrega=x.rotulo, certo=x.certo,
                 respondeu=x.alternativa_id is not None, marcou=x.alternativa.texto if x.alternativa_id else None,
                 viu_gabarito=x.viu_gabarito, segundos=x.segundos, sessao=x.sessao, em=x.criada.isoformat())
            for x in RespostaMetodo.objects.filter(aluno=aluno).select_related("alternativa")]
