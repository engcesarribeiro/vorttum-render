"""Teoria sob demanda do método Vortte (César, 29/12: "Os 4", com a teoria começando por 5 nós).

Uma teoria curta por nó, de 250 a 400 palavras, em 7 partes: o que é, por que funciona, quando usar, passo a
passo, exemplo resolvido, o erro deste nó (o erro típico e cada etiqueta, com como evitar) e quando não vale.

Produção: a equipe pede no admin (aba Teoria) os rascunhos de alguns nós; o vortte-worker gera um por vez. A IA
recebe só dados do mapa (nome, erro típico, etiquetas, pré-requisitos e tempo-alvo), sem busca na internet e sem
questão de prova. Uma segunda chamada resolve o exemplo sem ver a resposta; não bateu, reescreve até 2 vezes; ainda
errado, o rascunho fica marcado. O César lê, edita e publica no admin. Só a teoria publicada aparece para o aluno,
e abrir a teoria não gasta IA. Não usa dado do aluno.
"""

import os
import re
import unicodedata

from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone

from . import fila
from .conexao import fechar_conexoes_velhas

PALAVRAS = (150, 600)  # o pedido é de 250 a 400; aceita uma folga
REESCRITAS = 2
PARTES = [("o_que_e", "O que é"), ("por_que", "Por que funciona"), ("quando_usar", "Quando usar"),
          ("passos", "Passo a passo"), ("exemplo", "Exemplo resolvido"), ("erros", "O erro deste nó"),
          ("quando_nao_vale", "Quando não vale")]


def _etiquetas(no):
    from .models import EtiquetasNo

    e = EtiquetasNo.objects.filter(no=no).first()
    return [x for x in (e.etiquetas if e else []) if isinstance(x, dict) and x.get("codigo")]


def prompt(no, comentario=""):
    from .ia import ESCRITA

    x = fila._por_id()[no]
    pres = "\n".join(f"- {p}: {fila._por_id()[p]['nome']}" for p in x["pre"]) or "- (nenhum)"
    etqs = "\n".join(f"- {e['codigo']}: {e.get('descricao', '')}" for e in _etiquetas(no)) or "- (ainda sem etiquetas: use o erro típico)"
    pedido = f"\nO revisor pediu esta mudança na versão anterior: {comentario}\n" if comentario else ""
    return f"""Você é professor de matemática para concursos de nível médio. Escreva a TEORIA CURTA de um nó do método,
para o aluno ler no celular antes da folha de exercícios ou depois de errar. Ele pode ter a base fraca.

Nó {no}: {x['nome']}
Erro típico do nó (o erro que este nó treina a evitar): {x['erro']}
Variantes do erro (etiquetas):
{etqs}
Pré-requisitos (o aluno já passou por eles):
{pres}
Tempo-alvo por questão na prova: {x['tempo']} segundos.
{pedido}
Regras:
- De 250 a 400 palavras no total. Frases curtas, português do Brasil, falando com o aluno por "você".
- Sem demonstração longa. Explique o porquê em palavras simples.
- O exemplo resolvido é uma questão curta que você inventa, no estilo de concurso, resolvida pelos passos. Não copie questão de prova.
- Em "erros", uma linha por etiqueta (ou só o erro típico): o que o aluno faz de errado e como evitar.
- Nada de títulos com #, tabelas ou HTML. Pode usar **negrito** no que importa.
{ESCRITA}
Retorne somente JSON válido neste formato, sem markdown:
{{"o_que_e": "2 ou 3 frases", "por_que": "o motivo", "quando_usar": "como reconhecer no enunciado",
"passos": ["passo 1", "passo 2", "de 3 a 5 passos"],
"exemplo": {{"enunciado": "a questão", "resolucao": "a resolução pelos passos", "resposta": "o valor final, curto"}},
"erros": [{{"etiqueta": "{no}-a", "como_evitar": "o que ele faz de errado e como evitar"}}],
"quando_nao_vale": "o caso em que o procedimento não serve"}}
"""


