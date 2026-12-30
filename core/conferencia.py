"""O que a conferência das folhas (core/folhas.py) usa daqui: se ela está ligada e o erro de folha reprovada.

As folhas do método Vortte, o simulado e os treinos livres têm conferência própria, por marcas (core/folhas.py):
a IA resolve cada questão de novo, do zero, sem ver o gabarito, e a que não bate é escrita de novo. Sem
OPENAI_API_KEY não há IA nenhuma, então não há o que conferir. IA_CONFERIR=0 desliga a conferência (só para
emergência: volta o risco de questão errada).

A conferência dos lotes do admin ("Gerar lote", e a trilha) saiu daqui na quinta auditoria (30/12, achado V32): o
"Gerar lote" e a trilha saíram do app e só os testes ainda chamavam esse caminho.
"""

import os


class ConferenciaReprovada(ValueError):
    """Sobrou questão que não passou na conferência depois das rodadas de correção."""


def ligada():
    return bool(os.getenv("OPENAI_API_KEY")) and os.getenv("IA_CONFERIR", "1") != "0"
