"""Botão "Reportar erro": a questão reportada sai de circulação até o admin revisar.

Fila de revisão em /painel/core/reporteerro/ e na aba Reportes do admin. "Sem erro" devolve a
questão; "Erro confirmado" deixa a questão fora de vez.

Quem some para quem (achado B11 da auditoria, 27/12/2026): o reporte de um aluno tira a questão só
das listas dele, na hora. A questão sai para todos quando MIN_REPORTES alunos reportam, quando
alguém da equipe reporta ou quando a equipe confirma o erro. Antes, um reporte de qualquer aluno
tirava a questão de todos, e uma conta mal-intencionada esvaziava listas e treinos.
"""

import json
from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_POST
from .entrada import ler_json

MAX_POR_DIA = 10  # reportes por aluno em 24 horas
MIN_REPORTES = 2  # alunos diferentes com reporte pendente para a questão sair de todos
FORA = ("pendente", "confirmado")


def fora(aluno=None):
    """Subconsulta com os ids das questões fora de circulação (para todos e, com `aluno`, para ele)."""
    from .models import ReporteErro

    muitos = (ReporteErro.objects.filter(situacao="pendente").values("questao_id")
              .annotate(n=Count("pk")).filter(n__gte=MIN_REPORTES).values("questao_id"))
    q = (Q(situacao="confirmado") | Q(questao_id__in=muitos)
         | Q(situacao="pendente", aluno__is_staff=True))
    if aluno is not None and getattr(aluno, "pk", None):
        q |= Q(aluno=aluno, situacao__in=FORA)
    return ReporteErro.objects.filter(q).values("questao_id")


def posicoes_visiveis(lista, aluno=None):
    return lista.posicao_set.exclude(questao_id__in=fora(aluno))


def _pode_ver(user, questao):
    """O aluno só reporta questão que ele enxerga: de lista (da trilha antiga ou material dele), do Método em que já
    viu o gabarito ou do Banco de Dúvidas dele (achado N8 da auditoria de 28/12, noite: as questões do Método, que a
    IA escreve, não tinham como ser reportadas)."""
    from django.db.models import Q

    from .models import Duvida, RespostaMetodo

    return (questao.posicao_set.filter(
        Q(lista__lote__pedido__aluno=user)
        | Q(lista__lote__pedido__isnull=True, lista__lote__trilha__in=["plano", "diagnostico"]),
        lista__lote__aprovado=True,
    ).exists()
        or RespostaMetodo.objects.filter(aluno=user, questao=questao, viu_gabarito=True).exists()
        or Duvida.objects.filter(aluno=user, questao=questao).exists())


@login_required
@require_POST
def reportar(r, pk):
    from .models import Questao, ReporteErro

    q = Questao.objects.filter(pk=pk).first()
    if not q or not _pode_ver(r.user, q):
        return JsonResponse(dict(erro="Questão não encontrada."), status=404)
    try:
        d = ler_json(r.body or b"{}")
    except ValueError:
        d = {}
    comentario = str((d if isinstance(d, dict) else {}).get("comentario") or "").strip()[:500]
    from .limites import travar_aluno

    try:
        with transaction.atomic():
            travar_aluno(r.user)  # conta e cria sem outro pedido no meio (achado B6)
            if ReporteErro.objects.filter(aluno=r.user, questao=q).exists():
                return JsonResponse(dict(ok=True))
            desde = timezone.now() - timedelta(days=1)
            if ReporteErro.objects.filter(aluno=r.user, criado__gte=desde).count() >= MAX_POR_DIA:
                return JsonResponse(
                    dict(erro=f"Você já mandou {MAX_POR_DIA} reportes hoje. Tente de novo amanhã."), status=429
                )
            ReporteErro.objects.create(aluno=r.user, questao=q, comentario=comentario)
    except IntegrityError:
        pass  # dois cliques ao mesmo tempo
    return JsonResponse(dict(ok=True))


def decidir(reportes, situacao, admin):
    """Aplica a decisão a todos os reportes das mesmas questões.

    "confirmado" fecha os pendentes. "descartado" fecha também os confirmados,
    senão a questão continuaria fora.
    """
    from .models import ReporteErro

    questoes = list(reportes.values_list("questao_id", flat=True))
    de = FORA if situacao == "descartado" else ("pendente",)
    return ReporteErro.objects.filter(questao_id__in=questoes, situacao__in=de).update(
        situacao=situacao, revisado_em=timezone.now(), revisado_por=admin
    )
