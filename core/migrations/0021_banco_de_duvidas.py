from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


def preencher(apps, schema_editor):
    """Monta o Banco de Dúvidas com as respostas que os alunos já entregaram, na ordem em que aconteceram.

    Mesma regra de core/duvidas.py: errou ou "Não sei" entra (ou volta); acertou sai como resolvida;
    em branco ou pulada não muda nada.
    """
    Resposta = apps.get_model("core", "Resposta")
    Duvida = apps.get_model("core", "Duvida")
    banco = {}
    respostas = (
        Resposta.objects.select_related("tentativa", "posicao", "alternativa")
        .order_by("tentativa__criada", "tentativa_id", "posicao__ordem")
    )
    for r in respostas.iterator():
        alt = r.alternativa
        if alt is None and r.estado != "Não sei":
            continue
        chave = (r.tentativa.aluno_id, r.posicao.questao_id)
        d = banco.get(chave)
        quando = r.tentativa.criada
        if alt is not None and alt.correta:
            if d:
                if d["situacao"] == "aberta":
                    d.update(situacao="resolvida", resolvida_em=quando)
                d["acertos_seguidos"] += 1
            continue
        if d is None:
            banco[chave] = dict(situacao="aberta", resolvida_em=None, entrou_em=quando, origem_id=r.pk,
                                vezes=1, acertos_seguidos=0)
        else:
            if d["situacao"] == "resolvida":
                d.update(situacao="aberta", resolvida_em=None, entrou_em=quando, origem_id=r.pk, vezes=d["vezes"] + 1)
            d["acertos_seguidos"] = 0
    Duvida.objects.bulk_create(
        [Duvida(aluno_id=a, questao_id=q, **d) for (a, q), d in banco.items()], batch_size=500
    )


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0020_guardrails"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Duvida",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("situacao", models.CharField(choices=[("aberta", "Em dúvida"), ("resolvida", "Resolvida")], default="aberta", max_length=10)),
                ("entrou_em", models.DateTimeField(help_text="Última vez que a questão entrou no banco")),
                ("vezes", models.PositiveSmallIntegerField(default=1, help_text="Quantas vezes entrou no banco (recaídas)")),
                ("tentativas", models.PositiveIntegerField(default=0, help_text="Vezes que o aluno refez a questão dentro do banco")),
                ("acertos_seguidos", models.PositiveSmallIntegerField(default=0, help_text="Para a revisão espaçada (fase 3)")),
                ("auxilio", models.PositiveSmallIntegerField(default=0, help_text="Degrau da escada de auxílio (fase 2): 0 sem ajuda, 1 raciocínio guiado, 2 resolução completa")),
                ("resolvida_em", models.DateTimeField(blank=True, null=True)),
                ("atualizada", models.DateTimeField(auto_now=True)),
                ("aluno", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="duvidas", to=settings.AUTH_USER_MODEL)),
                ("origem", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="+", to="core.resposta")),
                ("questao", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="duvidas", to="core.questao")),
            ],
            options={
                "verbose_name": "dúvida",
                "verbose_name_plural": "Banco de Dúvidas",
                "ordering": ["entrou_em"],
                "indexes": [models.Index(fields=["aluno", "situacao"], name="duvida_aluno_situacao")],
                "constraints": [models.UniqueConstraint(fields=("aluno", "questao"), name="uma_duvida_por_questao")],
            },
        ),
        migrations.CreateModel(
            name="RefacaoDuvida",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("acertou", models.BooleanField()),
                ("nao_sei", models.BooleanField(default=False)),
                ("segundos", models.PositiveIntegerField(default=0)),
                ("auxilio", models.PositiveSmallIntegerField(default=0, help_text="Degrau da escada usado nesta tentativa (fase 2)")),
                ("viu_resolucao", models.BooleanField(default=False)),
                ("criada", models.DateTimeField(auto_now_add=True)),
                ("alternativa", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to="core.alternativa")),
                ("duvida", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="refacoes", to="core.duvida")),
            ],
            options={
                "verbose_name": "refação de dúvida",
                "verbose_name_plural": "refações de dúvidas",
                "ordering": ["criada"],
            },
        ),
        migrations.RunPython(preencher, migrations.RunPython.noop),
    ]
