import json
from pathlib import Path
from django.db import migrations


def importar(apps, schema_editor):
    def tabela(nome):
        return apps.get_model("core", nome).objects.using(
            schema_editor.connection.alias
        )

    dados = json.loads(
        (Path(__file__).resolve().parents[1] / "bb_v1.json").read_text(encoding="utf-8")
    )
    concurso, _ = tabela("Concurso").get_or_create(
        instituicao=dados["instituicao"], cargo=dados["cargo"]
    )
    docs = {}
    for d in dados["fontes"]:
        ano, codigo = d["caderno"].split()
        ed, _ = tabela("Edicao").get_or_create(
            concurso=concurso,
            edital=d["edital"],
            banca=dados["banca"],
            data={"2021": "2021-09-26", "2023": "2023-04-23"}[ano],
        )
        docs[d["caderno"]], _ = tabela("Caderno").get_or_create(
            edicao=ed,
            codigo=codigo,
            versao=dados["versao_gabarito"],
            fonte=d["fonte"],
            prova=d["prova"],
            gabarito=d["gabarito"],
            hash_prova=d["sha256"][0],
            hash_gabarito=d["sha256"][1],
            consultado=dados["consulta"],
        )
    for r in dados["questoes"]:
        if tabela("Referencia").filter(pk=r["id"]).exists():
            continue
        if (
            len(set(r["opcoes"])) != 5
            or (r["anulada"] and (r["resposta"] or r["nivel_estimado"] is not None))
            or (
                not r["anulada"]
                and (r["resposta"] not in list("ABCDE") or r["nivel_estimado"] is None)
            )
        ):
            raise ValueError(r["id"])
        tema, _ = tabela("Assunto").get_or_create(
            disciplina=r["disciplina"], nome=r["tema"]
        )
        q = tabela("Questao").create(
            origem="oficial",
            conteudo=tema.nome,
            nivel=r["nivel_estimado"],
            enunciado=r["enunciado"],
            resolucao=r["resolucao"],
        )
        for chave in ["mecanismo", "dimensao"]:
            tipo = "mecanismos" if chave == "mecanismo" else "dimensoes"
            q.tags.add(tabela("Tag").get_or_create(tipo=tipo, nome=r[chave])[0])
        for i, op in enumerate(r["opcoes"]):
            tabela("Alternativa").create(
                questao=q, ordem=i, texto=op, correta=r["resposta"] == "ABCDE"[i]
            )
        tabela("Referencia").create(
            id=r["id"],
            questao=q,
            caderno=docs[r["caderno"]],
            assunto=tema,
            numero=r["numero"],
            pagina=r["pagina"],
            pontos=dados["pontos_por_item"],
            tarefa=r["tarefa"],
            anulada=r["anulada"],
        )


class Migration(migrations.Migration):
    dependencies = [("core", "0003_acervo")]
    operations = [migrations.RunPython(importar)]
