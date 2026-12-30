from .models import *
from .perfil import corresponde
from django.contrib import admin
from django.contrib import messages
from django.utils import timezone
from django.utils.html import format_html
import json
import os

admin.site.site_header = "Vortte Concursos"
# A entrada do painel conta as senhas erradas como o /entrar/ (achado N2 da auditoria de 28/12, noite).
from .limites import FormEntrarPainel  # noqa: E402

admin.site.login_form = FormEntrarPainel


@admin.register(Pedido)
class Pedidos(admin.ModelAdmin):
    actions = ["rascunho_bb"]

    # "Gerar lote de questões com OpenAI" saiu da lista e do admin do app (achado Q43 da auditoria de 30/12, César:
    # "Pode seguir"): chamava a IA dentro da requisição por minutos e a trilha saiu do app em 26/12.

    @admin.action(
        description="Preparar simulado BB de 10 questões como rascunho",
        permissions=["produzir"],
    )
    @transaction.atomic
    def rascunho_bb(self, request, queryset):
        from .perfil import simulado

        total = 0
        for pedido in queryset.select_for_update():
            if (
                corresponde(pedido.perfil)
                and not pedido.lote_set.filter(modelo="Vortte IA • BB 01").exists()
            ):
                Lote.objects.create(
                    pedido=pedido, modelo="Vortte IA • BB 01", material=simulado()
                )
                total += 1
        self.message_user(
            request,
            f"{total} novo(s) rascunho(s) em Lotes. Pedidos incompatíveis ou já atendidos foram ignorados.",
        )

    def has_produzir_permission(self, request):
        return request.user.has_perm("core.add_lote") and self.has_change_permission(
            request
        )

    list_display = ["aluno", "criado", "__str__"]
    readonly_fields = ["perfil", "aluno"]

    def has_add_permission(self, r):
        return False


@admin.register(Lote)
class Lotes(admin.ModelAdmin):
    list_display = ["__str__", "trilha", "etapa", "criado", "aprovado"]
    list_filter = ["trilha", "aprovado"]

    def has_change_permission(self, r, obj=None):
        return not (obj and obj.aprovado) and super().has_change_permission(r, obj)


class Consulta(admin.ModelAdmin):
    def has_add_permission(self, r):
        return False

    def has_delete_permission(self, r, obj=None):
        return False

    def has_change_permission(self, r, obj=None):
        return False


@admin.register(Questao)
class Questoes(Consulta):
    @admin.display(description="Ficha")
    def ficha(self, obj):
        if hasattr(obj, "referencia"):
            return Referencias.abrir(self, obj.referencia)
        return format_html('<a href="/#admin/{}">Abrir ficha</a>', obj.pk)

    list_display = [
        "id",
        "conteudo",
        "empirica",
        "origem",
        "ficha",
    ]

    @admin.display(description="Empírica · % de erro")
    def empirica(self, obj):
        from .catalogo import estatisticas

        s = next(iter(estatisticas([obj])), None)
        if not s or not s["amostra"]:
            return "Sem dados"
        return f"{100*(s['amostra']-s['acertos'])/s['amostra']:.1f}% (n={s['amostra']})"

    search_fields = ["enunciado", "conteudo"]
    list_filter = ["origem", "tags"]
    # Nível, nível pedido, notas e régua ficam guardados no banco, fora da tela (régua extinta em 26/12).
    exclude = ["nivel", "nivel_solicitado", "notas", "regua"]


for t in [Lista, Alternativa, Tentativa, Resposta]:
    admin.site.register(t, Consulta)


@admin.register(Referencia)
class Referencias(Consulta):
    list_display = ["numero", "caderno", "assunto", "anulada", "abrir"]
    list_filter = ["anulada","situacao","caderno__edicao__concurso__instituicao", "caderno", "assunto__disciplina", "assunto"]
    search_fields = ["id", "tarefa", "questao__enunciado"]
    exclude = ["parecer"]  # análise da régua (extinta em 26/12), guardada no banco e fora da tela

    def abrir(self, obj):
        from urllib.parse import quote
        from .perfil import sigla_instituicao
        inst = obj.caderno.edicao.concurso.instituicao
        return format_html('<a href="/?banco={}#admin/{}">Abrir ficha</a>', quote(sigla_instituicao(inst)), obj.questao_id)


