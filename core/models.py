from django.db import models
from django.db.models.functions import Coalesce
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import transaction
import json


class Pedido(models.Model):
    aluno = models.ForeignKey(User, on_delete=models.CASCADE)
    perfil = models.JSONField()
    criado = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return " · ".join(str(x) for x in [self.aluno, self.perfil.get("prova"), self.perfil.get("tema")] if x)


TRILHAS = [("plano", "Plano completo"), ("diagnostico", "Diagnóstico"), ("livre", "Treino livre"), ("metodo", "Método Vortte")]


class Lote(models.Model):
    pedido = models.ForeignKey(
        Pedido, on_delete=models.PROTECT, null=True, blank=True,
        help_text="Vazio nas etapas da trilha fixa, que valem para todos os alunos",
    )
    trilha = models.CharField(max_length=20, choices=TRILHAS, blank=True)
    etapa = models.PositiveIntegerField(null=True, blank=True)
    modelo = models.CharField(
        max_length=120, help_text="Modelo usado para gerar este material"
    )
    material = models.JSONField()
    aprovado = models.BooleanField(
        default=False,
        help_text="Publicar após revisão pedagógica. Uma vez publicado, o lote é imutável.",
    )
    criado = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        if self.trilha:
            return f"{self.get_trilha_display()} · etapa {self.etapa} · {self.modelo}"
        return f"{self.pedido} · {self.modelo}"

    def clean(self):
        if self.pk and Lote.objects.filter(pk=self.pk, aprovado=True).exists():
            raise ValidationError("Lote já publicado.")
        try:
            validar(self.material)
        except (ValueError, TypeError, KeyError, AttributeError, AssertionError) as e:
            raise ValidationError("Confira o formato do material. " + str(e))

    @transaction.atomic
    def save(self, *args, **kwargs):
        if self.pk:
            Lote.objects.select_for_update().get(pk=self.pk)
        self.full_clean()
        super().save(*args, **kwargs)
        if not self.aprovado:
            return
        for n, l in enumerate(self.material["listas"], 1):
            lista = Lista.objects.create(
                lote=self, ordem=n, titulo=l["titulo"], teoria=l["teoria"]
            )
            for j, q in enumerate(l["questoes"], 1):
                if q.get("reuso"):
                    # Treino livre que reaproveita questão já guardada: só a posição é nova.
                    Posicao.objects.create(lista=lista, ordem=j, questao_id=q["reuso"])
                    continue
                item = Questao.objects.create(
                    lote=self,
                    enunciado=q["enunciado"],
                    nivel=q.get("nivel"),
                    nivel_solicitado=q.get("nivel_solicitado"),
                    notas=q.get("notas"),
                    regua=_regua_de(q.get("notas")),
                    conteudo=q["conteudo"],
                    figura=q.get("figura"),
                    resolucao=q["resolucao"], justificativa=q.get("justificativa",""),
                    no=q.get("no") or "", folha=q.get("folha") or "",
                )
                for tipo in ["mecanismos", "dimensoes"]:
                    for nome in q[tipo]:
                        item.tags.add(
                            Tag.objects.get_or_create(tipo=tipo, nome=nome)[0]
                        )
                etiquetas = q.get("etiquetas") or []
                for k, txt in enumerate(q["opcoes"]):
                    Alternativa.objects.create(
                        questao=item, ordem=k, texto=txt, correta=k == q["correta"],
                        etiqueta=(etiquetas[k] or "") if k < len(etiquetas) else "",
                    )
                Posicao.objects.create(lista=lista, ordem=j, questao=item)


def _regua_de(notas):
    """Marca de onde veio o nível guardado. A régua foi extinta em 26/12: material novo não traz notas;
    só um rascunho antigo ainda pode trazer (catálogo v1, v2 ou as 8 dimensões de 20/12)."""
    if isinstance(notas, dict) and "dimensoes" in notas:
        return "catalogo" if notas.get("versao") == VERSAO_REGUA_V1 else "catalogo_v2"
    return "medida" if notas else ""


VERSAO_REGUA_V1 = "2026-12-22"  # catálogo v1 (k 25), como a régua gravava


def validar(d):
    def check(cond, msg):
        if not cond:
            raise ValueError(msg)

    def texto(t):
        return isinstance(t, str) and bool(t.strip()) and len(t) <= 20000

    check(
        texto(d["plano"])
        and isinstance(d["listas"], list)
        and 1 <= len(d["listas"]) <= 50,
        "Plano ou listas inválidos",
    )
    for l in d["listas"]:
        check(
            texto(l["titulo"])
            and texto(l["teoria"])
            and isinstance(l["questoes"], list)
            and 1 <= len(l["questoes"]) <= 100,
            "Lista inválida",
        )
        for q in l["questoes"]:
            check(
                all(texto(q[k]) for k in ("enunciado", "conteudo", "resolucao")),
                "Texto incompleto",
            )
            if "justificativa" in q:
                check(texto(q["justificativa"]), "Justificativa inválida")
            a = q["opcoes"]
            check(
                isinstance(a, list)
                and 2 <= len(a) <= 5
                and all(map(texto, a))
                and len(set(a)) == len(a),
                "Alternativas inválidas",
            )
            check(
                type(q["correta"]) == int and 0 <= q["correta"] < len(a),
                "Gabarito fora das opções",
            )
            # A régua foi extinta em 26/12: questão nova vem sem nível. Um rascunho antigo ainda pode trazer
            # o nível de 0 a 10 e as notas da medição, que ficam como estão.
            check(
                q.get("nivel") is None or (type(q.get("nivel")) in (int, float) and 0 <= q["nivel"] <= 10),
                "Nível inválido",
            )
            check(q.get("notas") is None or isinstance(q["notas"], dict), "Notas inválidas")
            alvo = q.get("nivel_solicitado")
            check(
                alvo is None or (type(alvo) in (int, float) and 0 <= alvo <= 10),
                "Dificuldade solicitada inválida",
            )
            for k in ("mecanismos", "dimensoes"):
                check(
                    isinstance(q[k], list)
                    and q[k]
                    and all(texto(t) and len(t) <= 150 for t in q[k]),
                    k,
                )
            f = q.get("figura")
            if f is not None:
                from .visuais import valido
                check(valido(f), "Figura inválida")


class Tag(models.Model):
    tipo = models.CharField(max_length=20)
    nome = models.CharField(max_length=150)

    class Meta:
        unique_together = ("tipo", "nome")

    def __str__(self):
        return self.nome


