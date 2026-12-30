# Explicação guiada gerada na hora em que o aluno abre a 3ª tentativa, uma por aluno e
# passagem pelo banco (pedido do César, 27/12). As antigas, uma por questão, ficam só no
# histórico; a que ainda estava na fila do worker sai dela para não gastar à toa.

import django.db.models.deletion
from django.db import migrations, models


def tirar_da_fila(apps, schema_editor):
    E = apps.get_model("core", "ExplicacaoGuiada")
    E.objects.filter(duvida__isnull=True, situacao="gerando").update(
        situacao="erro", erro="Substituída pela explicação gerada na hora da 3ª tentativa.")


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0044_editais_pedidos"),
    ]

    operations = [
        migrations.AddField(
            model_name="explicacaoguiada",
            name="duvida",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="explicacoes",
                to="core.duvida",
            ),
        ),
        migrations.AddField(
            model_name="explicacaoguiada",
            name="rodada",
            field=models.DateTimeField(
                blank=True,
                help_text="Duvida.entrou_em quando a explicação foi pedida",
                null=True,
            ),
        ),
        migrations.AlterField(
            model_name="explicacaoguiada",
            name="questao",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name="explicacoes_guiadas",
                to="core.questao",
            ),
        ),
        migrations.RunPython(tirar_da_fila, migrations.RunPython.noop),
    ]
