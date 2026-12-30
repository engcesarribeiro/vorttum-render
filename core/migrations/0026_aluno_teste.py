from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0025_historico_do_banco")]

    operations = [
        migrations.AddField(
            model_name="aluno",
            name="teste",
            field=models.BooleanField(default=False, help_text="Aluno de teste do admin. Não entra nos números do admin"),
        ),
    ]
