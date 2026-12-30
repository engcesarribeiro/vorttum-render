"""Converte notação matemática em texto simples (Unicode) para LaTeX entre \\( e \\).

Só embrulha expressões: um número sozinho ("15%", "2,5 h", "R$ 360") continua texto.
Um trecho vira fórmula quando tem operador entre operandos, potência, índice,
raiz, fatorial, π, log ou chamada de função como C(6,2).
"""

import re

SUP = dict(zip("⁰¹²³⁴⁵⁶⁷⁸⁹⁻ⁿ⁺", "0123456789-n+"))
SUB = dict(zip("₀₁₂₃₄₅₆₇₈₉₋ₙ₊", "0123456789-n+"))
OPS = {
    "+": "+", "−": "-", "-": "-", "×": r"\times", "÷": r"\div", "/": "/", "=": "=",
    "<": "<", ">": ">", "≤": r"\leq", "≥": r"\geq", "≈": r"\approx", "≠": r"\neq",
    "·": r"\cdot", "^": "^", "∨": r"\vee", "∧": r"\wedge", "⇒": r"\Rightarrow",
    "⇔": r"\Leftrightarrow", "→": r"\to", "±": r"\pm",
}
PREFIXOS = {"−", "-", "¬", "±"}
LETRA = "A-Za-zÀ-ÖØ-öø-ÿ"

TOKEN = re.compile(
    rf"""(?P<num>\d+(?:\.\d{{3}})*(?:,\d+)?)
    |(?P<func>(?<![{LETRA}])(?:log|ln|exp|sen|cos|tg|mdc|mmc)(?![{LETRA}]))
    |(?P<var>(?<![{LETRA}])[A-Za-zπ](?![{LETRA}]))
    |(?P<word>[{LETRA}]{{2,}})
    |(?P<sup>[⁰¹²³⁴⁵⁶⁷⁸⁹⁻ⁿ⁺]+)
    |(?P<sub>[₀₁₂₃₄₅₆₇₈₉₋ₙ₊]+)
    |(?P<raiz>[√∛])
    |(?P<op>[+−\-×÷/=<>≤≥≈≠·^∨∧⇒⇔→±])
    |(?P<neg>¬)
    |(?P<lp>[(\[])
    |(?P<rp>[)\]])
    |(?P<fat>!)
    |(?P<pct>%)
    |(?P<reti>…)
    |(?P<esp>[ \u00a0])
    |(?P<outro>.)""",
    re.X | re.S,
)

# Palavras de uma letra que são português, não variável, quando soltas entre espaços.
PALAVRAS = {"a", "e", "o", "é", "à"}


def _tokens(texto):
    toks = [(m.lastgroup, m.group()) for m in TOKEN.finditer(texto)]
    colado = ("op", "num", "lp", "rp", "var")
    for i, (k, v) in enumerate(toks):
        if k == "sup" and i and toks[i - 1][0] == "word":
            toks[i] = ("outro", v)  # unidade: mm³, cm²
            continue
        if k != "word":
            continue
        ant = toks[i - 1][0] if i else None
        prox = toks[i + 1][0] if i + 1 < len(toks) else None
        # siglas coladas em conta (AD=65,8; U+EU=UE; A15B−2CD3) e kg(1) viram variáveis
        if (v.isupper() and len(v) <= 3 and (ant in colado or prox in colado)) or (
            len(v) <= 2 and prox == "lp"
        ):
            toks[i] = ("var", v)
        # argumento curto de função: exp(kx), ln(ab)
        elif v.islower() and len(v) <= 3 and ant == "lp" and prox == "rp" and i >= 2 and toks[i - 2][0] in ("func", "var"):
            toks[i] = ("var", v)
        # produto curto colado em conta antes de parêntese: x²+kxg(x)
        elif v.islower() and len(v) <= 3 and ant == "op" and prox == "lp":
            toks[i] = ("var", v)
    return toks


def _operando(k):
    return k in ("num", "var", "func", "sup", "sub", "fat", "pct", "rp", "lp", "raiz", "neg", "reti")


