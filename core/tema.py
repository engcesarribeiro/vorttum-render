"""Modo escuro (pedido do César, 28/12/2026).

O tema escuro não é um segundo CSS escrito à mão: ele é gerado na hora a partir do `dist/style.css`.
Cada regra que mexe em cor ganha uma cópia sob `html.escuro`, com as cores trocadas por uma regra fixa
(fundo claro vira fundo escuro, texto escuro vira texto claro, o verde-limão e as outras cores de
destaque ficam). Assim, tela nova ou estilo novo já sai com o escuro, sem ninguém lembrar de mexer
aqui. O que a regra automática não acerta fica em `core/tema_ajustes.css`, que vem depois.

Por que dá certo: toda cópia ganha o mesmo prefixo (`html.escuro `), que soma a mesma especificidade
a todas; a ordem entre as cópias é a mesma do original; e cada propriedade de cor é copiada mesmo
quando a cor não muda, para que a cascata no escuro seja a mesma do claro. Bordas e fundos viram
longhands (`border-color`, `background-color`, `background-image`) para não pisar em largura, estilo
ou posição definidos em outra regra.

Quem escolhe o tema é o `dist/tema.js` (carregado sem defer no <head>, antes de pintar a tela):
Automático segue o celular; Claro e Escuro ficam guardados no aparelho e na conta (`Aluno.tema`).
"""

import colorsys
import json
import re
from functools import lru_cache
from pathlib import Path

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.views.decorators.cache import never_cache
from .entrada import ler_json

TEMAS = ("auto", "claro", "escuro")
PREFIXO = "html.escuro"

# Propriedades de cor. As de borda, contorno e fundo saem em longhands (ver docstring).
_FUNDO = {"background", "background-color", "background-image"}
_TEXTO = {"color", "fill", "stroke", "caret-color", "-webkit-text-fill-color", "text-decoration-color"}
_BORDA_LADOS = ("", "-top", "-right", "-bottom", "-left", "-block", "-inline", "-block-start",
                "-block-end", "-inline-start", "-inline-end")
_BORDA = {f"border{lado}" for lado in _BORDA_LADOS} | {f"border{lado}-color" for lado in _BORDA_LADOS}
_CONTORNO = {"outline", "outline-color", "column-rule", "column-rule-color", "text-decoration"}
_SOMBRA = {"box-shadow", "text-shadow"}
_MANTER = {"accent-color"}
PROPRIEDADES = _FUNDO | _TEXTO | _BORDA | _CONTORNO | _SOMBRA | _MANTER

_NOMES = {"white": (255, 255, 255, 1.0), "black": (0, 0, 0, 1.0), "red": (255, 0, 0, 1.0),
          "green": (0, 128, 0, 1.0), "gray": (128, 128, 128, 1.0), "grey": (128, 128, 128, 1.0),
          "orange": (255, 165, 0, 1.0)}
_VARIAVEIS = {"var(--ink)": "#18212b", "var(--lime)": "#c8f542"}
_COR = re.compile(r"#[0-9a-fA-F]{3,8}\b|rgba?\([^)]*\)|\b(?:white|black|red|green|gray|grey|orange)\b|var\(--(?:ink|lime)\)")


# ---------------------------------------------------------------- cores

def _ler(cor):
    c = cor.lower()
    if c in _VARIAVEIS:
        c = _VARIAVEIS[c]
    if c in _NOMES:
        return _NOMES[c]
    if c.startswith("#"):
        h = c[1:]
        if len(h) in (3, 4):
            h = "".join(x * 2 for x in h)
        if len(h) not in (6, 8):
            return None
        a = int(h[6:8], 16) / 255 if len(h) == 8 else 1.0
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a
    m = re.match(r"rgba?\(([^)]*)\)", c)
    if m:
        partes = [p for p in re.split(r"[\s,/]+", m.group(1).strip()) if p]
        if len(partes) < 3:
            return None
        try:
            rgb = [float(p[:-1]) * 2.55 if p.endswith("%") else float(p) for p in partes[:3]]
            a = partes[3] if len(partes) > 3 else "1"
            a = float(a[:-1]) / 100 if a.endswith("%") else float(a)
        except ValueError:
            return None
        return round(rgb[0]), round(rgb[1]), round(rgb[2]), a
    return None


