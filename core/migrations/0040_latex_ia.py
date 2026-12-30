"""Converte o texto já guardado que a IA escreveu sem LaTeX (x², 3 × 4, $x$): questões, alternativas,
teorias e lotes. Mesma conversão que o app passou a fazer em todo material novo (core/latex.garantir_latex).
Texto que já tem \\( ou \\[ fica igual. Não chama a IA."""

import hashlib
import json

from django.db import migrations

from core.latex import garantir_latex, garantir_latex_material


def _assinatura(q):
    dados = [q.enunciado, q.figura, q.resolucao, q.conteudo,
             float(q.nivel) if q.nivel is not None else None, q.justificativa]
    return hashlib.sha256(json.dumps(dados, sort_keys=True).encode()).hexdigest()


def converter(apps, schema_editor):
    alias = schema_editor.connection.alias

    def db(nome):
        return apps.get_model("core", nome).objects.using(alias)

    for q in db("Questao").all().iterator():
        enunciado, resolucao = garantir_latex(q.enunciado), garantir_latex(q.resolucao)
        if (enunciado, resolucao) == (q.enunciado, q.resolucao):
            continue
        # A mudança é só de escrita; a assinatura que valia continua valendo.
        assinada = bool(q.assinatura) and q.assinatura == _assinatura(q)
        q.enunciado, q.resolucao = enunciado, resolucao
        campos = {"enunciado": enunciado, "resolucao": resolucao}
        if assinada:
            campos["assinatura"] = _assinatura(q)
        db("Questao").filter(pk=q.pk).update(**campos)
    for a in db("Alternativa").all().iterator():
        texto = garantir_latex(a.texto)
        if texto != a.texto:
            db("Alternativa").filter(pk=a.pk).update(texto=texto)
    for l in db("Lista").all().iterator():
        teoria = garantir_latex(l.teoria)
        if teoria != l.teoria:
            db("Lista").filter(pk=l.pk).update(teoria=teoria)
    for lote in db("Lote").all().iterator():
        antes = json.dumps(lote.material, sort_keys=True)
        material = garantir_latex_material(json.loads(antes))
        if json.dumps(material, sort_keys=True) != antes:
            db("Lote").filter(pk=lote.pk).update(material=material)


class Migration(migrations.Migration):
    dependencies = [("core", "0039_movimento_no_campos_maiores")]
    operations = [migrations.RunPython(converter, migrations.RunPython.noop)]
