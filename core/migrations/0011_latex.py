"""Converte para LaTeX o texto já gravado: questões, alternativas, teorias e lotes."""

import hashlib
import json

from django.db import migrations

from core.latex import para_latex


def _material(o):
    if isinstance(o, dict):
        for k, v in o.items():
            if k in ("enunciado", "resolucao", "teoria") and isinstance(v, str):
                o[k] = para_latex(v)
            elif k == "opcoes" and isinstance(v, list):
                o[k] = [para_latex(x) for x in v]
            else:
                _material(v)
    elif isinstance(o, list):
        for x in o:
            _material(x)
    return o


def _assinatura(q):
    dados = [q.enunciado, q.figura, q.resolucao, q.conteudo,
             float(q.nivel) if q.nivel is not None else None, q.justificativa]
    return hashlib.sha256(json.dumps(dados, sort_keys=True).encode()).hexdigest()


def converter(apps, schema_editor):
    alias = schema_editor.connection.alias

    def db(nome):
        return apps.get_model("core", nome).objects.using(alias)

    for q in db("Questao").all().iterator():
        enunciado, resolucao = para_latex(q.enunciado), para_latex(q.resolucao)
        if (enunciado, resolucao) == (q.enunciado, q.resolucao):
            continue
        # A mudança é só de escrita; a análise do par continua valendo.
        assinada = bool(q.assinatura) and q.assinatura == _assinatura(q)
        q.enunciado, q.resolucao = enunciado, resolucao
        campos = {"enunciado": enunciado, "resolucao": resolucao}
        if assinada:
            campos["assinatura"] = _assinatura(q)
        db("Questao").filter(pk=q.pk).update(**campos)
    for a in db("Alternativa").all().iterator():
        texto = para_latex(a.texto)
        if texto != a.texto:
            db("Alternativa").filter(pk=a.pk).update(texto=texto)
    for l in db("Lista").all().iterator():
        teoria = para_latex(l.teoria)
        if teoria != l.teoria:
            db("Lista").filter(pk=l.pk).update(teoria=teoria)
    for lote in db("Lote").all().iterator():
        antes = json.dumps(lote.material, sort_keys=True)
        material = _material(json.loads(antes))
        if json.dumps(material, sort_keys=True) != antes:
            db("Lote").filter(pk=lote.pk).update(material=material)


class Migration(migrations.Migration):
    dependencies = [("core", "0010_treino_livre")]
    operations = [migrations.RunPython(converter, migrations.RunPython.noop)]