for t in (Assunto, Concurso, Edicao, Caderno):
    admin.site.register(t, Consulta)


@admin.register(TreinoLivre)
class TreinosLivres(admin.ModelAdmin):
    list_display = ["titulo", "aluno", "status", "criado"]
    list_filter = ["status"]
    search_fields = ["titulo", "aluno__username"]
    readonly_fields = ["aluno", "titulo", "pedido", "status", "erro", "lote", "criado", "atualizado"]

    def has_add_permission(self, request):
        return False


# Usuários: ação para mandar o e-mail de acesso (link para criar senha)
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import User
from .mensagens import enviar_link_senha

admin.site.unregister(User)


@admin.register(User)
class UsuarioAdmin(UserAdmin):
    actions = ["enviar_acesso"]

    # Achado Q21 da auditoria de 30/12: quem tem auth.change_user (a permissão de cuidar de alunos) se promovia a
    # superusuário pela própria ficha. Só o superusuário mexe em permissões, grupos e equipe, e só ele altera ou
    # apaga a conta de outro superusuário.
    PODERES = ("is_superuser", "is_staff", "groups", "user_permissions")

    def get_readonly_fields(self, request, obj=None):
        ro = list(super().get_readonly_fields(request, obj))
        if not request.user.is_superuser:
            ro += [c for c in self.PODERES if c not in ro]
        return ro

    # Achado V9 da quinta auditoria (30/12): a trava valia só para os campos de poder; quem cuidava de alunos trocava
    # a senha ou o e-mail de outra pessoa da equipe e entrava como ela. Agora quem não é superusuário não altera
    # (ficha, senha, e-mail) nem apaga conta da equipe ou de superusuário, a não ser a própria.
    @staticmethod
    def _protegida(request, obj):
        return (
            obj is not None
            and (obj.is_superuser or obj.is_staff)
            and not request.user.is_superuser
            and obj.pk != request.user.pk
        )

    def has_change_permission(self, request, obj=None):
        if self._protegida(request, obj):
            return False
        return super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        if self._protegida(request, obj):
            return False
        return super().has_delete_permission(request, obj)

    def delete_queryset(self, request, queryset):
        from django.db.models import Q

        if not request.user.is_superuser:
            queryset = queryset.filter(is_superuser=False).filter(Q(is_staff=False) | Q(pk=request.user.pk))
        super().delete_queryset(request, queryset)

    @admin.action(description="Enviar e-mail de acesso (criar senha)")
    def enviar_acesso(self, request, queryset):
        ok, sem, equipe = 0, [], []
        for u in queryset:
            if self._protegida(request, u):  # conta da equipe: só o superusuário manda (achado V9)
                equipe.append(u.username)
                continue
            if not u.email:
                sem.append(u.username)
                continue
            enviar_link_senha(u, novo=not u.has_usable_password())
            ok += 1
        if ok:
            self.message_user(request, f"E-mail enviado para {ok} usuário(s).")
        if sem:
            self.message_user(request, "Sem e-mail: " + ", ".join(sem), messages.WARNING)
        if equipe:
            self.message_user(request, "Conta da equipe, só o superusuário manda: " + ", ".join(equipe), messages.WARNING)


class SituacaoReporte(admin.SimpleListFilter):
    """Abre na fila de pendentes; "Todos" mostra o histórico."""

    title = "situação"
    parameter_name = "situacao"

    def lookups(self, request, model_admin):
        return ReporteErro.SITUACOES + [("todos", "Todos")]

    def choices(self, changelist):
        atual = self.value() or "pendente"
        for valor, nome in self.lookup_choices:
            yield dict(
                selected=atual == valor,
                query_string=changelist.get_query_string({self.parameter_name: valor}),
                display=nome,
            )

    def queryset(self, request, queryset):
        v = self.value() or "pendente"
        return queryset if v == "todos" else queryset.filter(situacao=v)


@admin.register(ExplicacaoGuiada)
class ExplicacaoGuiadaAdmin(admin.ModelAdmin):
    list_display = ("questao", "duvida", "situacao", "modelo", "atualizada")
    list_filter = ("situacao",)
    search_fields = ("questao__enunciado", "texto")
    raw_id_fields = ("questao", "duvida")


