"""Teste de custo da IA, disparado pela equipe no admin (pedido do César, 28/12: medir quanto a IA custa
e se as questões saem boas, para achar o preço mínimo do app).

O worker gera, uma folha por vez e só quando não há trabalho de aluno na fila, pelo mesmo caminho das
folhas do método (folhas.montar: pedido à IA de 12 em 12 questões, conferência que resolve de novo e
troca das reprovadas):
- a diagnóstica: a folha D (2 questões) de cada nó da camada 1 do mapa (43 nós);
- as folhas A, B e C de 3 a 5 nós variados (camada 1, 2 e 3, nó curto e nó longo, ramos diferentes).

Fica tudo só aqui (TesteCustoIA, ItemTesteCusto): nada vira Questao, Lote ou FolhaGerada, então nenhum
aluno recebe essas questões. A única coisa que vai para o resto do app são as etiquetas de erro de um nó
que ainda não tinha (EtiquetasNo), que são as mesmas que a primeira folha desse nó geraria; o custo delas
aparece à parte. O gasto conta no teto do dia como qualquer chamada, mas não no de nenhum aluno.

Cada item guarda o custo que o OpenRouter informou (usage.cost), os tokens, as chamadas e o tempo.
Limite: o teste para antes da próxima chamada quando o gasto dele chega em `limite` (padrão US$ 2,
máximo US$ 10). A chamada em curso termina, então ele pode passar do limite pelo custo de uma chamada.
"""

import os
import time

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from . import fila

LIMITE_PADRAO = 2.0
LIMITE_MAXIMO = 10.0
PARTE_DO_TETO = 0.5  # achado B21: o teste usa no máximo metade do teto do dia; a outra metade fica para os alunos


def maximo():
    """Gasto máximo que um teste pode pedir: US$ 10 ou metade do teto do dia, o menor (sem teto: US$ 10)."""
    from .gasto import teto

    t = teto()
    return round(min(LIMITE_MAXIMO, t * PARTE_DO_TETO), 2) if t else LIMITE_MAXIMO


def dia_max():
    """Até onde o gasto do dia pode ir com o teste rodando (None sem teto): metade do teto."""
    from .gasto import teto

    t = teto()
    return round(t * PARTE_DO_TETO, 4) if t else None
NOS_MAXIMO = 5
FOLHAS = ("A", "B", "C")
NOMES = dict(D="Diagnóstica", A="Folha A", B="Folha B", C="Folha C")


def escolher_nos():
    """4 nós variados, sempre os mesmos para dar para comparar testes: camada 1 curto, camada 1 longo,
    camada 2 e camada 3 (longo), de ramos diferentes, sem nó ferramenta."""
    por_id = fila._por_id()
    nos = [n for n in por_id.values() if not n.get("ferramenta")]
    perfis = [
        lambda n: n["camada"] == 1 and n["tempo"] < fila.NO_LONGO,
        lambda n: n["camada"] == 1 and n["tempo"] >= fila.NO_LONGO,
        lambda n: n["camada"] == 2,
        lambda n: n["camada"] == 3 and n["tempo"] >= fila.NO_LONGO,
    ]
    escolhidos, ramos = [], set()
    for perfil in perfis:
        cands = [n for n in nos if perfil(n) and n["id"] not in escolhidos]
        n = next((n for n in cands if n["ramo"] not in ramos), cands[0] if cands else None)
        if n:
            escolhidos.append(n["id"])
            ramos.add(n["ramo"])
    return escolhidos


def nos_da_diagnostica():
    return [i for i, n in fila._por_id().items() if n["camada"] == 1]


def _numero(x, padrao):
    try:
        return float(x)
    except (TypeError, ValueError):
        return padrao


