"""Teste pedido pelo César em 27/12: o treino da questão do curso de Excel e de Libras (80 servidores
de uma prefeitura) com o texto todo em LaTeX, palavra por palavra (core/latex.texto_todo_em_latex).
Só as questões, alternativas e teoria das listas que têm essa questão. O texto original fica guardado
em Estado "teste_texto_latex" para voltar. Não chama a IA."""

import hashlib
import json

from django.db import migrations

from core.latex import texto_todo_em_latex

CHAVE = "teste_texto_latex"


def _assinatura(q):
    dados = [q.enunciado, q.figura, q.resolucao, q.conteudo,
             float(q.nivel) if q.nivel is not None else None, q.justificativa]
    return hashlib.sha256(json.dumps(dados, sort_keys=True).encode()).hexdigest()


def _db(apps, schema_editor):
    alias = schema_editor.connection.alias
    return lambda nome: apps.get_model("core", nome).objects.using(alias)


def converter(apps, schema_editor):
    db = _db(apps, schema_editor)
    if db("Estado").filter(chave=CHAVE).exists():
        return  # já convertido
    alvo = (db("Questao").filter(enunciado__icontains="Excel").filter(enunciado__icontains="Libras")
            .filter(enunciado__icontains="servidores").values_list("pk", flat=True))
    listas = list(db("Lista").filter(posicao__questao_id__in=list(alvo)).distinct())
    if not listas:
        return
    ids = list(db("Posicao").filter(lista__in=listas).values_list("questao_id", flat=True).distinct())
    copia = dict(listas=[l.pk for l in listas], questoes={}, alternativas={}, teorias={})
    for q in db("Questao").filter(pk__in=ids):
        copia["questoes"][str(q.pk)] = dict(enunciado=q.enunciado, resolucao=q.resolucao, assinatura=q.assinatura)
        assinada = bool(q.assinatura) and q.assinatura == _assinatura(q)
        q.enunciado = texto_todo_em_latex(q.enunciado)
        q.resolucao = texto_todo_em_latex(q.resolucao, rico=True)
        campos = dict(enunciado=q.enunciado, resolucao=q.resolucao)
        if assinada:
            campos["assinatura"] = _assinatura(q)
        db("Questao").filter(pk=q.pk).update(**campos)
    for a in db("Alternativa").filter(questao_id__in=ids):
        copia["alternativas"][str(a.pk)] = a.texto
        db("Alternativa").filter(pk=a.pk).update(texto=texto_todo_em_latex(a.texto))
    for l in listas:
        copia["teorias"][str(l.pk)] = l.teoria
        db("Lista").filter(pk=l.pk).update(teoria=texto_todo_em_latex(l.teoria, rico=True))
    db("Estado").create(chave=CHAVE, valor=copia)


def voltar(apps, schema_editor):
    db = _db(apps, schema_editor)
    e = db("Estado").filter(chave=CHAVE).first()
    if not e:
        return
    c = e.valor
    for pk, q in c["questoes"].items():
        db("Questao").filter(pk=int(pk)).update(**q)
    for pk, texto in c["alternativas"].items():
        db("Alternativa").filter(pk=int(pk)).update(texto=texto)
    for pk, teoria in c["teorias"].items():
        db("Lista").filter(pk=int(pk)).update(teoria=teoria)
    e.delete()


class Migration(migrations.Migration):
    dependencies = [("core", "0040_latex_ia")]
    operations = [migrations.RunPython(converter, voltar)]
