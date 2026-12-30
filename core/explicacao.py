"""Explicação guiada da escada de auxílio (Metodologia Vortte, fase 2).

Na 3ª tentativa de uma questão do Banco de Dúvidas o aluno recebe uma explicação do
raciocínio, sem a conta final nem a alternativa. Desde 27/12 (pedido do César: "essa
explicação tem que ser gerada na hora que o aluno for realizar a sessão da terceira
tentativa") ela é gerada quando o aluno abre a 3ª tentativa, nunca antes: uma para cada
aluno e cada vez que a questão entra no banco, com as respostas erradas dele no pedido.
Enquanto a IA prepara, a tela mostra o aviso e confere sozinha. Quem gera é o
vortte-worker, para o aluno não ficar preso esperando a IA dentro da requisição.
O teto diário de gasto (core/gasto.py) vale aqui também.
"""

import os
import re
from datetime import timedelta

from .conexao import fechar_conexoes_velhas
from django.utils import timezone

PRAZO = timedelta(minutes=10)
MSG_TETO = "A IA atingiu o limite de hoje. Tente de novo amanhã ou siga sem a explicação."
MSG_FALHA = "A explicação não ficou pronta. Tente de novo ou siga sem ela."
LETRAS = "ABCDE"


def _etiquetas(no):
    """{código: descrição} das etiquetas de erro do nó (questões do método)."""
    if not no:
        return {}
    from .models import EtiquetasNo

    e = EtiquetasNo.objects.filter(no=no).first()
    return {x.get("codigo"): x.get("descricao") for x in (e.etiquetas if e else []) if isinstance(x, dict)}


def erros_do_aluno(d):
    """O que o aluno marcou de errado nesta passagem da questão pelo banco, em ordem:
    o erro que a trouxe (lista, treino ou método) e as refações no banco."""
    from .models import RefacaoDuvida, RespostaMetodo

    if d is None:
        return []
    marcas = []  # (quando, alternativa ou None para "Não sei")
    r = d.origem
    if r is not None and r.estado == "Não sei":
        marcas.append((d.entrou_em, None))
    elif r is not None and r.alternativa_id and not r.alternativa.correta:
        marcas.append((d.entrou_em, r.alternativa))
    elif r is None:
        # Veio do método: a resposta errada gravada junto com a entrada no banco.
        m = (RespostaMetodo.objects.filter(aluno_id=d.aluno_id, questao_id=d.questao_id, certo=False,
                                           criada__lte=d.entrou_em + timedelta(minutes=1))
             .select_related("alternativa").order_by("-criada").first())
        if m:
            marcas.append((m.criada, m.alternativa))
    for x in RefacaoDuvida.objects.filter(duvida=d, acertou=False, criada__gte=d.entrou_em).select_related("alternativa"):
        marcas.append((x.criada, None if x.nao_sei else x.alternativa))
    marcas.sort(key=lambda m: m[0])
    rotulos = _etiquetas(d.questao.no)
    out = []
    for _, a in marcas:
        if a is None:
            out.append("marcou \"Não sei resolver\"")
            continue
        t = f"marcou {LETRAS[a.ordem]}) {a.texto}"
        desc = rotulos.get(a.etiqueta)
        if desc:
            t += f" (erro típico de quem marca essa: {desc})"
        out.append(t)
    return out


def prompt(q, erros=()):
    from .ia import ESCRITA

    alts = sorted(q.alternativa_set.all(), key=lambda a: a.ordem)
    opcoes = "\n".join(f"{LETRAS[a.ordem]}) {a.texto}" for a in alts)
    certa = next((LETRAS[a.ordem] for a in alts if a.correta), "?")
    tentativas = "\n".join(f"- {n}ª tentativa: {e}" for n, e in enumerate(erros, 1)) or "- (não registradas)"
    return f"""Você é professor de concursos e está ajudando um aluno que já errou esta questão duas vezes.
Escreva uma EXPLICAÇÃO GUIADA do raciocínio para ele tentar de novo sozinho.

Regras:
- Diga o que a questão pede, quais dados importam, que ideia ou fórmula usar e o primeiro passo.
- Pode montar a expressão, mas NÃO faça a conta final, NÃO dê o valor final e NÃO diga a alternativa.
- Olhe o que o aluno marcou nas tentativas erradas e mostre, sem humilhar, onde esse raciocínio costuma escorregar. Não diga qual alternativa é a certa nem elimine alternativas uma a uma.
- Aponte a armadilha mais comum dessa questão, se houver.
- De 4 a 8 frases curtas ou passos numerados, falando com o aluno por "você", em português do Brasil.
- Organize em linhas: uma frase de abertura, depois passos numerados (1., 2., 3.), um por linha (no JSON, \\n entre as linhas e \\n\\n entre os blocos). Conta montada fica em destaque entre \\[ e \\] na linha de baixo do passo. A armadilha vai num parágrafo próprio começando com **Cuidado:**. Pode usar **negrito** no que importa; nada de títulos, tabelas ou HTML.
{ESCRITA}
Retorne somente JSON válido neste formato, sem markdown: {{"explicacao":"..."}}

Questão (assunto: {q.conteudo}):
{q.enunciado}

Alternativas:
{opcoes}

O que este aluno fez nas tentativas erradas:
{tentativas}

Gabarito (só para você, não revele): {certa}
Resolução completa (só para você, não copie a conta final):
{q.resolucao}
"""