class Questao(models.Model):
    lote = models.ForeignKey(Lote, on_delete=models.PROTECT, null=True)
    origem = models.CharField(
        max_length=15,
        choices=[("ia", "Autoral IA"), ("oficial", "Oficial")],
        default="ia",
    )
    conteudo = models.TextField()
    enunciado = models.TextField()
    nivel = models.FloatField(verbose_name="Dificuldade estimada", null=True)
    nivel_solicitado = models.FloatField(
        "Dificuldade solicitada", null=True, blank=True
    )
    # Régua de 0 a 10, extinta em 26/12: nota de cada dimensão e de onde veio o nível, só do que já foi medido.
    notas = models.JSONField("Notas por dimensão", null=True, blank=True)
    regua = models.CharField(
        "Régua", max_length=20, blank=True, default="",
        choices=[("", "Antiga (6 critérios)"), ("convertida", "Convertida da antiga"),
                 ("medida", "Medida pelas 8 dimensões (20/12)"), ("catalogo", "Medida pelo catálogo v1 (k 25)"),
                 ("catalogo_v2", "Medida pelo catálogo v2 (k 20)")],
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(nivel__range=(0, 10)), name="estimada_0_10"
            ),
            models.CheckConstraint(
                condition=models.Q(nivel_solicitado__range=(0, 10)),
                name="solicitada_0_10",
            ),
        ]

    figura = models.JSONField(null=True)
    resolucao = models.TextField()
    tags = models.ManyToManyField(Tag)
    justificativa = models.TextField(blank=True)
    assinatura = models.CharField(max_length=64, blank=True, editable=False)
    # Método Vortte (core/fila.py): nó do mapa e folha (A, B, C, R, M...) das questões feitas para ele.
    # O acervo antigo fica vazio aqui (decisão do César: o banco atual não precisa ser marcado).
    no = models.CharField("Nó do método", max_length=10, blank=True, default="", db_index=True)
    folha = models.CharField("Folha do método", max_length=12, blank=True, default="")

    def assinatura_atual(self):
        import hashlib
        dados = [self.enunciado, self.figura, self.resolucao, self.conteudo,
                 float(self.nivel) if self.nivel is not None else None, self.justificativa]
        return hashlib.sha256(json.dumps(dados, sort_keys=True).encode()).hexdigest()

    def save(self, *args, **kwargs):
        if self.nivel is not None:
            if not self.enunciado.strip() or not self.resolucao.strip():
                raise ValidationError("Classificar exige enunciado e resolução.")
            if self.assinatura and self.assinatura != self.assinatura_atual():
                raise ValidationError("O par mudou. Registre uma nova versão com nova análise.")
            self.assinatura = self.assinatura_atual()
        super().save(*args, **kwargs)


class Imagem(models.Model):
    """Recorte da figura original da prova, guardado em dist/figuras/ e servido como estático."""

    questao = models.ForeignKey(Questao, on_delete=models.CASCADE, related_name="imagens")
    ordem = models.PositiveSmallIntegerField(default=1)
    alvo = models.CharField(
        max_length=10, default="enunciado",
        help_text="enunciado, resolucao ou a letra da alternativa (A a E) em que a figura aparece",
    )
    arquivo = models.CharField(max_length=200, help_text="Caminho dentro de dist/, ex.: figuras/abc-1.png")
    largura = models.PositiveIntegerField()
    altura = models.PositiveIntegerField()
    legenda = models.CharField(max_length=300, help_text="Descrição curta para leitores de tela")
    origem = models.URLField(max_length=500, help_text="Prova de onde a figura foi recortada")
    pagina = models.PositiveSmallIntegerField()
    dpi = models.PositiveSmallIntegerField(default=400)
    sha256 = models.CharField(max_length=64)

    class Meta:
        ordering = ["questao", "ordem"]
        unique_together = ("questao", "ordem")
        verbose_name = "figura original"
        verbose_name_plural = "figuras originais"

    def __str__(self):
        return f"{self.arquivo} ({self.alvo})"

    def dados(self):
        from django.templatetags.static import static

        return dict(src=static(self.arquivo), largura=self.largura, altura=self.altura,
                    legenda=self.legenda, alvo=self.alvo)


class Alternativa(models.Model):
    questao = models.ForeignKey(Questao, on_delete=models.CASCADE)
    ordem = models.PositiveIntegerField()
    texto = models.TextField()
    correta = models.BooleanField()
    # Método Vortte: etiqueta do erro de quem marca esta alternativa errada (G01-a = erro do G01; S = sem etiqueta)
    etiqueta = models.CharField(max_length=20, blank=True, default="")

    class Meta:
        unique_together = ("questao", "ordem")


class Lista(models.Model):
    lote = models.ForeignKey(Lote, on_delete=models.PROTECT)
    ordem = models.PositiveIntegerField()
    titulo = models.TextField()
    teoria = models.TextField()
    questoes = models.ManyToManyField(Questao, through="Posicao")

    class Meta:
        unique_together = ("lote", "ordem")


class Posicao(models.Model):
    lista = models.ForeignKey(Lista, on_delete=models.CASCADE)
    ordem = models.PositiveIntegerField()
    questao = models.ForeignKey(Questao, on_delete=models.PROTECT)

    class Meta:
        unique_together = ("lista", "ordem")


class Tentativa(models.Model):
    aluno = models.ForeignKey(User, on_delete=models.CASCADE)
    lista = models.ForeignKey(Lista, on_delete=models.PROTECT)
    criada = models.DateTimeField(auto_now_add=True)


class Resposta(models.Model):
    tentativa = models.ForeignKey(Tentativa, on_delete=models.CASCADE)
    posicao = models.ForeignKey(Posicao, on_delete=models.PROTECT)
    alternativa = models.ForeignKey(Alternativa, null=True, on_delete=models.PROTECT)
    segundos = models.PositiveIntegerField()
    estado = models.CharField(max_length=30)
    observacao = models.TextField(blank=True)


class Concurso(models.Model):
    instituicao = models.CharField(max_length=160)
    cargo = models.CharField(max_length=160)

    class Meta:
        unique_together = ("instituicao", "cargo")

    def __str__(self):
        return f"{self.instituicao} · {self.cargo}"


class Edicao(models.Model):
    concurso = models.ForeignKey(Concurso, on_delete=models.PROTECT)
    banca = models.CharField(max_length=100)
    edital = models.CharField(max_length=80)
    data = models.DateField()
    # Só o ano é conhecido (30/12, V31): a data fica 1º de janeiro e as telas mostram só o ano.
    so_ano = models.BooleanField(default=False, db_default=False)

    class Meta:
        unique_together = ("concurso", "edital")
        verbose_name = "edição"
        verbose_name_plural = "edições"

    def __str__(self):
        return f"{self.concurso} · {self.edital} · {self.banca}"


class Caderno(models.Model):
    edicao = models.ForeignKey(Edicao, on_delete=models.PROTECT)
    codigo = models.CharField(max_length=20)
    versao = models.PositiveSmallIntegerField()
    fonte = models.CharField(max_length=100)
    prova = models.URLField(max_length=500)
    gabarito = models.URLField(max_length=500)
    hash_prova = models.CharField(max_length=64)
    hash_gabarito = models.CharField(max_length=64)
    consultado = models.DateField()

    class Meta:
        unique_together = ("edicao", "codigo", "versao")

    def __str__(self):
        return f"{self.edicao} · {self.codigo}"


class Assunto(models.Model):
    disciplina = models.CharField(max_length=120)
    nome = models.CharField(max_length=160)

    class Meta:
        unique_together = ("disciplina", "nome")

    def __str__(self):
        return f"{self.disciplina} · {self.nome}"


