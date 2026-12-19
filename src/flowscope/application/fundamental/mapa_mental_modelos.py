"""Modelos de projeção da seção de avaliação no Mapa Mental."""

from dataclasses import dataclass

from flowscope.domain.mapa_mental import Classificacao, NoMapa

SECAO_AVALIACAO_TITULO = "Avaliação fundamentalista — Graham & Buffett"

@dataclass(frozen=True)
class ConexaoAvaliacao:
    """Conexão entre a avaliação e um elemento do mapa mental."""

    elemento_id: str
    titulo: str
    classificacao: Classificacao
    evidencia_id: str
    fonte: str
    contradicao: bool = False

@dataclass(frozen=True)
class SecaoAvaliacao:
    """View-model determinístico da seção de avaliação fundamentalista."""

    titulo: str
    nos: tuple[NoMapa, ...]
    markdown: str
    conexoes: tuple[ConexaoAvaliacao, ...]
    contradicoes: tuple[str, ...]

def _fmt_decimal(valor: object) -> str:
    """Formata valor decimal com duas casas para exibição."""
    if valor is None:
        return "N/A"
    texto = str(valor)
    try:
        from decimal import Decimal

        return f"{Decimal(texto):.2f}"
    except Exception:
        return texto