@admin.register(ReporteErro)
class Reportes(admin.ModelAdmin):
    """Fila de "Reportar erro". A questão fica fora para todos os alunos até a decisão."""

    list_display = ["criado", "situacao", "questao_link", "trecho", "gabarito", "comentario", "aluno"]
    list_filter = [SituacaoReporte]
    search_fields = ["comentario", "questao__enunciado", "aluno__username"]
    readonly_fields = ["questao", "aluno", "comentario", "criado", "revisado_em", "revisado_por", "resolucao"]
    fields = ["situacao", "questao", "resolucao", "comentario", "aluno", "criado", "revisado_em", "revisado_por"]
    actions = ["sem_erro", "erro_confirmado"]

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("questao", "aluno")

    # Quem revisa questão não precisa saber quem reportou (achado M8 da auditoria):
    # o aluno só aparece para quem pode ver usuários.
    def _ve_aluno(self, request):
        from .gestao import ve_alunos

        return ve_alunos(request.user)

    def get_list_display(self, request):
        ld = super().get_list_display(request)
        return ld if self._ve_aluno(request) else [c for c in ld if c != "aluno"]

    def get_fields(self, request, obj=None):
        f = super().get_fields(request, obj)
        return f if self._ve_aluno(request) else [c for c in f if c != "aluno"]

    def get_readonly_fields(self, request, obj=None):
        f = super().get_readonly_fields(request, obj)
        return f if self._ve_aluno(request) else [c for c in f if c != "aluno"]

    def get_search_fields(self, request):
        f = super().get_search_fields(request)
        return f if self._ve_aluno(request) else [c for c in f if not c.startswith("aluno")]

    def changelist_view(self, request, extra_context=None):
        from .gasto import hoje, teto

        if request.method == "GET":
            g, limite = hoje(), teto()
            self.message_user(
                request,
                f"Gasto com a IA hoje: US$ {g['custo']:.2f}"
                + (f" de US$ {limite:.2f} (teto diário)" if limite else " (sem teto)")
                + f" · {g['chamadas']} chamada(s).",
                level=messages.INFO,
            )
        return super().changelist_view(request, extra_context)

    @admin.display(description="Questão")
    def questao_link(self, obj):
        return format_html('<a href="/#admin/{}">Q{}</a>', obj.questao_id, obj.questao_id)

    @admin.display(description="Enunciado")
    def trecho(self, obj):
        t = obj.questao.enunciado
        return t[:140] + ("…" if len(t) > 140 else "")

    @admin.display(description="Gabarito")
    def gabarito(self, obj):
        c = obj.questao.alternativa_set.filter(correta=True).first()
        return f"{'ABCDE'[c.ordem]}) {c.texto[:80]}" if c else "—"

    @admin.display(description="Resolução")
    def resolucao(self, obj):
        return obj.questao.resolucao

    @admin.action(description="Sem erro: devolver a questão aos alunos")
    def sem_erro(self, request, queryset):
        from .reportes import decidir

        n = decidir(queryset, "descartado", request.user)
        self.message_user(request, f"{n} reporte(s) descartado(s). A questão voltou para os alunos.")

    @admin.action(description="Erro confirmado: manter a questão fora")
    def erro_confirmado(self, request, queryset):
        from .reportes import decidir

        n = decidir(queryset, "confirmado", request.user)
        self.message_user(request, f"{n} reporte(s) confirmado(s). A questão continua fora.")

    def save_model(self, request, obj, form, change):
        if change and "situacao" in form.changed_data:
            obj.revisado_em, obj.revisado_por = timezone.now(), request.user
        super().save_model(request, obj, form, change)

    def has_add_permission(self, request):
        return False


class MovimentosDaDuvida(admin.TabularInline):
    model = MovimentoDuvida
    extra = 0
    can_delete = False
    readonly_fields = ("tipo", "em")

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Duvida)
class Duvidas(admin.ModelAdmin):
    """Banco de Dúvidas. Aqui se marca a tag aposentada, enquanto a regra não é definida."""

    list_display = ("aluno", "questao", "situacao", "aposentada", "vezes", "entrou_em", "resolvida_em")
    list_editable = ("aposentada",)
    list_filter = ("situacao", "aposentada")
    search_fields = ("aluno__username", "aluno__email", "questao__enunciado")
    raw_id_fields = ("aluno", "questao", "origem")
    readonly_fields = ("situacao", "entrou_em", "resolvida_em", "vezes", "tentativas", "auxilio", "acertos_seguidos")
    inlines = [MovimentosDaDuvida]