class Referencia(models.Model):
    id = models.UUIDField(primary_key=True)
    questao = models.OneToOneField(Questao, on_delete=models.PROTECT)
    caderno = models.ForeignKey(Caderno, on_delete=models.PROTECT)
    assunto = models.ForeignKey(Assunto, on_delete=models.PROTECT)
    numero = models.PositiveSmallIntegerField()
    pagina = models.PositiveSmallIntegerField()
    pontos = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    bloco = models.CharField(max_length=120, blank=True)
    resposta = models.CharField(max_length=1, blank=True)
    formato = models.CharField(max_length=5, default="ABCDE")
    situacao = models.CharField(max_length=30, default="publicado")
    ficha = models.BooleanField(default=False)
    parecer = models.CharField(max_length=20, default="pendente")
    obtida = models.CharField(max_length=1, blank=True)
    fonte_extra = models.URLField(max_length=500, blank=True)
    tarefa = models.TextField()
    anulada = models.BooleanField(default=False)

    class Meta:
        unique_together = ("caderno", "numero")
        verbose_name = "referência histórica"
        verbose_name_plural = "referências históricas"

    def __str__(self):
        return f"{self.caderno} · Q{self.numero}"


class TreinoLivre(models.Model):
    STATUS = [("gerando", "Gerando"), ("pronto", "Pronto"), ("erro", "Erro")]
    aluno = models.ForeignKey(User, on_delete=models.CASCADE)
    titulo = models.CharField(max_length=120)
    pedido = models.JSONField(help_text="Matérias, assuntos, níveis e quantidade escolhidos")
    status = models.CharField(max_length=10, choices=STATUS, default="gerando")
    erro = models.TextField(blank=True)
    lote = models.ForeignKey("Lote", on_delete=models.SET_NULL, null=True, blank=True)
    excluido = models.BooleanField(
        default=False,
        help_text="Some da tela do aluno, mas segue contando no limite diário e no desempenho",
    )
    # Prazos da fila (achado V7 da quinta auditoria, 30/12): contam da hora em que voltou para a fila no "Tentar de
    # novo" (vazia: a da criação) e da hora em que o worker pegou, não da criação.
    na_fila_em = models.DateTimeField(null=True, blank=True, editable=False)
    pego_em = models.DateTimeField(null=True, blank=True, editable=False)
    criado = models.DateTimeField(auto_now_add=True)
    atualizado = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-criado"]
        verbose_name = "treino livre"
        verbose_name_plural = "treinos livres"

    def __str__(self):
        return f"{self.aluno} · {self.titulo} · {self.get_status_display()}"


class Aluno(models.Model):
    """Dados pessoais do aluno além do que o login do Django já guarda (nome, e-mail, datas)."""

    usuario = models.OneToOneField(User, on_delete=models.CASCADE, related_name="aluno")
    whatsapp = models.CharField(max_length=20, blank=True)
    cidade = models.CharField(max_length=80, blank=True, help_text="Cidade e UF, ex.: Fortaleza/CE")
    # A foto fica no banco: é pequena (até 512 px, JPEG) e não se perde quando o código é publicado de novo.
    foto = models.BinaryField(null=True, blank=True, editable=False)
    foto_em = models.DateTimeField(null=True, blank=True, editable=False)
    # Aceite dos termos de uso e da política de privacidade (versão em core/legal.py)
    termos_versao = models.CharField(max_length=20, blank=True)
    termos_aceitos_em = models.DateTimeField(null=True, blank=True)
    # Idade declarada no aceite (achado B5 da auditoria): 18 anos ou mais, ou menor com autorização do
    # responsável legal, com o nome e o e-mail dele (que pode pedir acesso ou exclusão dos dados).
    idade = models.CharField(max_length=12, blank=True, choices=[("maior", "18 anos ou mais"),
                             ("responsavel", "Menor de 18 com autorização do responsável")])
    responsavel_nome = models.CharField(max_length=150, blank=True)
    responsavel_email = models.EmailField(blank=True)
    # Aluno de teste do admin (core/aluno_teste.py): fica fora dos números do admin.
    teste = models.BooleanField(default=False, help_text="Aluno de teste do admin. Não entra nos números do admin")
    # Link de cadastro por onde a pessoa criou a própria conta (core/cadastro.py). Vazio: conta criada pela equipe.
    convite = models.ForeignKey(
        "ConviteCadastro", null=True, blank=True, on_delete=models.SET_NULL, related_name="cadastros"
    )
    # Tema da tela (core/tema.py): auto segue o celular; claro e escuro fixam. Fica também no aparelho.
    tema = models.CharField(
        max_length=10,
        default="auto",
        choices=[("auto", "Automático"), ("claro", "Claro"), ("escuro", "Escuro")],
    )

    def __str__(self):
        return str(self.usuario)


class Estado(models.Model):
    """Estado de processos em segundo plano (ex.: gasto do dia com a IA), guardado no banco.

    Fica no banco porque cada publicação cria uma pasta nova para o código: um arquivo
    dentro dela sumia a cada push e a geração parava no meio sem avisar.
    """

    chave = models.CharField(max_length=60, primary_key=True)
    valor = models.JSONField(default=dict)
    atualizado = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.chave


class ReporteErro(models.Model):
    """Aluno avisou que a questão tem erro. Enquanto pendente ou confirmado, ela sai de circulação."""

    SITUACOES = [
        ("pendente", "Pendente"),
        ("confirmado", "Erro confirmado (fica fora)"),
        ("descartado", "Sem erro (voltou aos alunos)"),
    ]
    questao = models.ForeignKey(Questao, on_delete=models.CASCADE, related_name="reportes")
    # Se o aluno excluir a conta, o reporte fica (a questão continua em revisão).
    aluno = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    comentario = models.CharField(max_length=500, blank=True)
    situacao = models.CharField(max_length=12, choices=SITUACOES, default="pendente")
    criado = models.DateTimeField(auto_now_add=True)
    revisado_em = models.DateTimeField(null=True, blank=True)
    revisado_por = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="reportes_revisados"
    )

    class Meta:
        ordering = ["-criado"]
        constraints = [
            models.UniqueConstraint(fields=["aluno", "questao"], name="um_reporte_por_aluno")
        ]
        verbose_name = "reporte de erro"
        verbose_name_plural = "reportes de erro"

    def __str__(self):
        return f"Questão {self.questao_id} · {self.get_situacao_display()}"


class Limite(models.Model):
    """Contador de tentativas (login, esqueci minha senha) numa janela de tempo.

    Fica no banco para não zerar a cada deploy.
    """

    chave = models.CharField(max_length=200, primary_key=True)
    contagem = models.PositiveIntegerField(default=0)
    inicio = models.DateTimeField()

    def __str__(self):
        return f"{self.chave}: {self.contagem}"


