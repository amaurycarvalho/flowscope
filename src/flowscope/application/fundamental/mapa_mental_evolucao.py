"""Evolução histórica dos núcleos da avaliação fundamentalista."""

import itertools
from collections.abc import Sequence

from flowscope.domain.fundamental import (
    Filosofia,
    Recomendacao,
    ResultadoAvaliacao,
    causa_principal,
    detectar_causas,
)

DESCRICAO_FILOSOFIA = {
    Filosofia.GRAHAM: (
        "Benjamin Graham prioriza solidez financeira, estabilidade de lucros e "
        "dividendos, valuation conservador e margem de segurança contra perda "
        "permanente de capital."
    ),
    Filosofia.BUFFETT: (
        "Warren Buffett prioriza compreensibilidade, vantagem competitiva "
        "duradoura, gestão qualificada, rentabilidade consistente e compra com "
        "margem de segurança sobre o valor intrínseco."
    ),
}

def _texto_causa(
    anterior: ResultadoAvaliacao, atual: ResultadoAvaliacao
) -> str:
    """Formata as causas detectadas entre duas execuções."""
    causas = detectar_causas(anterior, atual)
    if causas:
        return ", ".join(c.value for c in causas)
    causa = causa_principal(anterior, atual)
    return causa.value if causa is not None else "sem causa"

def _linha_mudanca(
    anterior: ResultadoAvaliacao,
    atual: ResultadoAvaliacao,
    nome: str,
) -> str | None:
    """Retorna a linha de uma mudança, ou ``None`` quando não houve mudança."""
    rec_ant = _rec(anterior, nome)
    rec_nova = _rec(atual, nome)
    causas = detectar_causas(anterior, atual)
    if rec_ant == rec_nova and not causas:
        return None
    data = (
        atual.data_referencia.isoformat()
        if atual.data_referencia is not None
        else "N/A"
    )
    texto_causa = _texto_causa(anterior, atual)
    return (
        f"- {data}: {rec_ant.value if rec_ant else 'N/A'} → "
        f"{rec_nova.value if rec_nova else 'N/A'} (causa: {texto_causa})"
    )

def _linhas_evolucao(
    filosofia: Filosofia,
    resultado_atual: ResultadoAvaliacao,
    historico: Sequence[ResultadoAvaliacao],
) -> list[str]:
    """Descreve datas, recomendações anterior/nova e causas da evolução."""
    historico = list(historico)
    if resultado_atual not in historico:
        historico.append(resultado_atual)
    if len(historico) <= 1:
        return ["- Sem mudanças anteriores registradas."]
    nome = "graham" if filosofia is Filosofia.GRAHAM else "buffett"
    linhas = [
        linha
        for anterior, atual in itertools.pairwise(historico)
        if (linha := _linha_mudanca(anterior, atual, nome)) is not None
    ]
    return linhas or ["- Sem mudanças anteriores registradas."]

def _rec(resultado: ResultadoAvaliacao, nome: str) -> Recomendacao | None:
    """Retorna a recomendação da filosofia no resultado."""
    from flowscope.domain.fundamental import Filosofia

    filosofia = Filosofia.GRAHAM if nome == "graham" else Filosofia.BUFFETT
    return resultado.recomendacao(filosofia)