def prompt_conferir(enunciado):
    return f"""Resolva a questão abaixo com cuidado e dê só a resposta final, curta.
Retorne somente JSON válido neste formato, sem markdown: {{"resposta": "..."}}

{enunciado}
"""


def _texto(d):
    """Junta as partes num texto só, que o revisor edita no admin e o aluno lê."""
    blocos = []
    for chave, titulo in PARTES:
        v = d.get(chave)
        if chave == "passos":
            corpo = "\n".join(f"{k}. {p.strip()}" for k, p in enumerate(v, 1))
        elif chave == "exemplo":
            corpo = f"{v['enunciado'].strip()}\n\n{v['resolucao'].strip()}\n\n**Resposta:** {v['resposta'].strip()}"
        elif chave == "erros":
            corpo = "\n".join(f"- **{e.get('etiqueta', '').strip()}**: {e.get('como_evitar', '').strip()}".replace("- ****: ", "- ")
                              for e in v)
        else:
            corpo = str(v).strip()
        blocos.append(f"**{titulo}**\n{corpo}")
    return "\n\n".join(blocos)


def palavras(texto):
    return len(re.findall(r"[A-Za-zÀ-ÿ0-9]+", re.sub(r"\\\(.*?\\\)|\\\[.*?\\\]", " x ", texto or "", flags=re.S)))


def validar(d):
    if not isinstance(d, dict):
        raise ValueError("formato errado")
    for chave in ("o_que_e", "por_que", "quando_usar", "quando_nao_vale"):
        if not isinstance(d.get(chave), str) or not d[chave].strip():
            raise ValueError(f"falta {chave}")
    if not isinstance(d.get("passos"), list) or not 2 <= len(d["passos"]) <= 7 or not all(isinstance(p, str) and p.strip() for p in d["passos"]):
        raise ValueError("passos")
    ex = d.get("exemplo")
    if not isinstance(ex, dict) or not all(isinstance(ex.get(k), str) and ex[k].strip() for k in ("enunciado", "resolucao", "resposta")):
        raise ValueError("exemplo")
    if not isinstance(d.get("erros"), list) or not d["erros"] or not all(isinstance(e, dict) and e.get("como_evitar") for e in d["erros"]):
        raise ValueError("erros")
    n = palavras(_texto(d))
    if not PALAVRAS[0] <= n <= PALAVRAS[1]:
        raise ValueError(f"{n} palavras")


def _valida_resposta(d):
    if not isinstance(d, dict) or not isinstance(d.get("resposta"), str) or not d["resposta"].strip():
        raise ValueError("sem resposta")


def _normal(t):
    t = unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode().lower()
    t = re.sub(r"\\text\{([^}]*)\}", r"\1", t)
    # \frac{3}{4} (e \dfrac, \tfrac) vira 3/4 antes de tirar os comandos; senão sobrava "34" (29/12: frações
    # e razões davam "a conta do exemplo não bateu" com a resposta certa)
    t = re.sub(r"\\[dt]?frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}", r"(\1)/(\2)", t)
    t = re.sub(r"\\(cdot|times)", "*", t)
    t = re.sub(r"\\[a-z]+|[\s\\{}\[\]$]|r\$", "", t)
    t = re.sub(r"(?<=\d)\.(?=\d{3}(?!\d))", "", t)  # 1.200 é mil e duzentos (português)
    return t.replace(",", ".")


_NUM = r"-?\d+(?:\.\d+)?"


def valores(t):
    """Os valores numéricos de uma resposta: fração (3/4, (3)/(4)) e razão (3:4) viram 0,75; porcentagem fica como
    está (75% e 75 batem). Assim 3/4, \\frac{3}{4} e 0,75 dão o mesmo valor."""
    s = _normal(t)
    saida = []
    for m in re.finditer(rf"\(?({_NUM})\)?\s*([/:])\s*\(?({_NUM})\)?|({_NUM})", s):
        if m.group(1) is not None:
            a, b = float(m.group(1)), float(m.group(3))
            saida.append(a / b if b else float("nan"))
        else:
            saida.append(float(m.group(4)))
    return saida