class ContaExcluida(models.Model):
    """Registro mínimo de cada conta excluída pelo aluno (achado V27 da auditoria de 30/12).

    Sem ligação com a conta, que já não existe: só o id antigo, o SHA-256 do e-mail com o sal do servidor
    (não dá para ler o e-mail) e a data. Serve só para apagar a conta de novo se uma cópia de segurança do
    banco for restaurada (manage.py reaplicar_exclusoes, rodado pelo vortte-backup-drive restaurar). Fica pelo
    prazo das cópias (13 meses, core/legal.PRAZO_EXCLUSOES) e depois sai na faxina.
    """

    conta_id = models.PositiveIntegerField("id antigo da conta", db_index=True)
    email_hash = models.CharField(max_length=64, blank=True, db_index=True)
    excluida_em = models.DateTimeField(db_index=True)

    class Meta:
        ordering = ["excluida_em"]
        verbose_name = "conta excluída"
        verbose_name_plural = "contas excluídas"

    def __str__(self):
        return f"Conta {self.conta_id} excluída em {self.excluida_em:%d/%m/%Y}"


class ConviteCadastro(models.Model):
    """Link de cadastro (/cadastro/<token>/) que o admin liga, desliga e troca.

    Só um fica ligado por vez. Trocar desliga o atual e cria outro token: o link antigo
    para de funcionar. Sem link ligado, ninguém cria conta sozinho.
    """

    token = models.CharField(max_length=64, unique=True)
    ativo = models.BooleanField(default=True)
    criado = models.DateTimeField(auto_now_add=True)
    criado_por = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        verbose_name = "link de cadastro"
        verbose_name_plural = "links de cadastro"

    def __str__(self):
        return f"Link de {self.criado:%d/%m/%Y} · {'ligado' if self.ativo else 'desligado'}"