def _candidatos(toks):
    """Agrupa tokens matemáticos vizinhos. Espaço só entra ao lado de operador."""
    spans, ini = [], None
    for i, (k, v) in enumerate(toks):
        mat = k not in ("word", "outro", "esp")
        if k == "var" and v.lower() in PALAVRAS:
            viz = [toks[j][0] for j in (i - 1, i + 1) if 0 <= j < len(toks)]
            j = i + 1
            while j < len(toks) and toks[j][0] == "esp":
                j += 1
            # "Use a = log 2": a letra antes do igual é variável
            mat = any(x not in ("esp", "outro", "word") for x in viz) or (j < len(toks) and toks[j][1] == "=")
            if [t[1] for t in toks[i + 1:i + 4]] == ["(", "s", ")"]:
                mat = False  # plural entre parênteses: "o(s) ponto(s)"
        if k == "esp" and ini is not None:
            ant = toks[i - 1][0] if i else None
            prox = toks[i + 1][0] if i + 1 < len(toks) else None
            mat = ant in ("op", "func") or prox == "op"
        if k == "word" and i + 1 < len(toks) and _inicio_de_frase(toks, i):
            # "Juros=..." ou "taxa = ...": a palavra entra como \text{} antes do igual
            prox = toks[i + 1]
            prox2 = toks[i + 2] if i + 2 < len(toks) else ("", "")
            mat = len(toks[i][1]) >= 3 and (prox[1] == "=" or (prox[0] == "esp" and prox2[1] == "="))
        if mat and ini is None:
            ini = i
        elif not mat and ini is not None:
            spans.append((ini, i))
            ini = None
    if ini is not None:
        spans.append((ini, len(toks)))
    return spans


def _inicio_de_frase(toks, i):
    j = i - 1
    while j >= 0 and toks[j][0] == "esp":
        j -= 1
    return j < 0 or toks[j][1] in ".:;(\n"


ARITMETICA = set("+−-×÷/·^")


def _colado_em_texto(toks, a, b):
    """Conta que continua em palavras (Valor − (k−1)×Amortização) fica como texto."""
    for j, passo in ((a - 1, -1), (b, 1)):
        while 0 <= j < len(toks) and toks[j][0] == "esp":
            j += passo
        if 0 <= j < len(toks) and toks[j][0] == "op" and toks[j][1] in ARITMETICA:
            return True
    return False


def _peso(t, abre="lp", fecha="rp"):
    return 1 if t[0] == abre else -1 if t[0] == fecha else 0


def _aparar(toks, a, b):
    """Tira das pontas do candidato o que não é fórmula. O saldo de parênteses e a contagem de "=" andam
    junto com as pontas (achado B20 da auditoria de 28/12): antes eram recontados no trecho inteiro a cada
    volta, e 20 mil parênteses levavam uns 10 s."""
    saldo = sum(_peso(t) for t in toks[a:b])
    iguais = sum(1 for t in toks[a:b] if t[1] == "=")
    mudou = True
    while mudou and a < b:
        mudou = False
        while a < b and toks[a][0] == "esp":
            a, mudou = a + 1, True
        while a < b and toks[b - 1][0] in ("esp", "op", "neg"):
            saldo, iguais = saldo - _peso(toks[b - 1]), iguais - (toks[b - 1][1] == "=")
            b, mudou = b - 1, True
        if a < b and toks[a][0] == "op" and toks[a][1] not in PREFIXOS:
            saldo, iguais = saldo - _peso(toks[a]), iguais - (toks[a][1] == "=")
            a, mudou = a + 1, True
        if a < b and toks[a][0] == "word" and not iguais:
            saldo, iguais = saldo - _peso(toks[a]), iguais - (toks[a][1] == "=")
            a, mudou = a + 1, True
        # parêntese sem par na ponta fica fora
        if a < b and toks[a][0] == "lp" and saldo > 0:
            saldo -= 1
            a, mudou = a + 1, True
        elif a < b and toks[b - 1][0] == "rp" and saldo < 0:
            saldo += 1
            b, mudou = b - 1, True
    return a, b


def _saldo(trecho):
    return sum(1 if k == "lp" else -1 if k == "rp" else 0 for k, _ in trecho)


PROFUNDIDADE_MAX = 40  # parênteses dentro de parênteses: mais que isso não é conta de prova, fica texto


