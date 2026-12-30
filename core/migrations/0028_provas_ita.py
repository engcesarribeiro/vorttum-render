"""Questões objetivas de Matemática do ITA no banco compartilhado (core/importar_ita.py, core/ita.json)."""

from django.db import migrations


def importar(apps, schema_editor):
    from core.importar_ita import importar as rodar

    rodar(apps, schema_editor)


class Migration(migrations.Migration):
    dependencies = [("core", "0027_regua_0_a_10")]
    operations = [migrations.RunPython(importar, migrations.RunPython.noop)]
