"""Listas da trilha fixa antiga (plano completo e diagnóstico), aposentada em 26/12/2026.

O César aposentou a trilha e o diagnóstico antigo ("Segue assim", 26/12): o estudo agora é pela aba
Método (core/fila.py, core/sessao.py). Os lotes da trilha ficam no banco, sem gerar etapa nova. O aluno
continua vendo as listas da trilha que já fez, para rever e refazer; respostas, desempenho e Banco de
Dúvidas não mudam. As que ele nunca abriu somem da tela.
"""

TRILHAS = ("diagnostico", "plano")


def publicadas(trilha="plano"):
    """Listas publicadas de uma trilha antiga, na ordem das etapas (o aluno teste do admin usa)."""
    from .models import Lista

    return list(
        Lista.objects.filter(lote__trilha=trilha, lote__pedido__isnull=True, lote__aprovado=True)
        .select_related("lote")
        .order_by("lote__etapa", "lote_id", "ordem")
    )


def feitas(aluno):
    """[(lista, tipo)] das listas da trilha antiga que o aluno já entregou, diagnóstico primeiro."""
    from .models import Tentativa

    ids = set(
        Tentativa.objects.filter(
            aluno=aluno, lista__lote__trilha__in=TRILHAS, lista__lote__pedido__isnull=True
        ).values_list("lista_id", flat=True)
    )
    return [(l, t) for t in TRILHAS for l in publicadas(t) if l.pk in ids]