def _balanceado(trecho):
    """Parênteses fechados na ordem e sem passar de PROFUNDIDADE_MAX níveis (achado B20: 500 a 1000 níveis
    estouravam a recursão de _render e a folha virava erro)."""
    n = 0
    for k, _ in trecho:
        n += 1 if k == "lp" else -1 if k == "rp" else 0
        if n < 0 or n > PROFUNDIDADE_MAX:
            return False
    return n == 0


DATA = re.compile(r"\d{1,2}/\d{1,2}/\d{2,4}$")


def _vale_formula(trecho):
    ks = [k for k, _ in trecho]
    vs = [v for _, v in trecho]
    if DATA.match("".join(vs)):
        return False
    if len(ks) == 2 and ks[0] == "op" and ks[1] == "num":
        return False  # número negativo sozinho continua texto
    if not any(k in ("num", "var") for k in ks):
        return False
    if len([k for k in ks if k != "esp"]) < 2:
        return "π" in vs
    romanos = [v for k, v in trecho if k == "var"]
    if all(re.fullmatch("[IVX]+", v) for v in romanos) and any(len(v) > 1 for v in romanos):
        return False  # rótulos de equação ou afirmação: (I) + (II) − (III)
    for i, (k, v) in enumerate(trecho):
        if k in ("sup", "sub", "raiz", "func", "neg", "fat") or v == "π":
            return True
        if k == "op":
            return True
        if k == "var" and i + 1 < len(trecho) and trecho[i + 1][0] == "lp":
            return True  # f(x), C(6,2), P(A)
    return False


def _num(v):
    return v.replace(",", "{,}")


def _render(trecho):
    """O trecho em LaTeX. O par de cada parêntese é achado uma vez só (achado B20: antes cada parêntese varria
    o resto do trecho de novo); a profundidade é limitada por _balanceado."""
    n = len(trecho)
    par, pilha = {}, []
    for j, (k, _) in enumerate(trecho):
        if k == "lp":
            pilha.append(j)
        elif k == "rp" and pilha:
            par[pilha.pop()] = j
    for j in pilha:
        par[j] = n

    def parte(i, fim):
        out = []

        def grupo(j):
            """Devolve (latex, próximo índice) do operando que começa em j."""
            if j >= fim:
                return "", j
            k, v = trecho[j]
            if k == "lp":
                m = min(par[j], fim)
                return parte(j + 1, m), m + 1
            if k == "raiz":
                dentro, prox = grupo(j + 1)
                return (r"\sqrt{" if v == "√" else r"\sqrt[3]{") + dentro + "}", prox
            if k == "num":
                return _num(v), j + 1
            return _token(k, v), j + 1

        while i < fim:
            k, v = trecho[i]
            if k == "raiz" or (k == "op" and v == "^"):
                if k == "op":
                    dentro, i = grupo(i + 1)
                    out.append("^{" + dentro + "}")
                else:
                    s_, i = grupo(i)
                    out.append(s_)
                continue
            if k == "lp":
                # mantém os parênteses visíveis; potência e raiz já foram tratadas acima
                m = min(par[i], fim)
                # parênteses simples: aqui não há fração empilhada, então \left( só criaria espaço extra
                out.append(v + parte(i + 1, m) + ("]" if v == "[" else ")"))
                i = m + 1
                continue
            out.append(_token(k, v))
            i += 1
        return "".join(out)

    return parte(0, n)


def _token(k, v):
    if k == "num":
        return _num(v)
    if k == "sup":
        return "^{" + "".join(SUP[c] for c in v) + "}"
    if k == "sub":
        return "_{" + "".join(SUB[c] for c in v) + "}"
    if k == "op":
        o = OPS[v]
        return " " + o + " " if o.startswith("\\") else o
    if k == "neg":
        return r"\neg "
    if k == "func":
        return ("\\" + v if v in ("log", "ln", "exp", "cos") else r"\operatorname{" + v + "}") + " "
    if k == "var":
        return r"\pi " if v == "π" else v
    if k == "word":
        return r"\text{" + v + "}"
    if k == "pct":
        return r"\%"
    if k == "reti":
        return r"\ldots "
    if k == "esp":
        return " "
    return v


