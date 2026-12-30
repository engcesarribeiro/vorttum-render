"""Gera uma cópia demonstrativa sem usuários ou materiais de alunos. Usar com o banco de instalação limpa."""

import os, django, json

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "settings")
django.setup()
from core.perfil import CARGOS, perfil_bb, fonte, simulado, referencias
from core.models import Pedido, validar
from core.admin import Pedidos
from html import unescape
from pathlib import Path

validar(simulado())
refs = [r for b in CARGOS for r in referencias(b)]
assert refs
rows = []
for r in refs:
    q = r.questao
    ops = list(q.alternativa_set.order_by("ordem"))
    rows.append(
        dict(
            id=q.pk, figura=q.figura,
            referencia=fonte(q),
            conteudo=q.conteudo,
            origem="Oficial",
            nivel=q.nivel,
            enunciado=q.enunciado,
            resolucao=q.resolucao,
            opcoes=[a.texto for a in ops],
            correta=next((a.ordem for a in ops if a.correta), None),
            listas=[],
            **{
                k: [t.nome for t in q.tags.filter(tipo=k)]
                for k in ["mecanismos", "dimensoes"]
            }
        )
    )
assert not Pedido.objects.exists()
prompt = unescape(
    str(
        Pedidos(Pedido, None).pedido_para_ia(
            Pedido(
                pk=-1, perfil=dict(prova="Banco do Brasil", cargo="Agente Comercial")
            )
        )
    )
    .split(">", 1)[1]
    .split("</textarea>")[0]
).split('{"perfil":')[0]
Path("dist/previa-bb.json").write_text(
    json.dumps(
        dict(rows=rows, perfis={b:perfil_bb(b) for b in CARGOS}, modelo=simulado(), prompt=prompt),
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