def _limpo(t):
    return re.sub(r"[\s\\{}()\[\]$]", "", str(t or "")).lower()


def validador(q):
    """Confere o formato e barra explicação que entrega a resposta da alternativa certa."""
    certa = next((a.texto for a in q.alternativa_set.all() if a.correta), "")

    def validar(d):
        texto = d.get("explicacao") if isinstance(d, dict) else None
        if not isinstance(texto, str) or not 40 <= len(texto.strip()) <= 4000:
            raise ValueError("explicação vazia ou grande demais")
        alvo = _limpo(certa)
        # Resposta curta ("12", "R$ 3") aparece em qualquer texto; só confere as que identificam a alternativa.
        if len(alvo) >= 4 and alvo in _limpo(texto):
            raise ValueError("a explicação entregou a alternativa certa")

    return validar


def _modelo():
    from .treino_livre import _modelo as m

    return m()[:120]


def gerar(pk):
    """Gera e grava a explicação. Roda no vortte-worker (ou na hora, em teste)."""
    from .ia import gerar_material
    from .gasto import TetoIAAtingido
    from .models import ExplicacaoGuiada

    fechar_conexoes_velhas()
    e = ExplicacaoGuiada.objects.select_related("questao", "duvida").get(pk=pk)
    if e.situacao != "gerando":
        return e
    q = e.questao
    try:
        from .gasto import por_aluno

        with por_aluno(e.duvida.aluno_id):
            material = gerar_material(prompt(q, erros_do_aluno(e.duvida)), validador=validador(q))
        from .latex import embrulhar_comandos

        e.texto, e.situacao, e.erro, e.modelo = embrulhar_comandos(material["explicacao"].strip()), "pronta", "", _modelo()
    except TetoIAAtingido:
        e.situacao, e.erro = "erro", MSG_TETO
    except Exception as exc:
        e.situacao, e.erro = "erro", str(exc)[:500]
    e.save()
    return e


def atual(d):
    """A explicação desta passagem da questão pelo banco (ou None, se o aluno ainda não abriu a 3ª tentativa)."""
    from .models import ExplicacaoGuiada

    return ExplicacaoGuiada.objects.filter(duvida=d, rodada=d.entrou_em).order_by("-criada").first()


def abrir(d):
    """O aluno abriu a 3ª tentativa (ou pediu de novo): gera a explicação agora, se ainda não
    existe ou se a anterior deu erro. A que está pronta ou gerando é reaproveitada."""
    from .gasto import aluno_atingiu, atingido
    from .models import ExplicacaoGuiada

    vencer_paradas()
    e = atual(d)
    if e is not None and e.situacao != "erro":
        return e
    if e is None:
        e = ExplicacaoGuiada(questao_id=d.questao_id, duvida=d, rodada=d.entrou_em)
    if atingido() or aluno_atingiu(d.aluno_id):
        e.situacao, e.erro = "erro", MSG_TETO
    else:
        # Volta para a fila agora: os prazos contam daqui, não da criação (achado V7 da quinta auditoria, 30/12: o
        # "Tentar de novo" do dia seguinte vencia antes de o worker pegar).
        e.situacao, e.erro, e.na_fila_em, e.pego_em = "gerando", "", timezone.now(), None
    e.save()
    if e.situacao == "gerando":
        _disparar(e.pk)
        e.refresh_from_db()
    return e


FILA_MAX = timedelta(hours=2)  # na fila sem o worker pegar: o worker parou


def vencer_paradas():
    """O prazo conta de quando o worker pegou a explicação (pego_em), não de quando ela entrou na fila (achado Q16 da
    auditoria de 30/12: a que esperava a vez atrás de uma folha grande vencia sem nunca ter sido tentada). Na fila,
    conta da hora em que entrou nela da última vez (na_fila_em; vazia, a da criação), e não da criação: o "Tentar de
    novo" reaproveita a linha antiga (achado V7 da quinta auditoria)."""
    from django.db.models import Q
    from django.db.models.functions import Coalesce

    from .models import ExplicacaoGuiada

    agora = timezone.now()
    pegas = Q(pego_em__lt=agora - PRAZO)
    paradas = Q(pego_em__isnull=True, fila_desde__lt=agora - FILA_MAX)
    (ExplicacaoGuiada.objects.filter(situacao="gerando").annotate(fila_desde=Coalesce("na_fila_em", "criada"))
     .filter(pegas | paradas).update(situacao="erro", erro="A geração demorou demais."))


def _disparar(pk):
    """O vortte-worker pega da fila. Em teste, gera na hora."""
    if os.getenv("TREINO_LIVRE_SINCRONO") == "1":
        gerar(pk)


def para_aluno(e):
    """O que a tela do aluno recebe sobre a explicação. "faltando": a 3ª tentativa ainda não foi aberta."""
    if e is None:
        return dict(situacao="faltando")
    if e.situacao == "pronta":
        return dict(situacao="pronta", texto=e.texto)
    if e.situacao == "erro":
        return dict(situacao="erro", erro=e.erro if e.erro in (MSG_TETO,) else MSG_FALHA)
    return dict(situacao="gerando")
