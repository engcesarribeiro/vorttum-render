"""Integração com a OpenAI para geração de material em JSON."""

import json
import os

from .models import validar


class OpenAIConfigError(RuntimeError):
    """A integração não está configurada no ambiente."""


class OpenAIGenerationError(RuntimeError):
    """A API retornou material ausente ou inválido."""


class RespostaVazia(OpenAIGenerationError):
    """A chamada foi cobrada, mas o texto veio vazio (o modelo gastou os tokens no raciocínio)."""


class FalhaPassageira(OpenAIGenerationError):
    """Queda que passa sozinha (tempo esgotado, conexão, 429, erro 5xx do provedor). Já foi tentada de novo."""


ESPERAS_PASSAGEIRA = (3, 10)  # segundos antes da 2ª e da 3ª tentativa (achado Q14 da auditoria de 30/12)


def caiu_depois_de_enviada(exc):
    """A chamada caiu depois de o pedido sair (tempo esgotado esperando a resposta, conexão cortada no meio)?

    Sem streaming, o provedor segue processando e cobra mesmo quando o cliente desiste (achado V5 da quinta
    auditoria). Erro antes de o pedido sair (não conectou) e erro que o provedor respondeu (429, 5xx) não contam."""
    try:
        import httpx
        import openai
    except ImportError:  # pragma: no cover
        return False
    if not isinstance(exc, openai.APIConnectionError):  # APITimeoutError é um caso dela
        return False
    return not isinstance(exc.__cause__, (httpx.ConnectError, httpx.ConnectTimeout))


def _registrar_queda(exc, pedido, max_saida):
    """Chamada perdida depois de enviada: soma um custo estimado conservador (a saída inteira que o pedido
    permitia, mais a entrada pelo tamanho do texto) no gasto do dia, do aluno e do teste de custo."""
    if not caiu_depois_de_enviada(exc):
        return False
    from .gasto import registrar_estimado

    registrar_estimado(pedido, max_saida)
    return True


def _passageira(exc):
    """O erro da chamada é uma queda passageira do provedor (vale tentar de novo daqui a pouco)?"""
    try:
        import openai
    except ImportError:  # pragma: no cover
        return False
    if isinstance(exc, (openai.APITimeoutError, openai.APIConnectionError, openai.RateLimitError, openai.InternalServerError)):
        return True
    status = getattr(exc, "status_code", None)
    return isinstance(status, int) and (status == 429 or status >= 500)


# Fica de fora \ne: no JSON, "\ne depois" é quebra de linha seguida de "e", e a resolução
# agora vem em várias linhas. Para "diferente" a IA usa \neq.
LATEX = "|".join(
    "frac dfrac tfrac cdot times text textbf textit bar overline right left sqrt neq leq geq le ge "
    "approx pm mp div sum prod binom mathrm mathbf rightarrow Rightarrow leftarrow to infty alpha beta "
    "gamma delta Delta sigma Sigma mu pi theta lambda ldots cdots dots quad qquad hat vec log ln exp "
    "begin end mathit cap cup in notin subset subseteq emptyset tan tau rho nu neg nabla underline "
    "underbrace uparrow bmod boxed big bigl bigr bigg tilde triangle forall therefore textrm rceil rfloor".split()
)

ESCRITA = r"""Escreva toda notação matemática em LaTeX, no enunciado, nas alternativas, na resolução e na teoria: fórmula na linha entre \( e \), fórmula em destaque entre \[ e \]. O texto corrido fica fora dos delimitadores. Nunca use cifrão como delimitador, porque R$ indica reais: dinheiro fica fora da fórmula (R$ 1.200,00) ou dentro como \text{R\$}. Em decimais dentro da fórmula use {,} (\(1{,}25\)). Para "diferente" use \neq. No JSON cada barra invertida vem dobrada, por exemplo "\\(\\frac{1}{8}\\)". """


FORMATO_RESOLUCAO = r"""Toda resolução segue sempre este formato, nesta ordem, com uma linha vazia entre as partes (no JSON, \n\n entre as partes e \n entre os passos):
**Ideia:** uma ou duas frases com o raciocínio que resolve a questão, em palavras e antes de qualquer conta. Explique o porquê, por exemplo por que "pelo menos um" é a união dos grupos e quem está nos dois foi contado duas vezes.
**Passo a passo**
1. O que fazer neste passo e por quê, numa frase curta.
\[a conta deste passo, numa linha própria\]
2. Próximo passo, do mesmo jeito. De 2 a 6 passos, numerados, um por linha; cada conta em destaque entre \[ e \] na linha de baixo.
**Erro comum:** numa frase, o engano mais provável e o valor errado a que ele leva.
**Resposta:** o valor final, sem a letra da alternativa (o app já mostra o gabarito).
Só isso de formatação: **negrito** nos rótulos e no que importa, e passos numerados. Nada de títulos com #, tabelas, HTML ou asteriscos soltos. Português simples, falando com o aluno por "você". O "sem markdown" do pedido vale para o JSON em volta; dentro do campo resolucao use este formato. """