class MensagensDaConversa(admin.TabularInline):
    model = MensagemConversa
    fields = ("criada", "papel", "texto", "custo")
    readonly_fields = fields
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(ConversaQuestao)
class Conversas(admin.ModelAdmin):
    """Conversas dos alunos com a IA na tela da resolução. Só leitura."""

    list_display = ("aluno", "questao", "criada", "atualizada")
    search_fields = ("aluno__username", "aluno__email", "questao__enunciado")
    raw_id_fields = ("aluno", "questao")
    readonly_fields = ("aluno", "questao", "criada", "atualizada")
    inlines = [MensagensDaConversa]

    def has_add_permission(self, request):
        return False


@admin.register(MapaAluno)
class MapasDosAlunos(admin.ModelAdmin):
    """Mapa do aluno no método Vortte (core/fila.py): alvo e nós. Só leitura."""

    list_display = ("aluno", "alvo_nome", "alvo_tipo", "sessoes", "atualizado")
    list_filter = ("alvo_tipo",)
    search_fields = ("aluno__username", "aluno__email", "alvo_nome")
    readonly_fields = ("aluno", "alvo", "alvo_tipo", "alvo_nome", "versao_mapa", "nos", "sessoes", "alvos_anteriores", "criado", "atualizado")

    def has_add_permission(self, request):
        return False


@admin.register(NoAluno)
class NosDosAlunos(admin.ModelAdmin):
    """Estado de cada nó para cada aluno. Só leitura: quem muda é a fila (core/fila.py)."""

    list_display = ("aluno", "no", "situacao", "folha", "falhas", "revisoes", "revisao_sessao", "rx_pendente", "pela_diagnostica")
    list_filter = ("situacao", "folha", "pela_diagnostica", "rx_pendente")
    search_fields = ("aluno__username", "aluno__email", "no")
    readonly_fields = [f.name for f in NoAluno._meta.fields]

    def has_add_permission(self, request):
        return False


@admin.register(Diagnostica)
class Diagnosticas(admin.ModelAdmin):
    """Provas diagnósticas do método Vortte (core/diagnostica.py). Só leitura."""

    list_display = ("aluno", "tipo", "nivel", "alvo", "situacao", "criada", "concluida_em")
    list_filter = ("tipo", "situacao")
    search_fields = ("aluno__username", "aluno__email")
    readonly_fields = [f.name for f in Diagnostica._meta.fields]

    def has_add_permission(self, request):
        return False


@admin.register(GrupoRevisao)
class RevisoesPorNivel(admin.ModelAdmin):
    """Revisão por nível dos nós dominados pela diagnóstica ou pelo teste de entrada. Só leitura."""

    list_display = ("aluno", "nivel", "revisoes", "revisao_sessao", "criado")
    search_fields = ("aluno__username", "aluno__email")
    readonly_fields = [f.name for f in GrupoRevisao._meta.fields]

    def has_add_permission(self, request):
        return False


@admin.register(FolhaGerada)
class FolhasGeradas(admin.ModelAdmin):
    """Folhas do método Vortte geradas pela IA (core/folhas.py). Erro: mude a situação para "Na fila" e o worker tenta de novo."""

    list_display = ("__str__", "no", "tipo", "versao", "numero", "situacao", "aluno", "atualizada")
    list_filter = ("situacao", "tipo")
    search_fields = ("no", "etiqueta")
    raw_id_fields = ("aluno", "lote")
    readonly_fields = ("no", "tipo", "versao", "numero", "etiqueta", "aluno", "lote", "contexto", "erro", "criada", "atualizada")

    def has_add_permission(self, request):
        return False


@admin.register(EtiquetasNo)
class EtiquetasDosNos(admin.ModelAdmin):
    list_display = ("no", "criado")
    search_fields = ("no",)
