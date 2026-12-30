"""Comando LaTeX solto no que já está guardado (28/12, print do César: alternativa "\\frac{20}{3}" crua
num treino de PA e PG). A IA às vezes escreve o comando sem \\( \\); a 0040 não pegava esse caso.
Questões, alternativas, teorias, lotes, explicações guiadas e respostas da conversa com a IA ganham
o delimitador em volta do comando (core/latex.embrulhar_comandos). Não chama a IA."""

import hashlib
import json

from django.db import migrations

from core.latex import embrulhar_comandos, garantir_latex_material


def _assinatura(q):
    dados = [q.enunciado, q.figura, q.resolucao, q.conteudo,
             float(q.nivel) if q.nivel is not None else None, q.justificativa]
    return hashlib.sha256(json.dumps(dados, sort_keys=True).encode()).hexdigest()


def converter(apps, schema_editor):
    alias = schema_editor.connection.alias

    def db(nome):
        return apps.get_model("core", nome).objects.using(alias)

    f = embrulhar_comandos
    for q in db("Questao").all().iterator():
        enunciado, resolucao = f(q.enunciado), f(q.resolucao)
        if (enunciado, resolucao) == (q.enunciado, q.resolucao):
            continue
        # A mudança é só de escrita; a assinatura que valia continua valendo.
        assinada = bool(q.assinatura) and q.assinatura == _assinatura(q)
        q.enunciado, q.resolucao = enunciado, resolucao
        campos = {"enunciado": enunciado, "resolucao": resolucao}
        if assinada:
            campos["assinatura"] = _assinatura(q)
        db("Questao").filter(pk=q.pk).update(**campos)
    # Na conversa só as respostas da IA; o que o aluno escreveu fica como ele escreveu.
    for modelo, campo, filtro in (("Alternativa", "texto", {}), ("Lista", "teoria", {}),
                                  ("ExplicacaoGuiada", "texto", {}), ("MensagemConversa", "texto", {"papel": "ia"})):
        for o in db(modelo).filter(**filtro).iterator():
            novo = f(getattr(o, campo))
            if novo != getattr(o, campo):
                db(modelo).filter(pk=o.pk).update(**{campo: novo})
    for lote in db("Lote").all().iterator():
        antes = json.dumps(lote.material, sort_keys=True)
        material = garantir_latex_material(json.loads(antes), f)
        if json.dumps(material, sort_keys=True) != antes:
            db("Lote").filter(pk=lote.pk).update(material=material)


class Migration(migrations.Migration):
    dependencies = [("core", "0047_folha_pedida_por")]
    operations = [migrations.RunPython(converter, migrations.RunPython.noop)]
