import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0042_volta_texto_latex"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="RespostaMetodo",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("certo", models.BooleanField(help_text="Marcou a alternativa certa (mesmo fora do tempo)")),
                ("segundos", models.PositiveIntegerField(default=0)),
                ("no", models.CharField(blank=True, max_length=10)),
                ("origem", models.CharField(choices=[("folha", "Folha"), ("revisao", "Revisão"), ("prova", "Diagnóstica ou teste")], max_length=10)),
                ("rotulo", models.CharField(help_text="Nome da entrega no Desempenho", max_length=120)),
                ("entrega", models.CharField(db_index=True, max_length=40)),
                ("viu_gabarito", models.BooleanField(default=False, help_text="O app mostrou o gabarito e a resolução depois da entrega")),
                ("criada", models.DateTimeField(auto_now_add=True)),
                ("alternativa", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="+", to="core.alternativa")),
                ("aluno", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="respostas_metodo", to=settings.AUTH_USER_MODEL)),
                ("questao", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="+", to="core.questao")),
            ],
            options={
                "verbose_name": "resposta no método",
                "verbose_name_plural": "respostas no método",
                "ordering": ["criada", "pk"],
                "indexes": [models.Index(fields=["aluno", "questao"], name="respmet_aluno_questao")],
            },
        ),
    ]