def _escrever(r, g, b, a):
    r, g, b = (max(0, min(255, round(x))) for x in (r, g, b))
    if a >= 0.999:
        return f"#{r:02x}{g:02x}{b:02x}"
    return f"#{r:02x}{g:02x}{b:02x}{max(0, min(255, round(a * 255))):02x}"


def _hls(rgb):
    return colorsys.rgb_to_hls(*(x / 255 for x in rgb[:3]))


def _de_hls(h, l, s, a):
    r, g, b = colorsys.hls_to_rgb(h, max(0.0, min(1.0, l)), max(0.0, min(1.0, s)))
    return _escrever(r * 255, g * 255, b * 255, a)


# Tom do texto da marca (#18212b): fundos e bordas neutros do escuro puxam para ele, em vez de cinza puro.
_TOM_MARCA = 0.58
_SAT_NEUTRO = 0.2


def _tom(h, s, fator):
    """Cor neutra (pouca saturação) ganha o tom da marca; cor com tom fica com o dela, menos saturada."""
    return (_TOM_MARCA, _SAT_NEUTRO) if s < 0.25 else (h, s * fator)


def destaque(rgb):
    """Cor de marca ou de aviso (verde-limão, verdes, vermelho): fica igual no escuro."""
    _, l, s = _hls(rgb)
    return s >= 0.5 and 0.35 <= l <= 0.78


def fundo(cor):
    """Fundo claro vira escuro (o branco vira a cor dos cartões); fundo escuro e destaque ficam."""
    rgb = _ler(cor)
    if rgb is None or destaque(rgb):
        return cor
    h, l, s = _hls(rgb)
    if l >= 0.6:
        # Branco 0,115; quanto menos branco no claro, um pouco mais claro no escuro (cinzas e tons
        # de verde dos fundos de apoio continuam se destacando do cartão, como no claro).
        h, s = _tom(h, s, 0.45)
        return _de_hls(h, min(0.115 + (1 - l) * 0.9, 0.3), s, rgb[3])
    if l < 0.2 and rgb[3] > 0.5:
        # Painel escuro do claro (cor da marca, toasts, avisos): no escuro sobe um pouco, para não
        # sumir no fundo da página e dos cartões.
        return _de_hls(h, 0.2, s * 0.9, rgb[3])
    return _escrever(*rgb)


def texto(cor):
    """Texto escuro vira claro, com o mesmo tom; texto claro (sobre fundo escuro) fica."""
    rgb = _ler(cor)
    if rgb is None:
        return cor
    h, l, s = _hls(rgb)
    if l > 0.6:
        return _escrever(*rgb)
    return _de_hls(h, 0.96 - l * 0.55, min(s, 0.75), rgb[3])


def borda(cor):
    """Borda clara vira cinza escuro; borda escura (quase preta) vira clara; destaque fica."""
    rgb = _ler(cor)
    if rgb is None or destaque(rgb):
        return cor
    h, l, s = _hls(rgb)
    if l >= 0.6:
        h, s = _tom(h, s, 0.45)
        return _de_hls(h, min(0.2 + (1 - l) * 0.8, 0.42), s, rgb[3])
    if l < 0.35:
        return _de_hls(h, 0.96 - l * 0.55, min(s, 0.75), rgb[3])
    return _escrever(*rgb)


def _trocar(valor, funcao):
    return _COR.sub(lambda m: funcao(m.group(0)), valor)


# ---------------------------------------------------------------- CSS

def _tirar_comentarios(css):
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def _blocos(css):
    """Lê o CSS em (cabeçalho, corpo); cabeçalho começando com @ tem corpo com blocos dentro."""
    i, n, saida = 0, len(css), []
    while i < n:
        j = i
        aspas = None
        while j < n:
            c = css[j]
            if aspas:
                if c == "\\":
                    j += 1
                elif c == aspas:
                    aspas = None
            elif c in "\"'":
                aspas = c
            elif c in "{;":
                break
            j += 1
        if j >= n:
            break
        cabeca = css[i:j].strip()
        if css[j] == ";":  # @import, @charset
            i = j + 1
            continue
        k, nivel, aspas = j + 1, 1, None
        while k < n and nivel:
            c = css[k]
            if aspas:
                if c == "\\":
                    k += 1
                elif c == aspas:
                    aspas = None
            elif c in "\"'":
                aspas = c
            elif c == "{":
                nivel += 1
            elif c == "}":
                nivel -= 1
            k += 1
        saida.append((cabeca, css[j + 1:k - 1]))
        i = k
    return saida