@transaction.atomic
def criar(usuario, limite=LIMITE_PADRAO, nos=None, diagnostica=True, folhas=True):
    """Põe um teste na fila do worker. ValueError se o pedido não cabe."""
    from .models import ItemTesteCusto, TesteCustoIA

    if TesteCustoIA.objects.select_for_update().filter(situacao="rodando").exists():
        raise ValueError("já tem um teste rodando. Espere terminar ou pare o atual")
    if not os.getenv("OPENAI_API_KEY"):
        raise ValueError("a chave da IA não está configurada neste servidor")
    limite = round(_numero(limite, -1), 2)
    teto_teste = maximo()
    if teto_teste < 0.1:
        raise ValueError("o teto de gasto do dia está baixo demais para um teste")
    if not 0.1 <= limite <= teto_teste:
        raise ValueError(f"o gasto máximo vai de US$ 0,10 a US$ {teto_teste:.2f}".replace(".", ","))
    if not (diagnostica or folhas):
        raise ValueError("escolha a diagnóstica, as folhas ou as duas")
    por_id = fila._por_id()
    if folhas:
        if nos is None or nos == []:
            nos = escolher_nos()
        if not isinstance(nos, list):
            raise ValueError("lista de nós fora do formato")
        nos = list(dict.fromkeys(str(i).strip().upper() for i in nos if str(i).strip()))
        fora = [i for i in nos if i not in por_id]
        if fora:
            raise ValueError("nó que não existe no mapa: " + ", ".join(fora[:5]))
        if not 1 <= len(nos) <= NOS_MAXIMO:
            raise ValueError(f"escolha de 1 a {NOS_MAXIMO} nós para as folhas")
    else:
        nos = []
    t = TesteCustoIA.objects.create(criado_por=usuario, limite=limite, nos=nos,
                                    modelo=os.getenv("OPENAI_MODEL", "")[:120])
    itens, k = [], 0
    if diagnostica:
        for i in nos_da_diagnostica():
            k += 1
            itens.append(ItemTesteCusto(teste=t, ordem=k, grupo="diagnostica", no=i, tipo="D"))
    for i in nos:
        for tipo in FOLHAS:
            k += 1
            itens.append(ItemTesteCusto(teste=t, ordem=k, grupo="folhas", no=i, tipo=tipo))
    ItemTesteCusto.objects.bulk_create(itens)
    return t


def parar(t, motivo):
    from .models import ItemTesteCusto

    ItemTesteCusto.objects.filter(teste=t, situacao="pendente").update(situacao="pulado")
    t.situacao, t.motivo, t.terminado = "parado", motivo[:300], timezone.now()
    t.save(update_fields=["situacao", "motivo", "terminado"])


def gasto(t):
    from .models import ItemTesteCusto

    return float(ItemTesteCusto.objects.filter(teste=t).aggregate(s=Sum("custo"))["s"] or 0) + t.custo_etiquetas