def ler_json(texto):
    """Lê o JSON da IA tolerando cercas de markdown, texto em volta e barras de LaTeX."""
    import re

    t = texto.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t)
    ini, fim = t.find("{"), t.rfind("}")
    if ini != -1 and fim > ini:
        t = t[ini : fim + 1]
    # \frac, \beta, \times... começam com escapes válidos (\f, \b, \t) e estragariam o texto
    # sem dar erro; protege os comandos de fórmula conhecidos antes de ler.
    t = re.sub(r"(?<!\\)\\(?=(?:" + LATEX + r")(?![A-Za-z]))", r"\\\\", t)
    try:
        return json.loads(t, strict=False)
    except json.JSONDecodeError:
        # \frac, \cdot... viram escapes inválidos em JSON; dobra só as barras soltas.
        return json.loads(re.sub(r'\\(?!["\\/bfnrtu])', r"\\\\", t), strict=False)


def _url_citada(a):
    """Endereço de uma citação da busca na internet (anotação url_citation do OpenRouter)."""
    c = a.get("url_citation") if isinstance(a, dict) else getattr(a, "url_citation", None)
    return (c.get("url") if isinstance(c, dict) else getattr(c, "url", None)) or ""


def gerar_material(prompt, *, modelo=None, tentativas=2, validador=None, esforco="low", web=False):
    """Tenta de novo uma vez quando a IA devolve algo fora do formato.

    Antes de cada chamada confere o teto diário de gasto (core/gasto.py), que soma
    treinos, folhas do método e painel. Se estourou, levanta TetoIAAtingido.
    `validador` troca a validação de lista (padrão) por outra, para materiais de outro formato.
    `esforco` é o quanto o modelo raciocina antes de responder (low, medium, high).
    `web` liga a busca na internet do OpenRouter (plugin web); as páginas citadas voltam em material["_fontes"].
    """
    from .gasto import checar

    import time

    n = quedas = 0
    while True:
        checar()
        try:
            return _gerar_material(prompt, modelo=modelo, validador=validador, esforco=esforco, web=web)
        except OpenAIGenerationError as exc:
            if "Falha na chamada" in str(exc):
                # Queda passageira do provedor: espera e tenta de novo, até 2 vezes. Antes uma queda de minutos
                # derrubava a folha inteira e, com 3 erros, travava a folha de todos por 24 h (achado Q14).
                if _passageira(exc.__cause__) and quedas < len(ESPERAS_PASSAGEIRA):
                    time.sleep(ESPERAS_PASSAGEIRA[quedas])
                    quedas += 1
                    continue
                if _passageira(exc.__cause__):
                    raise FalhaPassageira(str(exc)) from exc.__cause__
                raise
            n += 1
            if n >= tentativas:
                raise


