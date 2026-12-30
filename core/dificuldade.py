"""Nomes de mecanismos e dimensões que viram etiquetas (tags) das questões geradas pela IA.

A régua de dificuldade foi extinta em 26/12/2026 (o César: "não tem como medir a dificuldade de uma
questão com uma fórmula"). A conta antiga de 6 critérios que morava aqui saiu junto; os níveis que as
questões já tinham ficam guardados no banco (Questao.nivel), sem conta nova. Daqui só sobra TAGS.
"""

MECANISMOS = {
    "AD": "Aplicação direta", "AC": "Análise de casos", "Co": "Complemento", "Cs": "Consistência",
    "Cv": "Conversão", "En": "Encadeamento", "Eq": "Equivalência", "In": "Inversão",
    "It": "Integração", "Li": "Limiar", "ME": "Mudança de escala", "MF": "Mudança de foco",
    "Mo": "Modelagem", "Pe": "Periodicidade", "Rc": "Recorrência", "Re": "Restrição",
    "SM": "Seleção de método", "FP": "Fluxo fora do padrão",
}
DIMENSOES = {
    "Al": "Álgebra", "Ca": "Cálculo", "DP": "Datas e prazos", "Es": "Estratégia",
    "In": "Interdependência", "Mo": "Modelagem", "Rp": "Representação", "Rs": "Restrições",
}

TAGS = (
    "Para as etiquetas, use até três mecanismos e até três dimensões, tirados do passo decisivo. Mecanismos: "
    + ", ".join(sorted(MECANISMOS.values())) + ". Fluxo fora do padrão é quando os pagamentos fogem da "
    "regra do sistema: carência, entrada, balões, parcelas intermediárias ou amortização extra. Dimensões: "
    + ", ".join(sorted(DIMENSOES.values())) + ". "
)