def passo():
    """Gera o próximo item do teste que está rodando (worker). Devolve o item ou None se não há o que fazer."""
    from .conferencia import ConferenciaReprovada
    from .gasto import LimiteTesteAtingido, TetoIAAtingido, medir
    from .ia import OpenAIConfigError
    from .models import FolhaGerada, ItemTesteCusto, TesteCustoIA
    from . import folhas

    t = TesteCustoIA.objects.filter(situacao="rodando").order_by("criado").first()
    if not t:
        return None
    # O worker é um só: item em "gerando" aqui é de uma rodada que morreu no meio (deploy, reinício).
    ItemTesteCusto.objects.filter(teste=t, situacao="gerando").update(
        situacao="erro", erro="A geração foi interrompida (o worker reiniciou). O gasto dessa folha não foi medido.")
    item = ItemTesteCusto.objects.filter(teste=t, situacao="pendente").order_by("ordem").first()
    if not item:
        t.situacao, t.terminado = "pronto", timezone.now()
        t.save(update_fields=["situacao", "terminado"])
        return None
    limite = min(float(t.limite), maximo())  # o teto do dia pode ter baixado depois de o teste começar
    ja = gasto(t)
    if ja >= limite:
        parar(t, f"chegou no gasto máximo do teste (US$ {limite:.2f})")
        return None
    item.situacao = "gerando"
    item.save(update_fields=["situacao", "atualizado"])
    inicio, m, etiq = time.time(), None, None
    parar_com = ""
    try:
        with medir(limite, ja, dia_max()) as m:
            folhas.etiquetas_da_folha(item.no)  # gera e guarda as que faltam, como a 1ª folha do nó faria
            etiq = dict(custo=m["custo"], chamadas=m["chamadas"], entrada=m["entrada"], saida=m["saida"])
            f = FolhaGerada(no=item.no, tipo=item.tipo, versao=0, numero=0, etiqueta="", contexto={})
            material = folhas.montar(f)
        item.situacao, item.material = "pronto", material
        item.questoes = sum(len(x["questoes"]) for x in material["listas"])
        item.refeitas = material["conferencia"]["refeitas"]
    except LimiteTesteAtingido as exc:
        if "dia" in str(exc):  # achado B21: a outra metade do teto é dos alunos
            item.situacao, item.erro = "pulado", "Não gerada: o gasto do dia chegou na metade do teto, que é o máximo do teste."
            parar_com = "o gasto do dia chegou na metade do teto (a outra metade fica para os alunos)"
        else:
            item.situacao, item.erro = "pulado", "Não gerada: o teste chegou no gasto máximo."
            parar_com = f"chegou no gasto máximo do teste (US$ {limite:.2f})"
    except TetoIAAtingido:
        item.situacao, item.erro = "pulado", "Não gerada: o teto de gasto do dia foi atingido."
        parar_com = "o teto de gasto da IA do dia foi atingido"
    except OpenAIConfigError:
        item.situacao, item.erro = "pulado", "A chave da IA não está configurada."
        parar_com = "a chave da IA não está configurada"
    except ConferenciaReprovada as exc:
        item.situacao, item.erro = "reprovado", str(exc)[:1500]
    except Exception as exc:
        item.situacao, item.erro = "erro", str(exc)[:1500]
    if m is not None:
        # Se parou ainda nas etiquetas, o gasto todo fica no item.
        etiq = etiq or dict(custo=0.0, chamadas=0, entrada=0, saida=0)
        e_custo, e_cham = etiq["custo"], etiq["chamadas"]
        item.custo = round(m["custo"] - e_custo, 6)
        item.chamadas = m["chamadas"] - e_cham
        item.entrada, item.saida = m["entrada"] - etiq["entrada"], m["saida"] - etiq["saida"]
        item.estimadas = m.get("estimadas", 0)  # caíram antes da resposta: custo estimado (achado V5)
        if e_cham:
            TesteCustoIA.objects.filter(pk=t.pk).update(custo_etiquetas=t.custo_etiquetas + round(e_custo, 6),
                                                        chamadas_etiquetas=t.chamadas_etiquetas + e_cham)
            t.refresh_from_db()
    item.segundos = round(time.time() - inicio, 1)
    item.save()
    if parar_com:
        parar(t, parar_com)
    return item


# Para o admin ---------------------------------------------------------------------------


def _quando(d):
    return timezone.localtime(d).isoformat() if d else None


def _questoes_no_mapa(nos):
    """Quantas questões cada folha original (A, B, C e D) tem somando os nós."""
    from . import folhas

    return {tipo: sum(folhas.quantas(i, tipo) for i in nos) for tipo in ("A", "B", "C", "D")}


def projecao(itens):
    """Custo por questão de cada tipo de folha medido no teste, e quanto sairiam as folhas originais
    (A, B, C e D) do alvo bancário e do mapa inteiro nesse custo. Só com os tipos que o teste mediu."""
    por_tipo = {}
    for it in itens:
        if it.situacao in ("pronto", "reprovado") and it.custo:
            # Reprovada também custou: entra no custo, sem questão aproveitada (o aluno espera outra rodada).
            c = por_tipo.setdefault(it.tipo, dict(custo=0.0, questoes=0, segundos=0.0, folhas=0))
            c["custo"] += it.custo
            c["segundos"] += it.segundos
            c["folhas"] += 1
            c["questoes"] += it.questoes or _quantas(it)
    por_questao = {t: c["custo"] / c["questoes"] for t, c in por_tipo.items() if c["questoes"]}
    if not por_questao:
        return None
    por_id = fila._por_id()
    alvos = {}
    try:
        alvos["Alvo Bancários"] = fila.nos_do_alvo("area-bancos")
    except ValueError:
        pass
    alvos["Mapa inteiro"] = list(por_id)
    saida = []
    for nome, nos in alvos.items():
        q = _questoes_no_mapa(nos)
        tipos = [t for t in ("A", "B", "C", "D") if t in por_questao]
        saida.append(dict(nome=nome, nos=len(nos), tipos=tipos, questoes=sum(q[t] for t in tipos),
                          custo=round(sum(q[t] * por_questao[t] for t in tipos), 2)))
    return dict(
        por_questao={t: round(v, 6) for t, v in por_questao.items()},
        tempo_por_folha={t: round(c["segundos"] / c["folhas"]) for t, c in por_tipo.items() if c["folhas"]},
        alvos=saida,
    )


