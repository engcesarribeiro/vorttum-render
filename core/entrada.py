"""Leitura do que vem do navegador (achado Q46 da auditoria de 30/12).

O json do Python aceita Infinity, NaN e 1e999 (vira infinito), e int() disso quebra com erro 500 em várias rotas.
Aqui esses valores são recusados como JSON inválido (ValueError, que as rotas já tratam como pedido inválido)."""

import json
import math


def _nao_aceita(valor):
    raise ValueError(f"número inválido: {valor}")


def _float(texto):
    x = float(texto)
    if not math.isfinite(x):
        raise ValueError("número inválido")
    return x


def ler_json(corpo):
    return json.loads(corpo, parse_constant=_nao_aceita, parse_float=_float)


def inteiro(valor, minimo, maximo, padrao=None):
    """Inteiro dentro de [minimo, maximo]. Valor ausente ou inválido: padrao (ou ValueError se padrao é None)."""
    try:
        n = int(valor)
    except (TypeError, ValueError, OverflowError):
        if padrao is None:
            raise ValueError("número inválido") from None
        return padrao
    return min(max(n, minimo), maximo)
