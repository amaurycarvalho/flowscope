"""Validação de equivalência entre os stores legados e o banco de mercado."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

from flowscope.infrastructure.persistence.cutover import (
    EquivalenceCheck,
    EquivalenceReport,
    validate_equivalence,
)
from flowscope.infrastructure.persistence.market_equivalence_checks import (
    checks_aliases,
    checks_carteiras,
    checks_cotacoes,
    checks_identidade,
    checks_indices,
    checks_listagens,
)
from flowscope.infrastructure.persistence.market_equivalence_market_checks import (
    check_proventos,
    checks_short_interest,
)
from flowscope.infrastructure.persistence.market_repositories import (
    MarketRepository,
)
from flowscope.infrastructure.persistence.paths import DataPaths


class MarketEquivalenceValidator:
    """Compara cada dataset legado com o conteúdo persistido no banco."""

    def __init__(
        self: MarketEquivalenceValidator,
        repo: MarketRepository,
        paths: DataPaths,
        *,
        proventos_esperados: Mapping[str, Sequence[Mapping[str, object]]]
        | None = None,
    ) -> None:
        """Recebe o repositório de mercado, caminhos e proventos esperados."""
        self._repo = repo
        self._paths = paths
        self._root = Path(paths.legacy_root)
        self._proventos_esperados = proventos_esperados

    def validar(self: MarketEquivalenceValidator) -> EquivalenceReport:
        """Executa todas as verificações e devolve o relatório consolidado."""
        checks = self._checks()
        if not checks:
            checks.append(
                EquivalenceCheck(
                    "legado_vazio",
                    True,
                    "nenhum store legado de mercado encontrado",
                )
            )
        return validate_equivalence(checks)

    def _checks(self: MarketEquivalenceValidator) -> list[EquivalenceCheck]:
        """Coleta as verificações de todos os datasets de mercado."""
        checks: list[EquivalenceCheck] = []
        checks.extend(checks_identidade(self._repo, self._root))
        checks.extend(checks_aliases(self._repo, self._root))
        checks.extend(checks_cotacoes(self._repo, self._root))
        checks.extend(checks_carteiras(self._repo, self._root))
        checks.extend(checks_listagens(self._repo, self._root))
        checks.extend(checks_indices(self._repo, self._root))
        checks.extend(checks_short_interest(self._repo, self._root))
        checks.append(
            check_proventos(self._repo, self._proventos_esperados)
        )
        return checks


def validar_mercado(
    repo: MarketRepository,
    paths: DataPaths,
    *,
    proventos_esperados: Mapping[str, Sequence[Mapping[str, object]]]
    | None = None,
) -> EquivalenceReport:
    """Atalho de validação de equivalência do domínio de mercado."""
    return MarketEquivalenceValidator(
        repo, paths, proventos_esperados=proventos_esperados
    ).validar()


__all__ = ["MarketEquivalenceValidator", "validar_mercado"]
