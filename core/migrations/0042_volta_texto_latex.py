"""César viu o teste da 0041 no celular (27/12) e pediu: "Volta ao original". Devolve o texto
guardado em Estado "teste_texto_latex" ao treino do Excel e Libras. O texto todo em LaTeX
não vai para o resto do app."""

import importlib

from django.db import migrations


def voltar(apps, schema_editor):
    importlib.import_module("core.migrations.0041_teste_texto_latex").voltar(apps, schema_editor)


class Migration(migrations.Migration):
    dependencies = [("core", "0041_teste_texto_latex")]
    operations = [migrations.RunPython(voltar, migrations.RunPython.noop)]
