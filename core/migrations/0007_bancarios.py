import json
from pathlib import Path
from django.db import migrations


def importar(apps, schema_editor):
    def db(nome):
        return apps.get_model("core", nome).objects.using(schema_editor.connection.alias)

    raiz = Path(__file__).resolve().parents[1]
    for item in json.loads((raiz / "bb_v1.json").read_text(encoding="utf-8"))["questoes"]:
        db("Referencia").filter(pk=item["id"]).update(
            bloco=item["disciplina"], resposta=item["resposta"] or "",
            obtida=item["resposta"] or "", parecer="anulada" if item["anulada"] else "analisada"
        )
    for antiga in db("Referencia").filter(anulada=True, ficha=False):
        antiga.questao.tags.clear()
    for doc in json.loads((raiz / "bancarios.json").read_text(encoding="utf-8")):
        concurso, _ = db("Concurso").get_or_create(
            instituicao=doc.pop("instituicao"), cargo=doc.pop("cargo")
        )
        edicao, _ = db("Edicao").get_or_create(
            concurso=concurso, edital=doc.pop("edital"),
            data=doc.pop("data"), banca=doc.pop("banca")
        )
        itens, situacao = doc.pop("itens"), doc.pop("situacao")
        caderno, _ = db("Caderno").get_or_create(edicao=edicao, **doc)
        for item in itens:
            if db("Referencia").filter(pk=item["id"]).exists():
                continue
            assunto, _ = db("Assunto").get_or_create(
                disciplina=item.pop("disciplina"), nome=item.pop("tema")
            )
            opcoes = item.pop("opcoes")
            resposta = item["resposta"]
            if bool(resposta) == item["anulada"] or (resposta and resposta not in item["formato"]):
                raise ValueError(item["id"])
            if not item["enunciado"].strip() or not item["resolucao"].strip():
                raise ValueError(item["id"])
            if item["nivel"] is not None and (not resposta or resposta != item["obtida"] or item["parecer"]!="analisada"):
                raise ValueError(item["id"])
            q = db("Questao").create(
                origem="oficial", conteudo=assunto.nome, nivel=item.pop("nivel"),
                enunciado=item.pop("enunciado"), resolucao=item.pop("resolucao")
            )
            for nome in ("mecanismo", "dimensao"):
                tipo = "mecanismos" if nome == "mecanismo" else "dimensoes"
                valor = item.pop(nome)
                if valor and q.nivel is not None:
                    q.tags.add(db("Tag").get_or_create(tipo=tipo, nome=valor)[0])
            for i, opcao in enumerate(opcoes):
                db("Alternativa").create(
                    questao=q, ordem=i, texto=opcao, correta=resposta == item["formato"][i]
                )
            db("Referencia").create(
                questao=q, caderno=caderno, assunto=assunto, ficha=True, situacao=situacao, **item
            )


class Migration(migrations.Migration):
    dependencies = [("core", "0006_detalhes")]
    operations = [migrations.RunPython(importar)]
