# Catálogo v2 da régua (k 20): nova marca "catalogo_v2" em Questao.regua. Só muda as opções do campo.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0032_conversa_ia"),
    ]

    operations = [
        migrations.AlterField(
            model_name="questao",
            name="regua",
            field=models.CharField(
                blank=True,
                choices=[
                    ("", "Antiga (6 critérios)"),
                    ("convertida", "Convertida da antiga"),
                    ("medida", "Medida pelas 8 dimensões (20/12)"),
                    ("catalogo", "Medida pelo catálogo v1 (k 25)"),
                    ("catalogo_v2", "Medida pelo catálogo v2 (k 20)"),
                ],
                default="",
                max_length=20,
                verbose_name="Régua",
            ),
        ),
    ]