def para_latex(texto):
    """Converte um texto. As fórmulas que já existem (\\( \\) e \\[ \\]) ficam como estão; o resto do
    texto passa pela conversão, para a conta solta ao lado de uma fórmula pronta não ficar como texto
    (print do César, 28/12: "1000·exp(kx) e \\(10^{2x+3}\\)"). Se o texto tem fórmula, a letra solta
    que é variável ("para todo x") também vira \\(x\\), para não ficar uma em texto e outra em fórmula."""
    if not isinstance(texto, str) or not texto:
        return texto
    partes = _fora_das_formulas(texto, _converter)
    if "\\(" in partes or "\\[" in partes:
        variaveis = set(re.findall(r"(?<![A-Za-z\\])[a-z](?![A-Za-z])", "".join(_FORMULA.findall(partes))))
        partes = _fora_das_formulas(partes, lambda t: _letras_soltas(t, variaveis))
    return partes


def _fora_das_formulas(texto, f):
    saida, fim = [], 0
    for m in _FORMULA.finditer(texto):
        saida.append(f(texto[fim:m.start()]))
        saida.append(m.group())
        fim = m.end()
    saida.append(f(texto[fim:]))
    return "".join(saida)


# Palavras antes de uma letra que nomeia alternativa ou item, não variável: "alternativa c".
_ROTULOS_LETRA = {"letra", "alternativa", "alternativas", "item", "itens", "opção", "opcao", "opções"}


def _letras_soltas(texto, variaveis=frozenset()):
    """Letra minúscula sozinha entre espaços ou pontuação ("valor de k", "todo x.") vira \\(k\\).
    Fica de fora: a, e, o, é, à; letra colada em número ou depois de número (unidade: 2 h, 5 m);
    letra colada em conta ou parêntese ("b)" de lista); letra depois de "letra" ou "alternativa".
    Com as letras que já aparecem nas fórmulas do texto (variaveis), também entram o número colado
    na letra ("1,2x", "2r") e a, e, o antes de vírgula ("são a, b e c")."""
    if not texto:
        return texto
    toks = _tokens(texto)
    saida = []
    for i, (k, v) in enumerate(toks):
        prox = toks[i + 1] if i + 1 < len(toks) else (None, "")
        if k == "num" and prox[0] == "var" and prox[1] in variaveis:
            ant = toks[i - 1][0] if i else None
            depois = toks[i + 2][0] if i + 2 < len(toks) else None
            if ant in (None, "esp", "outro") and depois in (None, "esp", "outro"):
                toks[i + 1] = ("feito", "")
                saida.append(r"\(" + _num(v) + prox[1] + r"\)")
                continue
        if k == "var" and v in PALAVRAS and v in variaveis and prox[1] == "," and (not i or toks[i - 1][0] == "esp"):
            saida.append(r"\(" + v + r"\)")
            continue
        if k == "var" and len(v) == 1 and v.islower() and v.isascii() and v not in PALAVRAS:
            ant = toks[i - 1][0] if i else None
            prox = toks[i + 1][0] if i + 1 < len(toks) else None
            j = i - 1
            while j >= 0 and toks[j][0] == "esp":
                j -= 1
            antes = toks[j] if j >= 0 else (None, "")
            if (ant in (None, "esp", "outro") and prox in (None, "esp", "outro")
                    and antes[0] != "num" and antes[1].lower() not in _ROTULOS_LETRA):
                saida.append(r"\(" + v + r"\)")
                continue
        saida.append(v)
    return "".join(saida)


def _converter(texto):
    if not texto:
        return texto
    toks = _tokens(texto)
    saida, pos = [], 0
    for a, b in _candidatos(toks):
        a, b = _aparar(toks, a, b)
        trecho = toks[a:b]
        if a >= b or not _balanceado(trecho) or not _vale_formula(trecho) or _colado_em_texto(toks, a, b):
            continue
        saida.append("".join(v for _, v in toks[pos:a]))
        saida.append(r"\(" + re.sub(r" {2,}", " ", _render(trecho)).strip() + r"\)")
        pos = b
    saida.append("".join(v for _, v in toks[pos:]))
    return "".join(saida)


