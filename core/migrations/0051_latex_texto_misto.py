"""Conta solta ao lado de uma fórmula pronta (28/12, print do César no banco de questões: "Que valor de k
torna 1000·exp(kx) e \\(10^{2x+3}\\) iguais para todo x?"). Até aqui, texto que já tinha algum \\( não
passava pela conversão, então "1000·exp(kx)", "k" e "x" ficavam como texto ao lado da fórmula.
Agora a conversão (core/latex.garantir_latex) trata o texto fora das fórmulas e, quando o texto tem
fórmula, a letra solta que é variável também vira fórmula. Questões (do banco e da IA), alternativas,
teorias e lotes. Não chama a IA."""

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
    for modelo, campo in (("Alternativa", "texto"), ("Lista", "teoria")):
        for o in db(modelo).all().iterator():
            novo = garantir_latex(getattr(o, campo))
            if novo != getattr(o, campo):
                db(modelo).filter(pk=o.pk).update(**{campo: novo})
    for lote in db("Lote").all().iterator():
        antes = json.dumps(lote.material, sort_keys=True)
        material = garantir_latex_material(json.loads(antes))
        if json.dumps(material, sort_keys=True) != antes:
            db("Lote").filter(pk=lote.pk).update(material=material)


class Migration(migrations.Migration):
    dependencies = [("core", "0050_simulado")]
    operations = [migrations.RunPython(converter, migrations.RunPython.noop)]