def _quantas(it):
    from . import folhas

    return folhas.quantas(it.no, it.tipo)


def _item(it, por_id):
    return dict(id=it.pk, grupo=it.grupo, no=it.no, nome_no=por_id.get(it.no, {}).get("nome", ""),
                camada=por_id.get(it.no, {}).get("camada"), tempo_alvo=por_id.get(it.no, {}).get("tempo"),
                tipo=it.tipo, folha=NOMES.get(it.tipo, it.tipo), situacao=it.situacao,
                situacao_nome=it.get_situacao_display(), questoes=it.questoes or _quantas(it),
                custo=round(it.custo, 6), chamadas=it.chamadas, entrada=it.entrada, saida=it.saida,
                segundos=it.segundos, refeitas=it.refeitas, estimadas=it.estimadas, erro=it.erro[:400])


def para_admin(t, com_itens=False):
    if t is None:
        return None
    por_id = fila._por_id()
    itens = list(t.itens.all())
    feitos = [i for i in itens if i.situacao not in ("pendente", "gerando")]
    diag = [i for i in itens if i.grupo == "diagnostica"]
    soma = lambda xs, campo: sum(getattr(x, campo) for x in xs)
    d = dict(
        id=t.pk, situacao=t.situacao, situacao_nome=t.get_situacao_display(), motivo=t.motivo,
        limite=float(t.limite), modelo=t.modelo, criado=_quando(t.criado), terminado=_quando(t.terminado),
        custo=round(soma(itens, "custo") + t.custo_etiquetas, 4), etiquetas=round(t.custo_etiquetas, 4),
        chamadas=soma(itens, "chamadas") + t.chamadas_etiquetas, entrada=soma(itens, "entrada"), saida=soma(itens, "saida"),
        total=len(itens), feitos=len(feitos), gerando=next((f"{i.no} · {NOMES.get(i.tipo, i.tipo)}" for i in itens if i.situacao == "gerando"), ""),
        diagnostica=dict(nos=len(diag), prontos=sum(i.situacao == "pronto" for i in diag),
                         questoes=sum(i.questoes for i in diag if i.situacao == "pronto"),
                         custo=round(soma(diag, "custo"), 4), segundos=round(soma(diag, "segundos")),
                         chamadas=soma(diag, "chamadas"), problemas=sum(i.situacao in ("erro", "reprovado") for i in diag)) if diag else None,
        folhas=[_item(i, por_id) for i in itens if i.grupo == "folhas"],
        projecao=projecao(itens),
    )
    if com_itens:
        d["diagnostica_itens"] = [_item(i, por_id) for i in diag]
    return d


def resumo():
    """Para o card do Início: o último teste e os nós que o próximo usaria."""
    from .models import TesteCustoIA

    por_id = fila._por_id()
    t = TesteCustoIA.objects.order_by("-criado").first()
    return dict(
        ultimo=para_admin(t),
        anteriores=[dict(id=x.pk, criado=_quando(x.criado), situacao_nome=x.get_situacao_display())
                    for x in TesteCustoIA.objects.order_by("-criado")[1:6]],
        padrao=dict(limite=min(LIMITE_PADRAO, maximo()), maximo=maximo(), nos_maximo=NOS_MAXIMO,
                    nos=[dict(id=i, nome=por_id[i]["nome"], camada=por_id[i]["camada"], tempo=por_id[i]["tempo"])
                         for i in escolher_nos()],
                    diagnostica=len(nos_da_diagnostica())),
    )


def material_do_item(it):
    """As questões do item para ler no admin: enunciado, alternativas com a etiqueta de cada erro, gabarito,
    resolução e o que a conferência marcou."""
    m = it.material or {}
    qs = []
    for lista in m.get("listas", []):
        for q in lista.get("questoes", []):
            qs.append(dict(no=q.get("no"), enunciado=q.get("enunciado", ""), opcoes=q.get("opcoes", []),
                           correta=q.get("correta"), etiquetas=q.get("etiquetas", []),
                           resolucao=q.get("resolucao", ""), marcas=q.get("marcas") or {}))
    teoria = next((l.get("teoria") for l in m.get("listas", []) if l.get("teoria")), "")
    return dict(item=_item(it, fila._por_id()), teoria=teoria, questoes=qs, conferencia=m.get("conferencia") or {})