class Duvida(models.Model):
    """Questão no Banco de Dúvidas do aluno (Metodologia Vortte, fase 1).

    Estados da questão para o aluno (core/duvidas.py): inédita (nunca tentada),
    concluída (tentada e nunca errada), em dúvida (aberta aqui) e resolvida
    (saiu do banco porque ele acertou sozinho). Questão em branco ou pulada
    não é tentativa: continua inédita. O banco guarda questões, nunca tempo
    (o Banco de Dívidas, de tempo, é outra fase).

    Escada de auxílio (fase 2): o campo auxilio guarda a ajuda da próxima
    tentativa no banco (degrau = auxilio + 2, porque a 1ª tentativa foi o erro
    na lista ou treino). acertos_seguidos fica para a revisão espaçada (fase 3).

    Histórico: cada entrada e saída do banco fica em MovimentoDuvida. A tag
    aposentada é marcada à mão (no /painel/) até a regra ser definida.
    """

    SITUACOES = [("aberta", "Em dúvida"), ("resolvida", "Resolvida")]
    aluno = models.ForeignKey(User, on_delete=models.CASCADE, related_name="duvidas")
    questao = models.ForeignKey(Questao, on_delete=models.CASCADE, related_name="duvidas")
    situacao = models.CharField(max_length=10, choices=SITUACOES, default="aberta")
    # Resposta que mandou a questão para o banco da última vez (lista ou treino de origem).
    origem = models.ForeignKey(Resposta, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    entrou_em = models.DateTimeField(help_text="Última vez que a questão entrou no banco")
    vezes = models.PositiveSmallIntegerField(default=1, help_text="Quantas vezes entrou no banco (recaídas)")
    tentativas = models.PositiveIntegerField(default=0, help_text="Vezes que o aluno refez a questão dentro do banco")
    acertos_seguidos = models.PositiveSmallIntegerField(default=0, help_text="Para a revisão espaçada (fase 3)")
    auxilio = models.PositiveSmallIntegerField(
        default=0, help_text="Ajuda da próxima tentativa no banco (fase 2): 0 sozinho (2ª tentativa), 1 explicação guiada (3ª), 2 resolução completa (4ª em diante)"
    )
    resolvida_em = models.DateTimeField(null=True, blank=True)
    aposentada = models.BooleanField(default=False, help_text="Tag aposentada. Marcada à mão; a regra ainda não foi definida")
    atualizada = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["entrou_em"]
        constraints = [models.UniqueConstraint(fields=["aluno", "questao"], name="uma_duvida_por_questao")]
        indexes = [models.Index(fields=["aluno", "situacao"], name="duvida_aluno_situacao")]
        verbose_name = "dúvida"
        verbose_name_plural = "Banco de Dúvidas"

    def __str__(self):
        return f"{self.aluno} · questão {self.questao_id} · {self.get_situacao_display()}"


class MovimentoDuvida(models.Model):
    """Cada vez que a questão entrou ou saiu do Banco de Dúvidas, com data e horário."""

    TIPOS = [("entrou", "Entrou"), ("saiu", "Saiu")]
    duvida = models.ForeignKey(Duvida, on_delete=models.CASCADE, related_name="movimentos")
    tipo = models.CharField(max_length=6, choices=TIPOS)
    em = models.DateTimeField()

    class Meta:
        ordering = ["em", "pk"]
        verbose_name = "entrada ou saída do banco"
        verbose_name_plural = "entradas e saídas do banco"

    def __str__(self):
        return f"{self.get_tipo_display()} em {self.em:%d/%m/%Y %H:%M}"


class RefacaoDuvida(models.Model):
    """Cada vez que o aluno refaz uma questão dentro do Banco de Dúvidas."""

    duvida = models.ForeignKey(Duvida, on_delete=models.CASCADE, related_name="refacoes")
    alternativa = models.ForeignKey(Alternativa, on_delete=models.SET_NULL, null=True, blank=True)
    acertou = models.BooleanField()
    nao_sei = models.BooleanField(default=False)
    segundos = models.PositiveIntegerField(default=0)
    auxilio = models.PositiveSmallIntegerField(default=0, help_text="Ajuda que o aluno viu nesta tentativa: 0 nenhuma, 1 explicação guiada, 2 resolução")
    viu_resolucao = models.BooleanField(default=False)
    criada = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["criada"]
        verbose_name = "refação de dúvida"
        verbose_name_plural = "refações de dúvidas"


class ExplicacaoGuiada(models.Model):
    """Metodologia Vortte, fase 2: a ajuda da 3ª tentativa no Banco de Dúvidas.

    Explica o raciocínio (o que a questão pede, que ideia usar, por onde começar) sem
    fazer a conta final nem dizer a alternativa. Desde 27/12 (pedido do César) é gerada
    pela IA na hora em que o aluno abre a 3ª tentativa, uma para cada aluno e cada vez
    que a questão entra no banco (duvida + rodada = Duvida.entrou_em), levando as
    respostas erradas dele. As antigas, uma por questão e sem dúvida, ficam só no histórico.
    """

    SITUACOES = [("gerando", "Gerando"), ("pronta", "Pronta"), ("erro", "Erro")]
    questao = models.ForeignKey(Questao, on_delete=models.CASCADE, related_name="explicacoes_guiadas")
    duvida = models.ForeignKey(Duvida, on_delete=models.CASCADE, null=True, blank=True, related_name="explicacoes")
    rodada = models.DateTimeField(null=True, blank=True, help_text="Duvida.entrou_em quando a explicação foi pedida")
    situacao = models.CharField(max_length=10, choices=SITUACOES, default="gerando")
    texto = models.TextField(blank=True)
    erro = models.CharField(max_length=500, blank=True)
    modelo = models.CharField(max_length=120, blank=True)
    # Prazos da fila (achado V7 da quinta auditoria, 30/12): contam da hora em que voltou para a fila no "Tentar de
    # novo" (vazia: a da criação) e da hora em que o worker pegou, não da criação.
    na_fila_em = models.DateTimeField(null=True, blank=True, editable=False)
    pego_em = models.DateTimeField(null=True, blank=True, editable=False)
    criada = models.DateTimeField(auto_now_add=True)
    atualizada = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "explicação guiada"
        verbose_name_plural = "explicações guiadas"

    def __str__(self):
        return f"Explicação guiada da questão {self.questao_id} ({self.situacao})"


class ConversaQuestao(models.Model):
    """Conversa do aluno com a IA sobre uma questão, na tela da resolução (core/conversa.py).

    Uma por aluno e questão, com o histórico guardado. Só abre para questão que o aluno
    já respondeu numa lista ou treino, porque é ali que ele vê o gabarito e a resolução.
    """

    aluno = models.ForeignKey(User, on_delete=models.CASCADE, related_name="conversas")
    questao = models.ForeignKey(Questao, on_delete=models.CASCADE, related_name="conversas")
    criada = models.DateTimeField(auto_now_add=True)
    atualizada = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-atualizada"]
        constraints = [models.UniqueConstraint(fields=["aluno", "questao"], name="uma_conversa_por_questao")]
        verbose_name = "conversa com a IA"
        verbose_name_plural = "conversas com a IA"

    def __str__(self):
        return f"{self.aluno} · questão {self.questao_id}"


class MensagemConversa(models.Model):
    """Uma mensagem da conversa: a pergunta do aluno ou a resposta da IA (com o custo da chamada)."""

    PAPEIS = [("aluno", "Aluno"), ("ia", "IA")]
    conversa = models.ForeignKey(ConversaQuestao, on_delete=models.CASCADE, related_name="mensagens")
    papel = models.CharField(max_length=5, choices=PAPEIS)
    texto = models.TextField()
    custo = models.FloatField(default=0, help_text="Custo da chamada à IA em dólar (só nas respostas da IA)")
    criada = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["criada", "pk"]
        indexes = [models.Index(fields=["papel", "criada"], name="msg_conversa_papel_criada")]
        verbose_name = "mensagem da conversa"
        verbose_name_plural = "mensagens das conversas"

    def __str__(self):
        return f"{self.get_papel_display()} em {self.criada:%d/%m/%Y %H:%M}"


class MapaAluno(models.Model):
    """Mapa do aluno no método Vortte (core/fila.py): o alvo e os nós que ele estuda.

    Alvo é uma área (antes do edital sair; banco = BNB, BASA, BBTS e Caixa) ou um concurso
    (um edital da base em core/mapa_alvos.json). Os nós são a camada 1 inteira mais o que o
    edital pede nas camadas 2 e 3, com todos os pré-requisitos, na ordem de estudo do mapa
    mestre (níveis Kumon). Trocar o alvo refaz a lista e mantém o progresso: o estado de cada
    nó fica em NoAluno, que não depende do alvo.

    Sessão = os 2 pomodoros (nó novo e revisão) terminados, sem olhar o dia (decisão do César,
    26/12): faltar um dia não atrasa a revisão. As revisões contam por sessão.
    """

    TIPOS = [("area", "Área"), ("concurso", "Concurso")]
    aluno = models.OneToOneField(User, on_delete=models.CASCADE, related_name="mapa_vortte")
    alvo = models.CharField(max_length=40, help_text="Id do alvo em core/mapa_alvos.json (área ou edital)")
    alvo_tipo = models.CharField(max_length=10, choices=TIPOS)
    alvo_nome = models.CharField(max_length=300)
    versao_mapa = models.CharField(max_length=300, blank=True, help_text="Versão do mapa mestre quando a lista foi montada")
    nos = models.JSONField(default=list, help_text="Ids dos nós do aluno, na ordem de estudo")
    sessoes = models.PositiveIntegerField(default=0, help_text="Sessões completas (2 pomodoros cada)")
    nivel_inicio = models.PositiveSmallIntegerField(null=True, blank=True, help_text="Nível em que começa, pela prova diagnóstica")
    niveis_fechados = models.JSONField(default=list, blank=True, help_text="Níveis com o teste de nível aprovado")
    alvos_anteriores = models.JSONField(default=list, help_text="Alvos trocados: [{alvo, nome, ate}]")
    criado = models.DateTimeField(auto_now_add=True)
    atualizado = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "mapa do aluno"
        verbose_name_plural = "mapas dos alunos"

    def __str__(self):
        return f"{self.aluno} · {self.alvo_nome}"


class NoAluno(models.Model):
    """Estado de um nó do mapa para um aluno (core/fila.py).

    Não feito (nunca começou), em andamento (numa folha: A, B ou C, ou na RX do próprio nó
    depois de falhar uma revisão), dominado (passou na folha C ou na prova diagnóstica) ou
    travado (3ª falha na mesma folha). Dominado entra na revisão: R1 a R4 nas sessões 1, 3, 7
    e 21 depois do domínio, sempre contadas a partir da última revisão aprovada. RX é a revisão
    extra pedida pela regra de falha (numerada por nó); aprovada, ocupa o lugar da próxima R.
    """

    SITUACOES = [("nao_feito", "Não feito"), ("andamento", "Em andamento"), ("dominado", "Dominado"), ("travado", "Travado")]
    FOLHAS = [("A", "Folha A"), ("B", "Folha B"), ("C", "Folha C"), ("RX", "RX do próprio nó")]
    aluno = models.ForeignKey(User, on_delete=models.CASCADE, related_name="nos_vortte")
    no = models.CharField(max_length=10, help_text="Id do nó no mapa mestre (ex.: N01)")
    situacao = models.CharField(max_length=10, choices=SITUACOES, default="nao_feito")
    folha = models.CharField(max_length=8, choices=FOLHAS, blank=True, help_text="Folha atual, quando em andamento")
    falhas = models.PositiveSmallIntegerField(default=0, help_text="Falhas na folha atual: 0 original, 1 vai para P1, 2 para P2, 3 trava")
    pela_diagnostica = models.BooleanField(default=False, help_text="Dominado pela prova diagnóstica, sem fazer as folhas")
    dominado_sessao = models.PositiveIntegerField(null=True, blank=True, help_text="Sessão em que dominou")
    revisoes = models.PositiveSmallIntegerField(default=0, help_text="Revisões aprovadas desde que dominou (0 a 4); a próxima é R(revisoes+1)")
    revisao_sessao = models.PositiveIntegerField(null=True, blank=True, help_text="Sessão em que cai a próxima R")
    rx_pendente = models.BooleanField(default=False, help_text="Tem revisão extra (RX) para fazer")
    rx_feitas = models.PositiveSmallIntegerField(default=0, help_text="RX já feitas neste nó (numeração RX1, RX2...)")
    rx_pedida_por = models.CharField(max_length=10, blank=True, help_text="Nó de cima cuja falha pediu a RX pendente")
    passos = models.JSONField(default=list, blank=True, help_text="Desvios que faltam antes da próxima tentativa (regra de falha)")
    rx_ja = models.JSONField(default=list, blank=True, help_text="Nós de baixo que já tiveram RX nesta falha")
    ajuda = models.BooleanField(default=False, help_text="Travou num nó sem pré-requisito (ou na P3): chamar ajuda")
    grupo = models.ForeignKey("GrupoRevisao", on_delete=models.SET_NULL, null=True, blank=True, related_name="+",
                              help_text="Revisão por nível, para nó dominado pela diagnóstica ou pelo teste de entrada")
    travado_sessao = models.PositiveIntegerField(null=True, blank=True)
    revisado_sessao = models.PositiveIntegerField(null=True, blank=True,
                                                  help_text="Sessão da última revisão feita (no máximo 1 por nó por sessão)")
    EVIDENCIAS = [("", "-"), ("diagnostica", "Na diagnóstica"), ("comprovado", "Comprovado"), ("fixado", "Fixado")]
    evidencia = models.CharField(max_length=12, choices=EVIDENCIAS, blank=True, default="", db_default="",
                                 help_text="Selo do nó dominado (César, 29/12): quanta prova há do domínio. Só mostra; a fila não usa")
    voltas_c = models.PositiveSmallIntegerField(default=0, db_default=0,
                                                help_text="Vezes que o nó voltou para a folha C: cada volta usa uma versão nova (Q9)")
    iniciado_em = models.DateTimeField(null=True, blank=True)
    dominado_em = models.DateTimeField(null=True, blank=True)
    atualizado = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        # Saiu do domínio (por qualquer regra da fila): o selo some e volta pelo caminho normal.
        if self.situacao != "dominado" and self.evidencia:
            self.evidencia = ""
            campos = kwargs.get("update_fields")
            if campos is not None and "situacao" in campos:
                kwargs["update_fields"] = [*campos, "evidencia"]
        super().save(*args, **kwargs)

    class Meta:
        ordering = ["aluno", "no"]
        constraints = [models.UniqueConstraint(fields=["aluno", "no"], name="um_estado_por_no")]
        indexes = [models.Index(fields=["aluno", "situacao"], name="noaluno_aluno_situacao")]
        verbose_name = "nó do aluno"
        verbose_name_plural = "nós dos alunos"

    def __str__(self):
        return f"{self.aluno} · {self.no} · {self.get_situacao_display()}"


class MovimentoNo(models.Model):
    """Histórico de cada nó do aluno: o que aconteceu, em qual folha, em qual sessão."""

    aluno = models.ForeignKey(User, on_delete=models.CASCADE, related_name="movimentos_nos")
    no = models.CharField(max_length=10)
    tipo = models.CharField(max_length=40)
    folha = models.CharField(max_length=20, blank=True)
    sessao = models.PositiveIntegerField(default=0)
    detalhe = models.JSONField(default=dict, blank=True)
    em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["em", "pk"]
        indexes = [models.Index(fields=["aluno", "no"], name="movno_aluno_no")]
        verbose_name = "movimento do nó"
        verbose_name_plural = "movimentos dos nós"

    def __str__(self):
        return f"{self.no} · {self.tipo} · sessão {self.sessao}"


class GrupoRevisao(models.Model):
    """Revisão por nível dos nós que a diagnóstica ou o teste de entrada deram como dominados.

    Decisão do César (26/12): em vez de uma revisão por nó, 1 folha de 10 questões misturando os
    nós do nível, com o calendário R1 a R4 do nível. Errou um nó: só ele sai do grupo, volta pela
    folha C e, quando dominar de novo, ganha calendário próprio.
    """

    aluno = models.ForeignKey(User, on_delete=models.CASCADE, related_name="grupos_revisao")
    nivel = models.PositiveSmallIntegerField()
    nos = models.JSONField(default=list, help_text="Nós que ainda estão no grupo")
    revisoes = models.PositiveSmallIntegerField(default=0, help_text="Revisões aprovadas (0 a 4); a próxima é R(revisoes+1)")
    revisao_sessao = models.PositiveIntegerField(null=True, blank=True, help_text="Sessão em que cai a próxima R do grupo")
    criado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["nivel", "pk"]
        verbose_name = "revisão por nível"
        verbose_name_plural = "revisões por nível"

    def __str__(self):
        return f"{self.aluno} · nível {self.nivel} · R{self.revisoes + 1}"


class Diagnostica(models.Model):
    """Prova diagnóstica inicial e testes de entrada de nível do método Vortte (core/diagnostica.py).

    Inicial: 1 questão por nó da camada 1 do mapa do aluno (43), no tempo-alvo. Entrada: antes de
    começar um nível das camadas 2 e 3, 2 questões por nó ainda não feito do nível. Cada item:
    {no, questao, certo, segundos}.
    """

    TIPOS = [("inicial", "Diagnóstica inicial"), ("entrada", "Teste de entrada do nível"), ("nivel", "Teste de nível"),
             ("simulado", "Simulado")]
    ESCOPOS = [("", "-"), ("camada1", "Simulado do núcleo"), ("final", "Simulado final")]
    SITUACOES = [("andamento", "Em andamento"), ("concluida", "Concluída")]
    aluno = models.ForeignKey(User, on_delete=models.CASCADE, related_name="diagnosticas")
    alvo = models.CharField(max_length=40)
    tipo = models.CharField(max_length=10, choices=TIPOS, default="inicial")
    nivel = models.PositiveSmallIntegerField(null=True, blank=True, help_text="Nível do teste de entrada")
    escopo = models.CharField(max_length=10, choices=ESCOPOS, blank=True, default="",
                              help_text="Simulado: do núcleo (ao fechar a camada 1) ou final (fim do mapa)")
    versao = models.PositiveSmallIntegerField(default=0, help_text="Simulado: 1, 2, 3... (cada versão tem questões novas)")
    situacao = models.CharField(max_length=10, choices=SITUACOES, default="andamento")
    itens = models.JSONField(default=list)
    resultado = models.JSONField(default=dict, blank=True)
    criada = models.DateTimeField(auto_now_add=True)
    concluida_em = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-criada"]
        verbose_name = "prova diagnóstica"
        verbose_name_plural = "provas diagnósticas"

    def __str__(self):
        return f"{self.aluno} · {self.get_tipo_display()} · {self.get_situacao_display()}"


class EtiquetasNo(models.Model):
    """Etiquetas de erro próprias de um nó (core/folhas.py): o erro típico do mapa quebrado em 2 ou 3
    variantes, com código G01-a, G01-b... Feitas pela IA uma vez e usadas em todas as folhas do nó."""

    no = models.CharField(max_length=10, unique=True)
    etiquetas = models.JSONField(default=list, help_text="[{codigo, descricao}]")
    criado = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "etiquetas do nó"
        verbose_name_plural = "etiquetas dos nós"

    def __str__(self):
        return f"{self.no} · {len(self.etiquetas)} etiquetas"


class FolhaGerada(models.Model):
    """Folha do método Vortte gerada pela IA sob demanda (core/folhas.py) e guardada para todos os alunos.

    Tipos: A, B, C (versao 0 original, 1 P1, 2 P2), R (revisão, numero = rodada do aluno: R1, R2..., RX),
    M (mini-folha de uma etiqueta), D (questões da diagnóstica e do teste de entrada), T (teste de nível),
    P3 (sob medida, só de um aluno) e S (simulado de um alvo, core/simulado.py; no = "SIM"). As questões ficam no lote, com Questao.no, Questao.folha e a
    etiqueta de cada alternativa errada.
    """

    TIPOS = [("A", "Folha A"), ("B", "Folha B"), ("C", "Folha C"), ("R", "Revisão"), ("M", "Mini-folha"),
             ("D", "Diagnóstica"), ("T", "Teste de nível"), ("P3", "P3 sob medida"), ("S", "Simulado")]
    SITUACOES = [("pendente", "Na fila"), ("gerando", "Gerando"), ("pronta", "Pronta"), ("erro", "Erro")]
    no = models.CharField(max_length=10)
    tipo = models.CharField(max_length=3, choices=TIPOS)
    versao = models.PositiveSmallIntegerField(default=0, help_text="A, B e C: 0 original, 1 P1, 2 P2")
    numero = models.PositiveSmallIntegerField(default=0, help_text="R: rodada (1, 2, 3...)")
    etiqueta = models.CharField(max_length=20, blank=True, default="", help_text="M: etiqueta da mini-folha")
    aluno = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True, help_text="Só na P3 sob medida")
    alvo = models.CharField(max_length=40, blank=True, default="",
                            help_text="S: alvo do simulado (numero 1 = do núcleo, 2 = final; versao = 1, 2, 3...)")
    pedida_por = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+",
                                   help_text="Aluno que pôs a folha na fila: o gasto da geração conta no teto dele")
    situacao = models.CharField(max_length=10, choices=SITUACOES, default="pendente")
    lote = models.ForeignKey(Lote, on_delete=models.PROTECT, null=True, blank=True)
    contexto = models.JSONField(default=dict, blank=True, help_text="P3: erros do aluno que a folha mira")
    erro = models.TextField(blank=True)
    urgente = models.BooleanField(default=False, db_default=False,
                                  help_text="Um aluno espera esta folha na tela agora: o worker gera antes (achado Q17)")
    criada = models.DateTimeField(auto_now_add=True)
    atualizada = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["criada"]
        indexes = [models.Index(fields=["no", "tipo", "versao", "numero"], name="folha_chave"),
                   models.Index(fields=["situacao"], name="folha_situacao")]
        # Uma folha viva (na fila, gerando ou pronta) por chave: dois pedidos ao mesmo tempo não geram
        # duas (achado B16 da auditoria de 28/12). Folhas com erro ficam de fora, para a fila refazer.
        constraints = [models.UniqueConstraint(
            "no", "tipo", "versao", "numero", "etiqueta", "alvo", Coalesce("aluno", models.Value(0)),
            condition=~models.Q(situacao="erro"), name="folha_ativa_unica")]
        verbose_name = "folha gerada"
        verbose_name_plural = "folhas geradas"

    def nome(self):
        if self.tipo in ("A", "B", "C"):
            v = self.versao
            return f"{self.no}-{self.tipo}" + ("" if not v else f"-P{v}" if v <= 2 else f"-v{v}")  # 3 em diante: volta à C
        if self.tipo == "R":
            return f"{self.no}-R (rodada {self.numero})"
        if self.tipo == "M":
            return f"{self.no}-M-{self.etiqueta.rsplit('-', 1)[-1]}"
        if self.tipo == "S":
            return f"Simulado {'do núcleo' if self.numero == 1 else 'final'} {self.alvo} v{self.versao}"
        return f"{self.no}-{self.tipo}"

    def __str__(self):
        return f"{self.nome()} · {self.get_situacao_display()}"


