"""Registro mínimo das contas excluídas (achado V27 da auditoria de 30/12): id antigo, SHA-256 do e-mail com o sal do
servidor e a data, pelo prazo das cópias do banco, para apagar de novo a conta que voltar com uma cópia restaurada."""

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0063_prazos_da_fila_e_custo_estimado"),
    ]

    operations = [
        migrations.CreateModel(
            name="ContaExcluida",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("conta_id", models.PositiveIntegerField(db_index=True, verbose_name="id antigo da conta")),
                ("email_hash", models.CharField(blank=True, db_index=True, max_length=64)),
                ("excluida_em", models.DateTimeField(db_index=True)),
            ],
            options={
                "verbose_name": "conta excluída",
                "verbose_name_plural": "contas excluídas",
                "ordering": ["excluida_em"],
            },
        ),
    ]