def converter_questao(q):
    """Converte os campos de texto de uma questão no formato do material JSON."""
    for campo in ("enunciado", "resolucao"):
        if campo in q:
            q[campo] = para_latex(q[campo])
    if isinstance(q.get("opcoes"), list):
        q["opcoes"] = [para_latex(o) for o in q["opcoes"]]
    return q


# A IA às vezes usa cifrão como delimitador ($x^2$), mesmo com o prompt pedindo \( \).
# Dinheiro fica de fora: cifrão colado em letra (R$, US$) ou seguido de número com espaço não abre fórmula.
_CIFRAO_DUPLO = re.compile(r"(?<![A-Za-z\\])\$\$(?!\s*\$)(.+?)\$\$", re.S)
_CIFRAO = re.compile(r"(?<![A-Za-z\\$])\$(?![\s$])([^$\n]*?[^\s$\\])\$(?![\w$])")


def de_cifrao(texto):
    """Troca $$...$$ por \\[...\\] e $...$ por \\(...\\), deixando R$ e US$ como texto."""
    if not isinstance(texto, str) or "$" not in texto:
        return texto
    t = _CIFRAO_DUPLO.sub(lambda m: r"\[" + m.group(1).strip() + r"\]", texto)
    return _CIFRAO.sub(lambda m: r"\(" + m.group(1) + r"\)", t)


# A IA às vezes escreve o comando LaTeX sem delimitador nenhum: a alternativa vem "\frac{20}{3}"
# em vez de "\(\frac{20}{3}\)" e a tela mostra o código cru (print do César, 28/12). Aqui o trecho
# com comando de matemática fora de \( \) e \[ \] ganha o delimitador, junto com o que está colado
# nele (números, letras soltas, operadores, parênteses). Só os comandos da lista abrem fórmula;
# \text e \mathrm sozinhos continuam como estão.
_GATILHOS = set("""
frac dfrac tfrac cfrac sqrt times cdot div pm mp leq geq le ge neq ne approx equiv cong sim propto
infty pi alpha beta gamma delta Delta theta Theta lambda Lambda mu sigma Sigma omega Omega phi Phi
varphi rho tau epsilon varepsilon eta xi zeta chi psi Psi log ln sin cos tan sen tg cotg sec csc exp
lim sum prod int ldots cdots dots overline underline vec hat bar widehat binom dbinom tbinom cup cap
subset subseteq supset supseteq in notin ni emptyset varnothing forall exists Rightarrow Leftarrow
Leftrightarrow rightarrow leftarrow leftrightarrow to mapsto implies iff lfloor rfloor lceil rceil
mid nmid circ angle triangle perp parallel overrightarrow degree setminus land lor neg lnot
""".split())
_EMBUTIDOS = _GATILHOS | {"left", "right", "big", "Big", "text", "mathrm", "mathbf", "operatorname",
                          "quad", "qquad", "displaystyle"}
_PEDACO = re.compile(
    r"""(?P<cmd>\\[A-Za-z]+)
    |(?P<esc>\\[,;:!{}|%])
    |(?P<num>\d+(?:[.,]\d+)*)
    |(?P<letra>(?<![A-Za-zÀ-ÖØ-öø-ÿ])[A-Za-z](?![A-Za-zÀ-ÖØ-öø-ÿ]))
    |(?P<op>[+\-−=<>^_|!/×·÷≤≥≠≈])
    |(?P<abre>[(\[{])
    |(?P<fecha>[)\]}])
    |(?P<esp>[ \u00a0])
    |(?P<outro>.)""",
    re.X | re.S,
)


def _pedacos(texto):
    toks = [[m.lastgroup, m.group()] for m in _PEDACO.finditer(texto)]
    for t in toks:
        if t[0] == "cmd" and t[1][1:] not in _EMBUTIDOS:
            t[0] = "outro"
    # "a", "e", "o" entre espaços são palavra, a não ser ao lado de operador ("a = \frac{1}{2}");
    # colados em parêntese ou conta ("P(A)") são variável
    for i, t in enumerate(toks):
        colados = [toks[j][0] for j in (i - 1, i + 1) if 0 <= j < len(toks)]
        if t[0] == "letra" and t[1].lower() in PALAVRAS and all(k in ("esp", "outro") for k in colados):
            viz = []
            for passo in (-1, 1):
                j = i + passo
                while 0 <= j < len(toks) and toks[j][0] == "esp":
                    j += passo
                viz.append(toks[j][0] if 0 <= j < len(toks) else None)
            if "op" not in viz:
                t[0] = "outro"
    return toks