def _perto(x, y):
    return abs(x - y) <= 1e-6 * max(1.0, abs(y))


def bate(a, b):
    """A resposta da conferência bate com a do exemplo? Compara os valores (fração, razão e decimal valem igual:
    3/4, \\frac{3}{4}, 3:4 e 0,75). Se um lado tem um valor só, basta ele aparecer no outro ("3/4, ou seja, 0,75").
    Sem número, compara o texto."""
    va, vb = valores(a), valores(b)
    if va and vb:
        if len(vb) == 1:
            return any(_perto(vb[0], x) for x in va)
        if len(va) == 1:
            # O rascunho (b) tem vários números e a conferência um só: todos têm que ser ele (achado Q42 da
            # auditoria de 30/12: "R$ 1.200,00 em 3 meses" passava com uma conferência que só achou "3").
            return all(_perto(va[0], y) for y in vb)
        return len(va[:3]) == len(vb[:3]) and all(_perto(x, y) for x, y in zip(va[:3], vb[:3]))
    na, nb = _normal(a), _normal(b)
    return bool(na) and (na in nb or nb in na)


def _esforco_conferir():
    from .folhas import _esforco

    return _esforco()


def _modelo():
    from .treino_livre import _modelo as m

    return m()[:120]


def gerar(pk):
    """Gera (e confere) o rascunho. Roda no vortte-worker, ou na hora em teste."""
    from .gasto import TetoIAAtingido, medir
    from .ia import gerar_material
    from .latex import garantir_latex
    from .models import TeoriaNo

    fechar_conexoes_velhas()
    t = TeoriaNo.objects.get(pk=pk)
    if t.situacao != "gerando":
        return t
    nota = ""
    m = dict(custo=0.0)
    try:
        with medir() as m:
            for k in range(REESCRITAS + 1):
                d = gerar_material(prompt(t.no, t.comentario), validador=validar)
                # Mesmo esforço da conferência das folhas (achado Q42 da auditoria de 30/12; antes era baixo).
                conf = gerar_material(prompt_conferir(d["exemplo"]["enunciado"]), validador=_valida_resposta,
                                      esforco=_esforco_conferir())
                ok = bate(conf["resposta"], d["exemplo"]["resposta"])
                if ok:
                    break
                nota = (f"A conferência achou {conf['resposta'].strip()[:80]} no exemplo, e o rascunho diz "
                        f"{d['exemplo']['resposta'].strip()[:80]}. Confira a conta do exemplo.")
        t.texto = garantir_latex(_texto(d))
        t.conferido, t.nota_conferencia = ok, "" if ok else nota
        t.situacao, t.erro, t.modelo = "conferir", "", _modelo()
    except TetoIAAtingido:
        t.situacao, t.erro = "erro", "A IA atingiu o limite de hoje. Peça de novo amanhã."
    except Exception as exc:
        t.situacao, t.erro = "erro", str(exc)[:500]
    finally:
        # O que a IA gastou entra no card mesmo quando a teoria dá erro (achado Q41 da auditoria de 30/12).
        t.custo = round(t.custo + m["custo"], 6)
    t.save()
    return t


def passo():
    """Uma teoria por vez, para o worker, na ordem em que foram pedidas.

    Sem prazo para quem espera na fila (29/12: com os 43 pedidos de uma vez, o prazo de 10 minutos contava desde o
    pedido e marcou como erro os 10 últimos, que ainda esperavam a vez). A que o worker pega vai para o fim da fila
    antes de gerar: se o worker cair no meio, ela é tentada de novo depois das outras, sem travar a fila."""
    from .models import TeoriaNo

    t = TeoriaNo.objects.filter(situacao="gerando").order_by("atualizada", "pk").first()
    if not t:
        return None
    TeoriaNo.objects.filter(pk=t.pk).update(atualizada=timezone.now())
    return gerar(t.pk)