def _gerar_material(prompt, *, modelo=None, validador=None, esforco="low", web=False):
    """Gera um material e valida as regras de negócio antes de devolvê-lo."""
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise OpenAIConfigError("Defina OPENAI_API_KEY antes de gerar material.")

    from openai import OpenAI

    base_url = os.getenv("OPENAI_BASE_URL")
    modelo = modelo or os.getenv(
        "OPENAI_MODEL", "openrouter/free" if base_url else "gpt-4o-mini"
    )
    client_kwargs = {"api_key": api_key, "timeout": float(os.getenv("OPENAI_TIMEOUT", "300")), "max_retries": 0}
    if base_url:
        client_kwargs["base_url"] = base_url
    max_saida = int(os.getenv("OPENAI_MAX_TOKENS", "32000"))
    try:
        client = OpenAI(**client_kwargs)
        if base_url:
            resposta = client.chat.completions.create(
                model=modelo,
                messages=[{"role": "user", "content": prompt}],
                response_format={"type": "json_object"},
                reasoning_effort=esforco,
                # Lista do plano (teoria com exemplos + 10 questões em LaTeX) passava de 12 mil e
                # o modelo gastava tudo no raciocínio, devolvendo resposta vazia.
                max_completion_tokens=max_saida,
                # Pede ao OpenRouter o custo da chamada em dólar (vai para o teto diário).
                extra_body={"usage": {"include": True},
                            **({"plugins": [{"id": "web", "max_results": int(os.getenv("IA_BUSCA_RESULTADOS", "8"))}]} if web else {})},
            )
            escolha = resposta.choices[0]
            texto = escolha.message.content or ""
            fontes = [_url_citada(a) for a in (getattr(escolha.message, "annotations", None) or [])]
            motivo = getattr(escolha, "finish_reason", None)
        else:
            resposta = client.responses.create(
                model=modelo,
                input=prompt,
                text={"format": {"type": "json_object"}},
            )
            texto = getattr(resposta, "output_text", "")
            motivo = getattr(resposta, "status", None)
            fontes = []
    except Exception as exc:
        _registrar_queda(exc, prompt, max_saida)
        raise OpenAIGenerationError(f"Falha na chamada da OpenAI: {exc}") from exc

    # Conta o gasto mesmo quando a resposta vem vazia ou inválida: a chamada já foi cobrada.
    from .gasto import registrar

    registrar(getattr(resposta, "usage", None))

    if not texto:
        if motivo == "length":
            raise OpenAIGenerationError(
                "A IA atingiu o limite de tamanho antes de terminar a resposta (aumente OPENAI_MAX_TOKENS)."
            )
        raise OpenAIGenerationError(f"A OpenAI não retornou conteúdo textual (motivo: {motivo or 'não informado'}).")
    try:
        material = ler_json(texto)
    except json.JSONDecodeError as exc:
        raise OpenAIGenerationError(
            f"A IA retornou JSON inválido ({exc.msg}, posição {exc.pos} de {len(texto)})."
        ) from exc

    # A IA nem sempre segue o pedido de LaTeX (escreve x², 3 × 4 ou $x$). Sem delimitador a tela
    # não formata a fórmula; aqui a notação solta vira \( \) antes de guardar.
    from .latex import garantir_latex_material

    garantir_latex_material(material)

    if web and isinstance(material, dict):
        material["_fontes"] = [f for f in dict.fromkeys(fontes) if f][:20]
    try:
        (validador or validar)(material)
    except (ValueError, TypeError, KeyError, AttributeError, AssertionError) as exc:
        raise OpenAIGenerationError(
            f"O material retornado não passou na validação: {exc}"
        ) from exc
    return material


def conversar(mensagens, *, max_tokens=None, timeout=None):
    """Resposta em texto livre para a conversa com a IA na resolução (core/conversa.py).

    `mensagens` vai como está para o chat (system, user, assistant). Confere o teto diário
    antes e soma o custo depois, como gerar_material. Devolve (texto, custo em dólar).
    """
    from .gasto import checar, custo_da_resposta, registrar

    checar()
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise OpenAIConfigError("Defina OPENAI_API_KEY antes de usar a conversa com a IA.")

    from openai import OpenAI

    base_url = os.getenv("OPENAI_BASE_URL")
    modelo = os.getenv("IA_CONVERSA_MODELO") or os.getenv(
        "OPENAI_MODEL", "openrouter/free" if base_url else "gpt-4o-mini"
    )
    client_kwargs = {"api_key": api_key, "max_retries": 0,
                     "timeout": timeout or float(os.getenv("IA_CONVERSA_TIMEOUT", "25"))}
    if base_url:
        client_kwargs["base_url"] = base_url
    extra = {}
    if base_url:
        # Raciocínio curto: o aluno está esperando a resposta na tela.
        extra = dict(reasoning_effort="low", extra_body={"usage": {"include": True}})
    max_saida = max_tokens or int(os.getenv("IA_CONVERSA_MAX_TOKENS", "3000"))
    try:
        resposta = OpenAI(**client_kwargs).chat.completions.create(
            model=modelo,
            messages=mensagens,
            max_completion_tokens=max_saida,
            **extra,
        )
    except Exception as exc:
        erro = OpenAIGenerationError(f"Falha na chamada da IA: {exc}")
        # A vez da conversa conta também nessa queda (achado V5): o aluno não repete sem fim a pergunta que estoura.
        erro.cobrada = _registrar_queda(exc, "\n".join(str(m.get("content") or "") for m in mensagens), max_saida)
        raise erro from exc

    usage = getattr(resposta, "usage", None)
    custo = custo_da_resposta(usage)[0]
    registrar(usage)
    escolha = resposta.choices[0]
    texto = (escolha.message.content or "").strip()
    if not texto:
        raise RespostaVazia(
            f"A IA não respondeu (motivo: {getattr(escolha, 'finish_reason', None) or 'não informado'})."
        )
    return texto, custo
