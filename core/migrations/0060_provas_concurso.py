"""Provas de concurso público no banco (core/concursos.json): 31 provas oficiais, 276 questões de Matemática e RL."""

from django.db import migrations


def importar(apps, schema_editor):
    from core.importar_concursos import importar as rodar

    rodar(apps, schema_editor)


class Migration(migrations.Migration):
    dependencies = [("core", "0059_juntar_nos_352n")]
    operations = [migrations.RunPython(importar, migrations.RunPython.noop)]
