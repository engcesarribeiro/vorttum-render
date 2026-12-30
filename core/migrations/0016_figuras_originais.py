"""Figuras originais das provas (recortes em 400 dpi, sem reconstrução) e duas questões que dependiam delas.

Basa 2024 Q39 (alternativas são gráficos de setores) e Banese 2021 item 92 (gráfico de D e R) entram no acervo
pelo mesmo importador da 0014. Também corrige a página dos itens do Banese, que estavam com 0.
"""

import importlib
import json
from pathlib import Path

from django.db import migrations

PAGINAS_BANESE = {**{n: 5 for n in (83, 84, 85)}, **{n: 6 for n in range(86, 103)}, **{n: 7 for n in range(103, 107)}}


def aplicar(apps, schema_editor):
    alias = schema_editor.connection.alias

    def db(nome):
        return apps.get_model("core", nome).objects.using(alias)

    importlib.import_module("core.migrations.0014_provas_2026").importar(apps, schema_editor)

    for ref in db("Referencia").filter(caderno__edicao__concurso__instituicao="Banese", pagina=0):
        if ref.numero in PAGINAS_BANESE:
            db("Referencia").filter(pk=ref.pk).update(pagina=PAGINAS_BANESE[ref.numero])

    figuras = json.loads((Path(__file__).resolve().parents[1] / "figuras.json").read_text(encoding="utf-8"))
    refs = {str(r.pk): r.questao_id for r in db("Referencia").filter(pk__in=[f["referencia"] for f in figuras])}
    faltando = {f["referencia"] for f in figuras} - set(refs)
    if faltando:
        raise ValueError(f"Referências sem questão: {sorted(faltando)}")
    for f in figuras:
        db("Imagem").update_or_create(
            questao_id=refs[f["referencia"]], ordem=f["ordem"],
            defaults=dict(alvo=f["alvo"], arquivo=f["arquivo"], largura=f["largura"], altura=f["altura"],
                          legenda=f["legenda"], origem=f["origem"], pagina=f["pagina"], dpi=f["dpi"],
                          sha256=f["sha256"]),
        )


class Migration(migrations.Migration):
    dependencies = [("core", "0015_imagens")]
    operations = [migrations.RunPython(aplicar, migrations.RunPython.noop)]