def _declaracoes(corpo):
    partes, atual, aspas, parens = [], "", None, 0
    for c in corpo:
        if aspas:
            atual += c
            if c == aspas:
                aspas = None
            continue
        if c in "\"'":
            aspas = c
        elif c == "(":
            parens += 1
        elif c == ")":
            parens -= 1
        elif c == ";" and not parens:
            partes.append(atual)
            atual = ""
            continue
        atual += c
    partes.append(atual)
    for p in partes:
        if ":" in p:
            nome, valor = p.split(":", 1)
            yield nome.strip().lower(), valor.strip()


def _separar_importante(valor):
    m = re.search(r"\s*!important\s*$", valor, re.I)
    return (valor[: m.start()], " !important") if m else (valor, "")


def _camadas(valor):
    """Divide 'a, b' no nível de cima (fora de parênteses)."""
    partes, atual, parens = [], "", 0
    for c in valor:
        if c == "(":
            parens += 1
        elif c == ")":
            parens -= 1
        elif c == "," and not parens:
            partes.append(atual.strip())
            atual = ""
            continue
        atual += c
    partes.append(atual.strip())
    return partes


def _converter(nome, valor):
    """Uma declaração de cor do claro vira as declarações do escuro."""
    valor, imp = _separar_importante(valor)
    if nome in _MANTER:  # accent-color: a marca do rádio e da caixinha; escura some no fundo escuro
        rgb = _ler(_COR.search(valor).group(0)) if _COR.search(valor) else None
        if rgb and _hls(rgb)[1] < 0.35:
            return [f"{nome}:#c8f542{imp}"]
        return [f"{nome}:{valor}{imp}"]
    if nome in _TEXTO:
        return [f"{nome}:{_trocar(valor, texto)}{imp}"]
    if nome in _SOMBRA:
        return [f"{nome}:{_trocar(valor, fundo)}{imp}"]
    if nome == "background-color":
        return [f"background-color:{_trocar(valor, fundo)}{imp}"]
    if nome == "background-image":
        return [f"background-image:{_trocar(valor, fundo)}{imp}"]
    if nome == "background":
        if valor.strip().lower() in ("inherit", "initial", "unset", "revert"):
            return [f"background-color:{valor}{imp}", f"background-image:{valor}{imp}"]
        camadas = _camadas(valor)
        imagens, cor = [], "transparent"
        for i, camada in enumerate(camadas):
            imgs = re.findall(r"(?:url|(?:repeating-)?(?:linear|radial|conic)-gradient)\((?:[^()]|\([^()]*\))*\)", camada)
            imagens.append(_trocar(imgs[0], fundo) if imgs else "none")
            if i == len(camadas) - 1:
                resto = camada
                for img in imgs:
                    resto = resto.replace(img, " ")
                achou = _COR.search(resto)
                if achou:
                    cor = fundo(achou.group(0))
                elif re.search(r"\b(currentcolor|transparent)\b", resto, re.I):
                    cor = re.search(r"\b(currentcolor|transparent)\b", resto, re.I).group(0)
        return [f"background-color:{cor}{imp}", f"background-image:{','.join(imagens)}{imp}"]
    if nome in _BORDA or nome in ("outline", "outline-color", "column-rule", "column-rule-color"):
        funcao = texto if nome.startswith("outline") else borda
        if nome.endswith("-color"):
            return [f"{nome}:{_trocar(valor, funcao)}{imp}"]
        achou = _COR.search(valor)
        especial = re.search(r"\b(currentcolor|transparent)\b", valor, re.I)
        cor = funcao(achou.group(0)) if achou else (especial.group(0) if especial else "currentcolor")
        if valor.strip().lower() in ("inherit", "initial", "unset", "revert"):
            cor = valor.strip()
        return [f"{nome}-color:{cor}{imp}"]
    if nome == "text-decoration":
        achou = _COR.search(valor)
        return [f"text-decoration-color:{texto(achou.group(0)) if achou else 'currentcolor'}{imp}"]
    return []


