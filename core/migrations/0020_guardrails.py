from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0019_aceite_termos"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Limite",
            fields=[
                ("chave", models.CharField(max_length=200, primary_key=True, serialize=False)),
                ("contagem", models.PositiveIntegerField(default=0)),
                ("inicio", models.DateTimeField()),
            ],
        ),
        migrations.CreateModel(
            name="ReporteErro",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("comentario", models.CharField(blank=True, max_length=500)),
                (
                    "situacao",
                    models.CharField(
                        choices=[
                            ("pendente", "Pendente"),
                            ("confirmado", "Erro confirmado (fica fora)"),
                            ("descartado", "Sem erro (voltou aos alunos)"),
                        ],
                        default="pendente",
                        max_length=12,
                    ),
                ),
                ("criado", models.DateTimeField(auto_now_add=True)),
                ("revisado_em", models.DateTimeField(blank=True, null=True)),
                (
                    "aluno",
                    models.ForeignKey(
                        blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL
                    ),
                ),
                (
                    "questao",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE, related_name="reportes", to="core.questao"
                    ),
                ),
                (
                    "revisado_por",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="reportes_revisados",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "verbose_name": "reporte de erro",
                "verbose_name_plural": "reportes de erro",
                "ordering": ["-criado"],
                "constraints": [models.UniqueConstraint(fields=("aluno", "questao"), name="um_reporte_por_aluno")],
            },
        ),
    ]