class RespostaMetodo(models.Model):
    """Cada resposta do aluno no método Vortte (folhas, revisões, diagnóstica e testes), questão por questão
    (core/respostas_metodo.py). É só registro, para Desempenho, Banco de Dúvidas, Perfil e a conversa com a IA:
    quem decide se o nó fica dominado, em andamento ou travado é a fila (core/fila.py, core/sessao.py).
    As respostas de uma mesma entrega têm o mesmo `entrega` (folha ou revisão entregue, ou a prova inteira)."""

    ORIGENS = [("folha", "Folha"), ("revisao", "Revisão"), ("prova", "Diagnóstica ou teste")]
    aluno = models.ForeignKey(User, on_delete=models.CASCADE, related_name="respostas_metodo")
    questao = models.ForeignKey(Questao, on_delete=models.CASCADE, related_name="+")
    alternativa = models.ForeignKey(Alternativa, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    certo = models.BooleanField(help_text="Marcou a alternativa certa (mesmo fora do tempo)")
    segundos = models.PositiveIntegerField(default=0)
    no = models.CharField(max_length=10, blank=True)
    origem = models.CharField(max_length=10, choices=ORIGENS)
    rotulo = models.CharField(max_length=120, help_text="Nome da entrega no Desempenho")
    entrega = models.CharField(max_length=40, db_index=True)
    sessao = models.PositiveIntegerField(null=True, blank=True, help_text="Sessão (ciclo) do método em que respondeu; vazio nas antigas")
    viu_gabarito = models.BooleanField(default=False, help_text="O app mostrou o gabarito e a resolução depois da entrega")
    criada = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["criada", "pk"]
        indexes = [models.Index(fields=["aluno", "questao"], name="respmet_aluno_questao")]
        verbose_name = "resposta no método"
        verbose_name_plural = "respostas no método"

    def __str__(self):
        return f"{self.aluno} · {self.rotulo} · {'certa' if self.certo else 'errada'}"


class PedidoEdital(models.Model):
    """Concurso que o aluno escreveu no cadastro e não está na base de editais (core/editais_pedidos.py).

    A IA busca o edital só em site oficial (banca ou órgão público) e lista o conteúdo de matemática e
    os nós do mapa que ele pede. A equipe confere no admin: aprovado, vira um alvo do método (id P<pk>)
    e os alunos que pediram passam a estudar por ele, sem perder progresso."""

    SITUACOES = [("pesquisando", "IA buscando"), ("pronto", "Para conferir"), ("nao_achou", "IA não achou"),
                 ("erro", "Erro"), ("aprovado", "Na base"), ("descartado", "Descartado")]
    concurso = models.CharField(max_length=150)
    cargo = models.CharField(max_length=150)
    chave = models.CharField(max_length=320, db_index=True, help_text="Concurso e cargo normalizados, para juntar pedidos iguais")
    alunos = models.ManyToManyField(User, related_name="editais_pedidos", blank=True)
    situacao = models.CharField(max_length=12, choices=SITUACOES, default="pesquisando")
    orgao = models.CharField(max_length=300, blank=True, help_text="Nome do órgão como está no edital")
    cargo_edital = models.CharField(max_length=300, blank=True)
    banca = models.CharField(max_length=120, blank=True)
    ano = models.CharField(max_length=10, blank=True)
    url_edital = models.URLField(max_length=500, blank=True)
    itens = models.JSONField(default=list, blank=True, help_text="Conteúdo de matemática do edital, item por item")
    nos = models.JSONField(default=list, blank=True, help_text="Nós do mapa que o edital pede (sugestão da IA, conferida pela equipe)")
    fontes = models.JSONField(default=list, blank=True, help_text="Páginas que a busca citou")
    observacao = models.TextField(blank=True)
    erro = models.TextField(blank=True)
    revisado_por = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    revisado_em = models.DateTimeField(null=True, blank=True)
    criado = models.DateTimeField(auto_now_add=True)
    atualizado = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-criado"]
        verbose_name = "edital pedido"
        verbose_name_plural = "editais pedidos"

    def __str__(self):
        return f"{self.concurso} · {self.cargo} · {self.get_situacao_display()}"


class FolhaAberta(models.Model):
    """Folha ou revisão do Método que o aluno abriu e ainda não entregou (achado A2 da auditoria, 27/12).

    O servidor guarda as questões que entregou e a hora em que o aluno abriu. A correção usa só essas
    questões (as que não vierem contam como em branco) e o tempo medido aqui; o gabarito volta só delas."""

    aluno = models.ForeignKey(User, on_delete=models.CASCADE, related_name="folhas_abertas")
    chave = models.CharField(max_length=80, help_text="folha:<nó> ou rev:<tipo>:<nó ou grupo>")
    item = models.JSONField(default=dict)
    ids = models.JSONField(default=list)
    aberta_em = models.DateTimeField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["aluno", "chave"], name="folha_aberta_unica")]
        verbose_name = "folha aberta"
        verbose_name_plural = "folhas abertas"

    def __str__(self):
        return f"{self.aluno} · {self.chave}"


