"""ITA no banco: Matemática completa de 2010 a 2027, com anuladas, figuras e discursivas (core/ita.json)."""

from django.db import migrations


def importar(apps, schema_editor):
    from core.importar_ita import importar as rodar

    rodar(apps, schema_editor)


class Migration(migrations.Migration):
    dependencies = [("core", "0028_provas_ita")]
    operations = [migrations.RunPython(importar, migrations.RunPython.noop)]
