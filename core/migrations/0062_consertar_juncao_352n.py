"""Conserta o que a junção de nós do mapa 352n (migração 0059) deixou para trás (quinta auditoria de 30/12, tarde).

- Achado V4: quem estava no A15 com a RX do D12 pedida (D12 era pré-requisito do A15 no 352m) ficou, depois da troca
  A15 → D12, com o D12 esperando ele mesmo para sempre. Aqui, em todo nó de aluno: sai de passos a espera ou RX do
  próprio nó, sai o próprio nó do rx_ja e some o pedido de RX feito por ele mesmo. Com os passos vazios, o nó segue
  para a próxima tentativa (o travado sem ajuda volta com a P3 ao montar a sessão, em core/sessao.consertar_passos,
  que também trata esses passos como vencidos).
- Achado V18: o nó que ficou e não está dominado (ou está dominado noutro grupo) sai da lista do grupo de revisão do
  nível, como em _refazer_c; antes a revisão do nível trazia questões de um nó que o aluno ainda estudava.
- Observação do achado V4: as alternativas de questões de outros nós com etiqueta do nó que saiu (A15-a, X39-b,
  A20-c) passam para o nó que ficou (D12-a...), para a regra de falha achar o dono certo (antes, A15 não está no
  mapa e o erro virava "espalhado"). Se o nó que ficou não tem a mesma letra, vai a primeira etiqueta dele.
"""

from django.db import migrations

JUNTA = {"A15": "D12", "X39": "X38", "A20": "X20"}


def consertar(apps, schema_editor):
    NoAluno = apps.get_model("core", "NoAluno")
    GrupoRevisao = apps.get_model("core", "GrupoRevisao")
    Alternativa = apps.get_model("core", "Alternativa")
    EtiquetasNo = apps.get_model("core", "EtiquetasNo")

    for n in NoAluno.objects.iterator():
        mud = []
        passos = [p for p in (n.passos or []) if not (isinstance(p, dict) and p.get("no") == n.no
                                                      and p.get("tipo") in ("espera", "RX"))]
        if passos != (n.passos or []):
            n.passos = passos
            mud.append("passos")
        if n.no in (n.rx_ja or []):
            n.rx_ja = [i for i in n.rx_ja if i != n.no]
            mud.append("rx_ja")
        if n.rx_pedida_por == n.no:
            n.rx_pendente, n.rx_pedida_por = False, ""
            mud += ["rx_pendente", "rx_pedida_por"]
        if mud:
            n.save(update_fields=mud)

    ficam = set(JUNTA.values())
    for g in GrupoRevisao.objects.iterator():
        de_fora = [i for i in g.nos if i in ficam]
        if not de_fora:
            continue
        ok = set(NoAluno.objects.filter(aluno_id=g.aluno_id, no__in=de_fora, situacao="dominado", grupo_id=g.pk)
                 .values_list("no", flat=True))
        nos = [i for i in g.nos if i not in ficam or i in ok]
        if nos != g.nos:
            g.nos = nos
            g.save(update_fields=["nos"])

    for velho, fica in JUNTA.items():
        e = EtiquetasNo.objects.filter(no=fica).first()
        codigos = [x.get("codigo") for x in (e.etiquetas if e else []) if isinstance(x, dict) and x.get("codigo")]
        for a in Alternativa.objects.filter(etiqueta__startswith=velho + "-").exclude(questao__no__in=list(JUNTA)):
            novo = fica + a.etiqueta[len(velho):]
            if codigos and novo not in codigos:
                novo = codigos[0]
            a.etiqueta = novo
            a.save(update_fields=["etiqueta"])


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0061_provas_concurso_conferidas"),
    ]

    operations = [
        migrations.RunPython(consertar, migrations.RunPython.noop),
    ]