class TesteCustoIA(models.Model):
    """Teste de custo da IA disparado pela equipe no admin (core/teste_custo.py, pedido do César em 28/12).

    O worker gera, com a IA de verdade, uma diagnóstica (folha D dos nós da camada 1) e as folhas A, B e C
    de alguns nós, pelo mesmo caminho das folhas do método (pedido, conferência e troca das reprovadas),
    e guarda tudo só aqui: nada vira Questao, Lote ou FolhaGerada e nenhum aluno vê. Cada item guarda o
    custo real que o OpenRouter informou. O teste para sozinho ao chegar em `limite` dólares."""

    SITUACOES = [("rodando", "Rodando"), ("pronto", "Pronto"), ("parado", "Parado")]
    criado_por = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    situacao = models.CharField(max_length=10, choices=SITUACOES, default="rodando")
    motivo = models.CharField(max_length=300, blank=True, help_text="Por que parou")
    limite = models.DecimalField(max_digits=6, decimal_places=2, help_text="Gasto máximo do teste, em dólar")
    modelo = models.CharField(max_length=120, blank=True)
    nos = models.JSONField(default=list, blank=True, help_text="Nós das folhas A, B e C")
    custo_etiquetas = models.FloatField(default=0, help_text="Etiquetas de erro geradas para os nós que ainda não tinham")
    chamadas_etiquetas = models.PositiveIntegerField(default=0)
    criado = models.DateTimeField(auto_now_add=True)
    terminado = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-criado"]
        verbose_name = "teste de custo da IA"
        verbose_name_plural = "testes de custo da IA"

    def __str__(self):
        return f"Teste de custo {self.pk} · {self.get_situacao_display()}"