def _fundo_destaque(lista):
    """A regra pinta o fundo de verde-limão (ou outra cor de destaque) com texto em cima?"""
    for nome, valor in lista:
        if nome in ("background", "background-color"):
            if re.search(r"url\(|gradient\(", valor):
                continue
            achou = _COR.search(valor)
            rgb = _ler(achou.group(0)) if achou else None
            if rgb and rgb[3] > 0.5 and destaque(rgb) and _hls(rgb)[1] >= 0.5:
                return True
    return False


def _prefixar(seletores):
    saida = []
    for s in _camadas(seletores):
        if not s:
            continue
        if s.startswith(":root"):
            saida.append(PREFIXO + s[5:])
        elif re.match(r"html\b", s):
            saida.append(PREFIXO + s[4:])
        else:
            saida.append(f"{PREFIXO} {s}")
    return ",".join(saida)


def _regras(blocos):
    saida = []
    for cabeca, corpo in blocos:
        if cabeca.startswith("@"):
            nome = (re.match(r"@[\w-]+", cabeca) or re.match("", "")).group(0).lower()
            if nome in ("@media", "@supports", "@container", "@layer"):
                dentro = _regras(_blocos(corpo))
                if dentro:
                    saida.append(f"{cabeca}{{{''.join(dentro)}}}")
            continue  # @font-face, @keyframes e o resto não têm o que trocar por seletor
        decls = []
        lista = list(_declaracoes(corpo))
        sobre_destaque = _fundo_destaque(lista)
        tem_cor = any(nome == "color" for nome, _ in lista)
        for nome, valor in lista:
            if nome in PROPRIEDADES:
                if sobre_destaque and nome == "color":
                    decls.append(f"color:{valor}")  # texto sobre o verde-limão fica como no claro
                else:
                    decls += _converter(nome, valor)
        if sobre_destaque and not tem_cor:
            # No claro o texto herdava o escuro da página; no escuro ele herdaria o claro.
            decls.append("color:#18212b")
        if decls:
            saida.append(f"{_prefixar(cabeca)}{{{';'.join(decls)}}}\n")
    return saida


def gerar_escuro(css):
    """CSS do tema escuro a partir do CSS do claro."""
    return "".join(_regras(_blocos(_tirar_comentarios(css))))


AJUSTES = Path(__file__).with_name("tema_ajustes.css")


@lru_cache(maxsize=4)
def _css_escuro(chave):
    estilo = (settings.BASE_DIR / "dist" / "style.css").read_text(encoding="utf-8")
    cabecalho = "/* Gerado por core/tema.py a partir do dist/style.css. Ajustes à mão: core/tema_ajustes.css */\n"
    return cabecalho + f"{PREFIXO}{{color-scheme:dark}}\n" + gerar_escuro(estilo) + AJUSTES.read_text(encoding="utf-8")


def css_escuro():
    estilo = settings.BASE_DIR / "dist" / "style.css"
    return _css_escuro((estilo.stat().st_mtime_ns, AJUSTES.stat().st_mtime_ns))


def escuro_css(r):
    """`/tema/escuro.css`, público: as telas de entrar, cadastro, termos e política também usam."""
    resp = HttpResponse(css_escuro(), content_type="text/css; charset=utf-8")
    # O endereço leva ?v= da versão no ar; sem ele, guarda por pouco tempo.
    resp["Cache-Control"] = "public, max-age=31536000, immutable" if r.GET.get("v") else "public, max-age=300"
    return resp


# ---------------------------------------------------------------- escolha do aluno

def tema_da_conta(u):
    if not getattr(u, "is_authenticated", False):
        return ""
    from .models import Aluno

    a = Aluno.objects.filter(usuario=u).only("tema").first()
    return a.tema if a and a.tema in TEMAS else "auto"


@never_cache
@login_required
def salvar_tema(r):
    if r.method != "POST":
        return HttpResponse(status=405)
    try:
        d = ler_json(r.body)
    except ValueError:
        return JsonResponse(dict(erro="Dados inválidos."), status=400)
    tema = d.get("tema") if isinstance(d, dict) else None
    if tema not in TEMAS:
        return JsonResponse(dict(erro="Tema inválido."), status=400)
    from .models import Aluno

    a = Aluno.objects.get_or_create(usuario=r.user)[0]
    a.tema = tema
    a.save(update_fields=["tema"])
    return JsonResponse(dict(tema=tema))
