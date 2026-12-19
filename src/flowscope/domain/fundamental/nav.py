"""Regras versionadas de NAV ajustado, separando contábil e econômico."""

from dataclasses import dataclass
from decimal import Decimal

from flowscope.domain.fundamental.dados import DadosAvaliacao

NAV_AJUSTADO_VERSION = "GB_NAV_V1"
_ZERO = Decimal(0)
_UM = Decimal(1)


@dataclass(frozen=True)
class NavAjustado:
    """Composição auditável do NAV contábil e do NAV ajustado."""

    nav_contabil: Decimal
    provisoes_credito: Decimal
    haircut_garantia: Decimal
    haircut_vacancia: Decimal
    haircut_laudo: Decimal
    haircut_concentracao: Decimal
    nav_ajustado: Decimal
    formula: str = (
        "(nav_contabil - provisoes) * (1 - haircut_garantia) * "
        "(1 - haircut_vacancia) * (1 - haircut_laudo) * "
        "(1 - haircut_concentracao)"
    )
    versao: str = NAV_AJUSTADO_VERSION


def _limitado(valor: Decimal) -> Decimal:
    """Limita um haircut percentual ao intervalo [0, 1]."""
    return min(max(valor, _ZERO), _UM)


def calcular_nav_ajustado(
    nav_contabil: Decimal,
    *,
    provisoes_credito: Decimal = _ZERO,
    haircut_garantia: Decimal = _ZERO,
    haircut_vacancia: Decimal = _ZERO,
    haircut_laudo: Decimal = _ZERO,
    haircut_concentracao: Decimal = _ZERO,
) -> NavAjustado:
    """Calcula o NAV ajustado aplicando regras versionadas de risco."""
    base = max(nav_contabil - provisoes_credito, _ZERO)
    for haircut in (
        haircut_garantia,
        haircut_vacancia,
        haircut_laudo,
        haircut_concentracao,
    ):
        base *= _UM - _limitado(haircut)
    return NavAjustado(
        nav_contabil=nav_contabil,
        provisoes_credito=provisoes_credito,
        haircut_garantia=haircut_garantia,
        haircut_vacancia=haircut_vacancia,
        haircut_laudo=haircut_laudo,
        haircut_concentracao=haircut_concentracao,
        nav_ajustado=max(base, _ZERO),
    )


def _nav_explicito(dados: DadosAvaliacao) -> NavAjustado | None:
    """Retorna o NAV ajustado explícito, quando todos os campos existem."""
    if dados.nav_ajustado is None or dados.nav_contabil is None:
        return None
    return NavAjustado(
        nav_contabil=dados.nav_contabil,
        provisoes_credito=dados.provisoes_credito or _ZERO,
        haircut_garantia=dados.haircut_garantia or _ZERO,
        haircut_vacancia=dados.haircut_vacancia or _ZERO,
        haircut_laudo=dados.haircut_laudo or _ZERO,
        haircut_concentracao=dados.haircut_concentracao or _ZERO,
        nav_ajustado=dados.nav_ajustado,
    )


def _tem_ajustes_nav(dados: DadosAvaliacao) -> bool:
    """Indica se existe ao menos um insumo versionado de ajuste do NAV."""
    return any(
        valor is not None
        for valor in (
            dados.provisoes_credito,
            dados.haircut_garantia,
            dados.haircut_vacancia,
            dados.haircut_laudo,
            dados.haircut_concentracao,
        )
    )


def nav_ajustado_de_dados(dados: DadosAvaliacao) -> NavAjustado | None:
    """Obtém o NAV ajustado explícito ou calculado dos campos do ativo."""
    explicito = _nav_explicito(dados)
    if explicito is not None:
        return explicito
    if dados.nav_contabil is None or not _tem_ajustes_nav(dados):
        return None
    return calcular_nav_ajustado(
        dados.nav_contabil,
        provisoes_credito=dados.provisoes_credito or _ZERO,
        haircut_garantia=dados.haircut_garantia or _ZERO,
        haircut_vacancia=dados.haircut_vacancia or _ZERO,
        haircut_laudo=dados.haircut_laudo or _ZERO,
        haircut_concentracao=dados.haircut_concentracao or _ZERO,
    )
