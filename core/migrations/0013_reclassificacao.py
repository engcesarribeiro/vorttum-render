"""Aplica a reclassificação com uma casa decimal (core/classificacao.json) ao acervo oficial."""

import hashlib
import json
from pathlib import Path

from django.db import migrations


def _assinatura(q):
    dados = [q.enunciado, q.figura, q.resolucao, q.conteudo,
             float(q.nivel) if q.nivel is not None else None, q.justificativa]
    return hashlib.sha256(json.dumps(dados, sort_keys=True).encode()).hexdigest()


def aplicar(apps, schema_editor):
    alias = schema_editor.connection.alias

    def db(nome):
        return apps.get_model("core", nome).objects.using(alias)

    dados = json.loads(
        (Path(__file__).resolve().parents[1] / "classificacao.json").read_text(encoding="utf-8")
    )["questoes"]
    for ref in db("Referencia").filter(pk__in=list(dados)).select_related("questao"):
        c, q = dados[str(ref.pk)], ref.questao
        assinada = bool(q.assinatura) and q.assinatura == _assinatura(q)
        q.nivel, q.justificativa = c["nivel"], c["justificativa"]
        campos = dict(nivel=q.nivel, justificativa=q.justificativa)
        if assinada:
            campos["assinatura"] = _assinatura(q)
        db("Questao").filter(pk=q.pk).update(**campos)
        antigas = q.tags.filter(tipo__in=["mecanismos", "dimensoes"])
        q.tags.remove(*antigas)
        for tipo in ("mecanismos", "dimensoes"):
            for nome in c[tipo]:
                q.tags.add(db("Tag").get_or_create(tipo=tipo, nome=nome)[0])


class Migration(migrations.Migration):
    dependencies = [("core", "0012_treino_excluido")]
    operations = [migrations.RunPython(aplicar, migrations.RunPython.noop)]
