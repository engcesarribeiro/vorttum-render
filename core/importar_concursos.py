"""Importa as provas de concurso público (core/concursos.json) para o banco de questões compartilhado.

Pedido do César (30/12, "As de concurso"): as 28 provas de 26/12 (metodo-vortte/provas, usadas até aqui só como
peso do nó) e mais 4 da FGV entram no banco, com banca, ano, nível, nó e fonte oficial. O JSON é montado fora do
app (banco-questoes/importar/montar.py): enunciado adaptado da prova oficial (site da banca ou do órgão),
resolução própria e letra conferida com o gabarito oficial (definitivo ou, onde só ele existe, preliminar;
o caderno diz qual em `situacao`). Sem nível (régua extinta em 26/12). Itens anulados entram anulados.

O nó do mapa vai em Questao.no com folha vazia: a fila do método só usa questões com folha, então isto não muda
nada para o aluno. Serve para achar as questões reais de cada nó.

Parecer "pendente": sem a análise da régua (mecanismos e dimensões), que acabou em 26/12. Página 0 = página
da prova não anotada. Texto já passou por core/latex.garantir_latex no montador (o mesmo da migração 0051).

Idempotente: questão cuja Referencia (id fixo, uuid5 da prova + número) já existe é pulada.
`corrigir` (migração 0061) troca enunciado, resolução e texto das alternativas das que já existem quando o JSON
mudou: conferência de 30/12 contra a imagem da prova oficial (o texto de 0060 tinha sido lido por resumo).
A Caixa 2021 (PcD) do lote de 26/12 não entra: já está no banco (core/bancarios.json).
"""

import hashlib
import json
from pathlib import Path


def _assinatura(q):
    dados = [q.enunciado, q.figura, q.resolucao, q.conteudo,
             float(q.nivel) if q.nivel is not None else None, q.justificativa]
    return hashlib.sha256(json.dumps(dados, sort_keys=True).encode()).hexdigest()


def _conferir(item):
    fmt = item["formato"]
    if len(item["opcoes"]) != len(fmt) or not item["enunciado"].strip() or not item["resolucao"].strip():
        raise ValueError(item["id"])
    if item["anulada"]:
        ok = item["resposta"] == "" and item["obtida"] == ""
    else:
        ok = len(item["resposta"]) == 1 and item["resposta"] in fmt and item["obtida"] == item["resposta"]
    if not ok:
        raise ValueError(item["id"])


def importar(apps, schema_editor, arquivo=None):
    alias = schema_editor.connection.alias

    def db(nome):
        return apps.get_model("core", nome).objects.using(alias)

    arquivo = arquivo or Path(__file__).resolve().parent / "concursos.json"
    for doc in json.loads(Path(arquivo).read_text(encoding="utf-8")):
        concurso, _ = db("Concurso").get_or_create(instituicao=doc["instituicao"], cargo=doc["cargo"])
        padrao = dict(data=doc["data"], banca=doc["banca"])
        if any(f.name == "so_ano" for f in db("Edicao").model._meta.fields):  # campo da 0065 (V31)
            padrao["so_ano"] = bool(doc.get("data_so_ano"))
        edicao, _ = db("Edicao").get_or_create(concurso=concurso, edital=doc["edital"], defaults=padrao)
        caderno, _ = db("Caderno").get_or_create(
            edicao=edicao, codigo=doc["codigo"], versao=doc["versao"],
            defaults=dict(fonte=doc["fonte"], prova=doc["prova"], gabarito=doc["gabarito"],
                          hash_prova="", hash_gabarito="", consultado=doc["consultado"]),
        )
        for item in doc["itens"]:
            if db("Referencia").filter(pk=item["id"]).exists():
                continue
            _conferir(item)
            assunto, _ = db("Assunto").get_or_create(disciplina=item["disciplina"], nome=item["tema"])
            q = db("Questao").create(
                origem="oficial", conteudo=assunto.nome, nivel=None, enunciado=item["enunciado"],
                resolucao=item["resolucao"], justificativa="", no=item["no"], folha="",
            )
            q.assinatura = _assinatura(q)
            q.save(update_fields=["assinatura"])
            for i, opcao in enumerate(item["opcoes"]):
                db("Alternativa").create(questao=q, ordem=i, texto=opcao,
                                         correta=bool(item["resposta"]) and item["resposta"] == item["formato"][i])
            db("Referencia").create(
                id=item["id"], questao=q, caderno=caderno, assunto=assunto, numero=item["numero"],
                pagina=item["pagina"], pontos=None, bloco=item["disciplina"], resposta=item["resposta"],
                formato=item["formato"], situacao=doc["situacao"], ficha=True, parecer="pendente",
                obtida=item["obtida"], fonte_extra="", tarefa=item["resolucao"], anulada=item["anulada"],
            )


def corrigir(apps, schema_editor, arquivo=None):
    """Atualiza o texto das questões já importadas que mudou no JSON. Gabarito e letra não mudam (conferidos)."""
    alias = schema_editor.connection.alias
    Referencia = apps.get_model("core", "Referencia").objects.using(alias)
    arquivo = arquivo or Path(__file__).resolve().parent / "concursos.json"
    mudou = 0
    for doc in json.loads(Path(arquivo).read_text(encoding="utf-8")):
        for item in doc["itens"]:
            ref = Referencia.filter(pk=item["id"]).select_related("questao").first()
            if ref is None:
                continue
            _conferir(item)
            q = ref.questao
            if (ref.resposta, ref.anulada) != (item["resposta"], item["anulada"]):
                raise ValueError(f"gabarito mudou em {item['id']}")
            alts = list(q.alternativa_set.order_by("ordem"))
            textos = [a.texto for a in alts]
            if (q.enunciado, q.resolucao, textos) == (item["enunciado"], item["resolucao"], item["opcoes"]):
                continue
            if len(alts) != len(item["opcoes"]):
                raise ValueError(item["id"])
            q.enunciado, q.resolucao = item["enunciado"], item["resolucao"]
            q.save(update_fields=["enunciado", "resolucao"])
            q.assinatura = _assinatura(q)
            q.save(update_fields=["assinatura"])
            for a, texto in zip(alts, item["opcoes"]):
                if a.texto != texto:
                    a.texto = texto
                    a.save(update_fields=["texto"])
            ref.tarefa = item["resolucao"]
            ref.save(update_fields=["tarefa"])
            mudou += 1
    return mudou