def _ponta_solta(trecho):
    """Tira das pontas espaço, operador pendurado (marca de lista "- ") e parêntese ou chave sem par."""
    a, b = 0, len(trecho)
    # saldo de aberturas e fechamentos anda junto com as pontas (achado B20: era recontado a cada volta)
    saldo = sum(_peso(t, "abre", "fecha") for t in trecho)
    mudou = True
    while mudou and a < b:
        mudou = False
        while a < b and trecho[a][0] == "esp":
            a, mudou = a + 1, True
        while a < b and trecho[b - 1][0] == "esp":
            b, mudou = b - 1, True
        # sinal colado no número fica ("-\frac{1}{2}"); operador seguido de espaço sai
        if a < b and trecho[a][0] == "op" and (trecho[a][1] not in "-−+" or a + 1 >= b or trecho[a + 1][0] == "esp"):
            a, mudou = a + 1, True
        if a < b and trecho[b - 1][0] == "op" and trecho[b - 1][1] != "!":
            b, mudou = b - 1, True
        if a < b and saldo > 0 and trecho[a][0] == "abre":
            saldo -= 1
            a, mudou = a + 1, True
        elif a < b and saldo < 0 and trecho[b - 1][0] == "fecha":
            saldo += 1
            b, mudou = b - 1, True
    return a, b


def _embrulhar_trecho(texto):
    toks = _pedacos(texto)
    saida, i, n = [], 0, len(toks)
    while i < n:
        if toks[i][0] == "outro":
            saida.append(toks[i][1])
            i += 1
            continue
        j = i
        while j < n and toks[j][0] != "outro":
            j += 1
        trecho = toks[i:j]
        a, b = _ponta_solta(trecho)
        miolo = trecho[a:b]
        gatilho = any(k == "cmd" and v[1:] in _GATILHOS for k, v in miolo)
        saldo = 0
        ok = True
        for k, _ in miolo:
            saldo += 1 if k == "abre" else -1 if k == "fecha" else 0
            ok = ok and saldo >= 0
        if gatilho and ok and saldo == 0:
            saida.append("".join(v for _, v in trecho[:a]))
            saida.append(r"\(" + "".join(v for _, v in miolo) + r"\)")
            saida.append("".join(v for _, v in trecho[b:]))
        else:
            saida.append("".join(v for _, v in trecho))
        i = j
    return "".join(saida)


def embrulhar_comandos(texto):
    """Põe \\( \\) em volta de comando LaTeX solto (\\frac{20}{3}), fora das fórmulas que já existem."""
    if not isinstance(texto, str) or "\\" not in texto:
        return texto
    saida, fim = [], 0
    for m in _FORMULA.finditer(texto):
        saida.append(_embrulhar_trecho(texto[fim:m.start()]))
        saida.append(m.group())
        fim = m.end()
    saida.append(_embrulhar_trecho(texto[fim:]))
    return "".join(saida)


_COR = re.compile(r"\\(?:textcolor|colorbox)\s*\{[^{}]*\}|\\fcolorbox\s*\{[^{}]*\}\s*\{[^{}]*\}|\\color\s*\{[^{}]*\}")


def sem_cores(texto):
    """Tira \\color, \\textcolor, \\colorbox e \\fcolorbox: cor fixa sumia no modo escuro (preto no cartão escuro,
    achado Q75 da auditoria de 30/12). O trecho fica, na cor do texto."""
    return _COR.sub("", texto) if isinstance(texto, str) and "color" in texto else texto


def garantir_latex(texto):
    """Rede de proteção para texto da IA: cifrão vira delimitador, comando solto (\\frac{1}{2}) ganha
    \\( \\) e notação solta (x², 3 × 4) vira \\( \\)."""
    return para_latex(embrulhar_comandos(de_cifrao(sem_cores(texto))))


