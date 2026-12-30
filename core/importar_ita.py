"""Importa as provas do ITA (core/ita.json) para o banco de questões compartilhado.

Pedido do César (20/12): todas as questões de Matemática do ITA de 2010 em diante no banco, junto com as bancárias,
sem separar por aplicação. O JSON é montado fora do app: enunciado transcrito da prova oficial,
resolução própria, letra conferida com o gabarito oficial do ITA e nível medido na régua de 0 a 10
(régua extinta em 26/12; o nível fica guardado). Entram testes (5 alternativas), discursivas (formato vazio, sem alternativas, com a
resposta na resolução) e questões anuladas pelo ITA (anulada, sem alternativa correta). Figuras são
recortes da prova original (dist/figuras/), como as das provas bancárias.

Idempotente: questão cuja Referencia (id fixo) já existe é pulada (só a página é atualizada). Caderno que
já existe recebe os links da prova e do gabarito oficiais. Assim, prova nova no JSON entra com uma migração que chama `importar` de novo.
"""

import hashlib
import json
from pathlib import Path


def _assinatura(q):
    dados = [q.enunciado, q.figura, q.resolucao, q.conteudo,
             float(q.nivel) if q.nivel is not None else None, q.justificativa]
    return hashlib.sha256(json.dumps(dados, sort_keys=True).encode()).hexdigest()


def _conferir(item):
    if item["formato"] == "":
        ok = not item["opcoes"] and item["resposta"] == "" and not item["anulada"]
    elif item["anulada"]:
        ok = len(item["opcoes"]) == 5 and item["resposta"] == ""
    else:
        ok = (len(item["opcoes"]) == 5 and item["resposta"] in item["formato"]
              and item["obtida"] == item["resposta"])
    if not ok:
        raise ValueError(item["id"])


def importar(apps, schema_editor, arquivo=None):
    alias = schema_editor.connection.alias

    def db(nome):
        return apps.get_model("core", nome).objects.using(alias)

    arquivo = arquivo or Path(__file__).resolve().parent / "ita.json"
    for doc in json.loads(Path(arquivo).read_text(encoding="utf-8")):
        concurso, _ = db("Concurso").get_or_create(instituicao=doc["instituicao"], cargo=doc["cargo"])
        edicao, _ = db("Edicao").get_or_create(
            concurso=concurso, edital=doc["edital"], data=doc["data"], banca=doc["banca"]
        )
        caderno, novo = db("Caderno").get_or_create(
            edicao=edicao, codigo=doc["codigo"], versao=doc["versao"],
            defaults=dict(fonte=doc["fonte"], prova=doc["prova"], gabarito=doc["gabarito"],
                          hash_prova="", hash_gabarito="", consultado=doc["consultado"]),
        )
        if not novo:
            campos = {k: doc[k] for k in ("prova", "gabarito", "fonte") if getattr(caderno, k) != doc[k]}
            if campos:  # dez/2026: links e páginas passaram a apontar para a prova oficial do ITA
                db("Caderno").filter(pk=caderno.pk).update(**campos)
        for item in doc["itens"]:
            if db("Referencia").filter(pk=item["id"]).exists():
                db("Referencia").filter(pk=item["id"]).exclude(pagina=item["pagina"]).update(pagina=item["pagina"])
                continue
            _conferir(item)
            disciplina = item.get("disciplina", "Matemática")
            assunto, _ = db("Assunto").get_or_create(disciplina=disciplina, nome=item["tema"])
            q = db("Questao").create(
                origem="oficial", conteudo=assunto.nome, nivel=item["nivel"], notas=item["notas"],
                regua="medida", enunciado=item["enunciado"], resolucao=item["resolucao"],
                justificativa=item["justificativa"],
            )
            q.assinatura = _assinatura(q)
            q.save(update_fields=["assinatura"])
            for tipo in ("mecanismos", "dimensoes"):
                for nome in item[tipo]:
                    q.tags.add(db("Tag").get_or_create(tipo=tipo, nome=nome)[0])
            for i, opcao in enumerate(item["opcoes"]):
                db("Alternativa").create(questao=q, ordem=i, texto=opcao,
                                         correta=bool(item["resposta"]) and item["resposta"] == item["formato"][i])
            for im in item.get("imagens", []):
                db("Imagem").create(questao=q, ordem=im["ordem"], alvo=im["alvo"], arquivo=im["arquivo"],
                                    largura=im["largura"], altura=im["altura"], legenda=im["legenda"],
                                    origem=im["origem"], pagina=im["pagina"], dpi=im["dpi"], sha256=im["sha256"])
            db("Referencia").create(
                id=item["id"], questao=q, caderno=caderno, assunto=assunto, numero=item["numero"],
                pagina=item["pagina"], pontos=None, bloco=disciplina, resposta=item["resposta"],
                formato=item["formato"], situacao="publicado", ficha=True, parecer="analisada",
                obtida=item["obtida"], fonte_extra="", tarefa=item["resolucao"], anulada=item.get("anulada", False),
            )