def _disparar(pk):
    if os.getenv("TREINO_LIVRE_SINCRONO") == "1":
        gerar(pk)


def nos_da_camada_1():
    """Os 43 nós da camada 1, na ordem do mapa (é por eles que a teoria começa)."""
    por_id = fila._por_id()
    return sorted((i for i, n in por_id.items() if n["camada"] == 1),
                  key=lambda i: (por_id[i]["nivel"] or 999, por_id[i]["sequencia"] or 9999, i))


@transaction.atomic
def pedir(no, comentario="", por=None):
    """Põe o rascunho do nó na fila do worker. Publicada fica no ar até a nova versão ser publicada."""
    from .models import TeoriaNo

    if no not in fila._por_id():
        raise ValueError("nó desconhecido")
    t, _ = TeoriaNo.objects.select_for_update().get_or_create(no=no)
    if t.situacao == "gerando":
        return t
    if t.situacao == "publicada" and t.texto and not t.publicado:
        # O aluno segue vendo a publicada enquanto a nova versão não sai. Só copia quando não há versão guardada:
        # o texto pode ser um rascunho editado e salvo sem publicar (achado Q18 da auditoria de 30/12).
        t.publicado = t.texto
    t.situacao, t.erro, t.comentario, t.pedida_por = "gerando", "", (comentario or "")[:1000], por
    t.versao += 1
    t.save()
    transaction.on_commit(lambda: _disparar(t.pk))
    return t


def pedir_proximos(n=5, por=None):
    """Pede os próximos n nós da camada 1 sem teoria ou cuja geração deu erro."""
    from .models import TeoriaNo

    tem = set(TeoriaNo.objects.exclude(situacao="erro").values_list("no", flat=True))
    return [pedir(i, por=por) for i in [i for i in nos_da_camada_1() if i not in tem][:n]]


@transaction.atomic
def salvar(t, texto, publicar=False, por=None):
    texto = (texto or "").strip()
    if not texto:
        raise ValueError("a teoria está vazia")
    if len(texto) > 12000:
        raise ValueError("a teoria passou de 12 mil caracteres")
    from .latex import garantir_latex

    t.texto = garantir_latex(texto)
    if publicar:
        t.publicado, t.situacao, t.conferida_por, t.publicada_em = t.texto, "publicada", por, timezone.now()
    t.save()
    return t


def publicada(no):
    """O texto que o aluno vê, ou "" se o nó ainda não tem teoria publicada."""
    from .models import TeoriaNo

    t = TeoriaNo.objects.filter(no=no).only("publicado").first()
    return (t.publicado if t else "") or ""


def nos_publicados():
    from .models import TeoriaNo

    return set(TeoriaNo.objects.exclude(publicado="").values_list("no", flat=True))


def para_admin(t):
    x = fila._por_id().get(t.no, {})
    return dict(no=t.no, nome=x.get("nome", ""), nivel=x.get("nivel"), camada=x.get("camada"), situacao=t.situacao,
                situacao_nome=t.get_situacao_display(), texto=t.texto, publicado=bool(t.publicado),
                igual_publicada=t.texto == t.publicado, conferido=t.conferido, nota_conferencia=t.nota_conferencia,
                erro=t.erro, versao=t.versao, custo=t.custo, palavras=palavras(t.texto), comentario=t.comentario,
                publicada_em=timezone.localtime(t.publicada_em).isoformat() if t.publicada_em else None)


@login_required
def rota(r, no):
    """GET: a teoria publicada do nó (só leitura, sem IA)."""
    if r.method != "GET":
        return JsonResponse(dict(erro="só leitura"), status=405)
    x = fila._por_id().get(no)
    if not x:
        return JsonResponse(dict(erro="nó desconhecido"), status=404)
    texto = publicada(no)
    return JsonResponse(dict(no=no, nome=x["nome"], texto=texto, existe=bool(texto)))
