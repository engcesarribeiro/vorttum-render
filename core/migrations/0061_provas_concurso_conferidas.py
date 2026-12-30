"""Provas de concurso conferidas contra a imagem da prova oficial (30/12, César: "Recupere as 27").

Entram 30 questões que tinham ficado de fora (29 relidas, figuras descritas em texto, mais a P13 24 que faltava;
2 delas anuladas pela banca) e 5 das 276 já importadas têm o texto corrigido (Petrobras 822 itens 24 e 30,
PF 2018 itens 21 a 23). Gabaritos iguais. Continuam fora 2 de gabarito duvidoso (banco-questoes/importar/pendentes.json).
"""

from django.db import migrations


def rodar(apps, schema_editor):
    from core.importar_concursos import corrigir, importar

    corrigir(apps, schema_editor)
    importar(apps, schema_editor)


class Migration(migrations.Migration):
    dependencies = [("core", "0060_provas_concurso")]
    operations = [migrations.RunPython(rodar, migrations.RunPython.noop)]