def garantir_latex_material(o, conversao=None):
    """Aplica garantir_latex (ou a conversão dada) em enunciado, alternativas, resolução e teoria de um
    material da IA, em qualquer nível."""
    f = conversao or garantir_latex
    if isinstance(o, dict):
        for k, v in o.items():
            if k in ("enunciado", "resolucao", "teoria") and isinstance(v, str):
                o[k] = f(v)
            elif k == "opcoes" and isinstance(v, list):
                o[k] = [f(x) for x in v]
            else:
                garantir_latex_material(v, f)
    elif isinstance(o, list):
        for x in o:
            garantir_latex_material(x, f)
    return o


# Texto inteiro em LaTeX (teste de 27/12) ----------------------------------------------
# Cada palavra vira uma fórmula \(\text{...}\) própria. Uma só fórmula para a frase toda não
# quebra linha no celular; palavra por palavra, a linha quebra nos espaços como texto comum.

# Uma fórmula não atravessa a abertura de outra: com muitos "\(" sem fechar, o padrão antigo ([\s\S]*?) ia até
# o fim do texto a cada abertura e a conversão ficava quadrática (achado N20 da auditoria de 28/12, noite).
_FORMULA = re.compile(r"\\\[(?:(?!\\\[|\\\])[\s\S])*\\\]|\\\((?:(?!\\\(|\\\))[\s\S])*\\\)")
_ESCAPE = {"\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "$": r"\$", "%": r"\%", "&": r"\&",
           "#": r"\#", "_": r"\_", "^": r"\^{}", "~": r"\~{}"}
_MARCA_LISTA = re.compile(r"^(\s*(?:\d{1,3}[.)]|[-•*])\s+)")
_ROTULO = re.compile(
    r"^((?:\*\*)?\s*(?:resposta(?: final)?|gabarito|erro comum|cuidado|aten[çc][ãa]o|armadilha|pegadinha"
    r"|ideia(?: principal)?|passo a passo|conclus[ãa]o)\s*(?::\s*(?:\*\*)?|\*\*\s*:))",
    re.I,
)


def _palavra(p, negrito):
    corpo = "".join(_ESCAPE.get(c, c) for c in p)
    return rf"\(\{'textbf' if negrito else 'text'}{{{corpo}}}\)"


def _trecho(texto, rico, estado):
    """Texto sem fórmula: embrulha palavra por palavra. Em texto rico guarda o Markdown de fora."""
    saida = []
    for linha in re.split(r"(\n)", texto):
        if linha == "\n":
            saida.append(linha)
            continue
        cab = ""
        if rico and estado["inicio"]:
            m = _MARCA_LISTA.match(linha)
            if m:
                cab, linha = m.group(1), linha[m.end():]
            m = _ROTULO.match(linha)
            if m:
                cab, linha = cab + m.group(1), linha[m.end():]
        saida.append(cab)
        for parte in re.split(r"(\s+)", linha):
            if not parte or parte.isspace():
                saida.append(parte)
                continue
            if not rico:
                saida.append(_palavra(parte, False))
                continue
            for pedaco in re.split(r"(\*\*)", parte):
                if pedaco == "**":
                    estado["negrito"] = not estado["negrito"]
                    saida.append(pedaco)
                elif pedaco:
                    saida.append(_palavra(pedaco, estado["negrito"]))
        estado["inicio"] = True
    if texto and not texto.endswith("\n"):
        estado["inicio"] = False
    return "".join(saida)


def texto_todo_em_latex(texto, rico=False):
    """Põe as palavras em LaTeX e deixa as fórmulas que já existem como estão.

    rico=True para resolução e teoria: marcas de lista, **negrito** e rótulos como "Resposta:"
    ficam de fora, porque é por eles que a tela monta a caixa da resposta e os subtítulos.
    """
    if not texto:
        return texto
    estado = {"inicio": True, "negrito": False}
    saida, fim = [], 0
    for m in _FORMULA.finditer(texto):
        saida.append(_trecho(texto[fim:m.start()], rico, estado))
        saida.append(m.group())
        estado["inicio"] = False
        fim = m.end()
    saida.append(_trecho(texto[fim:], rico, estado))
    return "".join(saida)