class ItemTesteCusto(models.Model):
    """Uma folha gerada no teste de custo: a folha D de um nó (diagnóstica) ou a A, B ou C de um nó."""

    SITUACOES = [("pendente", "Na fila"), ("gerando", "Gerando"), ("pronto", "Pronto"), ("reprovado", "Reprovado na conferência"),
                 ("erro", "Erro"), ("pulado", "Não gerado")]
    teste = models.ForeignKey(TesteCustoIA, on_delete=models.CASCADE, related_name="itens")
    ordem = models.PositiveIntegerField()
    grupo = models.CharField(max_length=12, choices=[("diagnostica", "Diagnóstica"), ("folhas", "Folhas A, B e C")])
    no = models.CharField(max_length=10)
    tipo = models.CharField(max_length=2)
    situacao = models.CharField(max_length=10, choices=SITUACOES, default="pendente")
    questoes = models.PositiveIntegerField(default=0)
    custo = models.FloatField(default=0)
    chamadas = models.PositiveIntegerField(default=0)
    entrada = models.PositiveIntegerField(default=0, help_text="Tokens de entrada")
    saida = models.PositiveIntegerField(default=0, help_text="Tokens de saída (com o raciocínio)")
    segundos = models.FloatField(default=0)
    refeitas = models.PositiveIntegerField(default=0, help_text="Questões reescritas depois da conferência")
    estimadas = models.PositiveIntegerField(default=0, db_default=0, help_text="Chamadas que caíram antes da resposta: custo estimado")
    material = models.JSONField(default=dict, blank=True)
    erro = models.TextField(blank=True)
    atualizado = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["teste", "ordem"]
        verbose_name = "item do teste de custo"
        verbose_name_plural = "itens do teste de custo"


class TeoriaNo(models.Model):
    """Teoria curta de um nó do método (core/teoria.py, César, 29/12). A IA escreve o rascunho uma vez, a equipe
    confere e publica no admin, e todos os alunos leem a mesma. `texto` é o rascunho que a equipe edita;
    `publicado` é o que o aluno vê (fica no ar enquanto uma versão nova não é publicada)."""

    SITUACOES = [("gerando", "IA escrevendo"), ("conferir", "Para conferir"), ("publicada", "Publicada"), ("erro", "Erro")]
    no = models.CharField(max_length=10, unique=True)
    situacao = models.CharField(max_length=10, choices=SITUACOES, default="gerando")
    texto = models.TextField(blank=True, help_text="Rascunho (o que a IA escreveu, com as edições da equipe)")
    publicado = models.TextField(blank=True, help_text="O que o aluno vê")
    versao = models.PositiveSmallIntegerField(default=0)
    comentario = models.TextField(blank=True, help_text="O que a equipe pediu para mudar na nova versão")
    conferido = models.BooleanField(default=False, help_text="A conferência resolveu o exemplo e a resposta bateu")
    nota_conferencia = models.TextField(blank=True)
    erro = models.TextField(blank=True)
    modelo = models.CharField(max_length=120, blank=True)
    custo = models.FloatField(default=0, help_text="Gasto com a IA em dólar, somando as versões")
    pedida_por = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    conferida_por = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    publicada_em = models.DateTimeField(null=True, blank=True)
    criada = models.DateTimeField(auto_now_add=True)
    atualizada = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["no"]
        verbose_name = "teoria do nó"
        verbose_name_plural = "teorias dos nós"

    def __str__(self):
        return f"{self.no} · {self.get_situacao_display()}"
