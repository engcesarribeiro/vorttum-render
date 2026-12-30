import json
from pathlib import Path

from django.db import migrations, models


def marcar(apps, schema_editor):
    """As provas do concursos.json sem dia conhecido (7 da IBFC) mostram só o ano."""
    Edicao = apps.get_model("core", "Edicao")
    arquivo = Path(__file__).resolve().parent.parent / "concursos.json"
    for doc in json.loads(arquivo.read_text(encoding="utf-8")):
        if doc.get("data_so_ano"):
            Edicao.objects.using(schema_editor.connection.alias).filter(
                edital=doc["edital"], concurso__instituicao=doc["instituicao"], concurso__cargo=doc["cargo"]
            ).update(so_ano=True)


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0064_contas_excluidas"),
    ]

    operations = [
        migrations.AddField(
            model_name="edicao",
            name="so_ano",
            field=models.BooleanField(db_default=False, default=False),
        ),
        migrations.RunPython(marcar, migrations.RunPython.noop),
    ]
