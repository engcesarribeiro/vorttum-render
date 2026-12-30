"""Mapa 352n (30/12/2026, César: "Aplicar e publicar"): 3 pares de nós com o mesmo erro típico viram um nó só.

A15 entra no D12, X39 entra no X38 e A20 entra no X20. Os dados dos alunos que apontavam para o nó que sai passam
para o que fica: estado do nó, histórico, respostas (Desempenho), grupos de revisão, diagnósticas, desvios da regra
de falha, treinos livres e pedidos de edital. Quando o aluno tem estado nos dois nós, fica o menos adiantado
(o nó novo cobre os dois erros, então ele só conta como dominado se os dois estavam). Folha aberta do nó que sai
é descartada (o aluno abre a do nó que fica). Folhas, questões, etiquetas e teoria do nó que sai ficam guardadas
como estão: não entram mais em folha nova porque o nó saiu do mapa.
"""

from django.db import migrations

JUNTA = {"A15": "D12", "X39": "X38", "A20": "X20"}
ORDEM = {"nao_feito": 0, "andamento": 1, "travado": 1, "dominado": 2}


def _troca(v):
    """Troca, em qualquer JSON, o id que sai pelo que fica (strings exatas), sem repetir item de lista."""
    if isinstance(v, str):
        return JUNTA.get(v, v)
    if isinstance(v, list):
        out = []
        for x in (_troca(y) for y in v):
            if isinstance(x, str) and x in out:
                continue
            out.append(x)
        return out
    if isinstance(v, dict):
        return {JUNTA.get(k, k): _troca(x) for k, x in v.items()}
    return v


def _json(model, *campos):
    for obj in model.objects.iterator():
        mud = [c for c in campos if _troca(getattr(obj, c)) != getattr(obj, c)]
        for c in mud:
            setattr(obj, c, _troca(getattr(obj, c)))
        if mud:
            obj.save(update_fields=mud)


def juntar(apps, schema_editor):
    NoAluno = apps.get_model("core", "NoAluno")
    velhos = list(JUNTA)
    for n in NoAluno.objects.filter(no__in=velhos):
        fica = JUNTA[n.no]
        outro = NoAluno.objects.filter(aluno_id=n.aluno_id, no=fica).first()
        if outro is None:
            n.no = fica
            n.save(update_fields=["no"])
        elif ORDEM.get(n.situacao, 0) < ORDEM.get(outro.situacao, 0):
            outro.delete()
            n.no = fica
            n.save(update_fields=["no"])
        else:
            n.delete()
    for n in NoAluno.objects.all().iterator():
        mud = []
        if n.rx_pedida_por in JUNTA:
            n.rx_pedida_por = JUNTA[n.rx_pedida_por]
            mud.append("rx_pedida_por")
        for c in ("passos", "rx_ja"):
            if _troca(getattr(n, c)) != getattr(n, c):
                setattr(n, c, _troca(getattr(n, c)))
                mud.append(c)
        if mud:
            n.save(update_fields=mud)
    for nome in ("MovimentoNo", "RespostaMetodo"):
        m = apps.get_model("core", nome)
        for velho, fica in JUNTA.items():
            m.objects.filter(no=velho).update(no=fica)
    _json(apps.get_model("core", "MapaAluno"), "nos")
    _json(apps.get_model("core", "GrupoRevisao"), "nos")
    _json(apps.get_model("core", "Diagnostica"), "itens", "resultado")
    _json(apps.get_model("core", "TreinoLivre"), "pedido")
    _json(apps.get_model("core", "PedidoEdital"), "nos")
    FolhaAberta = apps.get_model("core", "FolhaAberta")
    for f in FolhaAberta.objects.all():
        if any(p in JUNTA for p in f.chave.split(":")):
            f.delete()


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0058_quarta_auditoria"),
    ]

    operations = [
        migrations.RunPython(juntar, migrations.RunPython.noop),
    ]
