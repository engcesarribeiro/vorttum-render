"""Importa provas bancárias novas (Banrisul, Banese e Banco da Amazônia) com a classificação da régua."""

import hashlib
import json
from pathlib import Path

from django.db import migrations


def _assinatura(q):
    dados = [q.enunciado, q.figura, q.resolucao, q.conteudo,
             float(q.nivel) if q.nivel is not None else None, q.justificativa]
    return hashlib.sha256(json.dumps(dados, sort_keys=True).encode()).hexdigest()


def importar(apps, schema_editor):
    alias = schema_editor.connection.alias

    def db(nome):
        return apps.get_model("core", nome).objects.using(alias)

    docs = json.loads(
        (Path(__file__).resolve().parents[1] / "bancarios_2026.json").read_text(encoding="utf-8")
    )
    for doc in docs:
        concurso, _ = db("Concurso").get_or_create(instituicao=doc["instituicao"], cargo=doc["cargo"])
        edicao, _ = db("Edicao").get_or_create(
            concurso=concurso, edital=doc["edital"], data=doc["data"], banca=doc["banca"]
        )
        caderno, _ = db("Caderno").get_or_create(
            edicao=edicao, codigo=doc["codigo"], versao=doc["versao"],
            defaults=dict(fonte=doc["fonte"], prova=doc["prova"], gabarito=doc["gabarito"],
                          hash_prova=doc["hash_prova"], hash_gabarito=doc["hash_gabarito"],
                          consultado=doc["consultado"]),
        )
        for item in doc["itens"]:
            if db("Referencia").filter(pk=item["id"]).exists():
                continue
            if item["resposta"] not in item["formato"] or item["obtida"] != item["resposta"]:
                raise ValueError(item["id"])
            c = item["classificacao"]
            assunto, _ = db("Assunto").get_or_create(disciplina=item["disciplina"], nome=item["tema"])
            q = db("Questao").create(
                origem="oficial", conteudo=assunto.nome, nivel=item["nivel"],
                enunciado=item["enunciado"], resolucao=item["resolucao"], justificativa=c["justificativa"],
            )
            q.assinatura = _assinatura(q)
            q.save(update_fields=["assinatura"])
            for tipo in ("mecanismos", "dimensoes"):
                for nome in c[tipo]:
                    q.tags.add(db("Tag").get_or_create(tipo=tipo, nome=nome)[0])
            for i, opcao in enumerate(item["opcoes"]):
                db("Alternativa").create(
                    questao=q, ordem=i, texto=opcao, correta=item["resposta"] == item["formato"][i]
                )
            db("Referencia").create(
                id=item["id"], questao=q, caderno=caderno, assunto=assunto, numero=item["numero"],
                pagina=item["pagina"], pontos=item["pontos"], bloco=item["bloco"], resposta=item["resposta"],
                formato=item["formato"], situacao=doc["situacao"], ficha=True, parecer=item["parecer"],
                obtida=item["obtida"], fonte_extra=item["fonte_extra"], tarefa=item["tarefa"], anulada=False,
            )


class Migration(migrations.Migration):
    dependencies = [("core", "0013_reclassificacao")]
    operations = [migrations.RunPython(importar, migrations.RunPython.noop)]
