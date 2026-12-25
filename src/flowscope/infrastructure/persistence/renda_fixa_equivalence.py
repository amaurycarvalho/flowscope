"""Validação de equivalência entre direitos/obrigações legados e o SQLite."""

from __future__ import annotations

from dataclasses import fields
from pathlib import Path

from flowscope.domain.renda_fixa import CarteiraTitulos
from flowscope.infrastructure.persistence.cutover import (
    EquivalenceCheck,
    EquivalenceReport,
    validate_equivalence,
)
from flowscope.infrastructure.persistence.errors import (
    PersistenceDecimalError,
    PersistenceValidationError,
)
from flowscope.infrastructure.persistence.market_importer_common import (
    _ler_json,
)
from flowscope.infrastructure.persistence.paths import DataPaths
from flowscope.infrastructure.persistence.renda_fixa_codecs import (
    carteira_de_payload,
    carteira_legada_de_dict,
)
from flowscope.infrastructure.persistence.renda_fixa_decimals import rights_codec
from flowscope.infrastructure.persistence.renda_fixa_repository import (
    LinhaSnapshotDireitos,
    TitulosSQLiteRepository,
)

_CAMPOS_CABECALHO = (
    "parser_version",
    "data_referencia",
    "adquirido_em",
    "assinatura",
    "cnpj",
    "tipo_ativo",
)


class RendaFixaEquivalenceValidator:
    """Compara ``direitos-obrigacoes/*.json`` com os snapshots persistidos."""

    def __init__(
        self: RendaFixaEquivalenceValidator,
        repo: TitulosSQLiteRepository,
        paths: DataPaths,
    ) -> None:
        """Recebe o repositório de direitos e os caminhos lógicos."""
        self._repo = repo
        self._paths = paths
        self._root = Path(paths.legacy_root)

    def validar(self: RendaFixaEquivalenceValidator) -> EquivalenceReport:
        """Executa todas as verificações e devolve o relatório consolidado."""
        legado, falhas_leitura = self._legado()
        if not legado and not falhas_leitura:
            return validate_equivalence(
                [
                    EquivalenceCheck(
                        "direitos_vazio",
                        True,
                        "nenhum store legado de direitos encontrado",
                    )
                ]
            )
        banco = {
            linha.instrumento_id: linha
            for linha in self._repo.listar_snapshots()
        }
        return validate_equivalence(
            self._checks(legado, falhas_leitura, banco)
        )

    def _legado(
        self: RendaFixaEquivalenceValidator,
    ) -> tuple[dict[int, tuple[str, CarteiraTitulos]], list[str]]:
        """Lê os arquivos legados e indexa carteiras por instrumento."""
        legado: dict[int, tuple[str, CarteiraTitulos]] = {}
        falhas: list[str] = []
        for path in sorted(
            (self._root / "direitos-obrigacoes").glob("*.json")
        ):
            self._ler_arquivo(path, legado, falhas)
        return legado, falhas

    def _ler_arquivo(
        self: RendaFixaEquivalenceValidator,
        path: Path,
        legado: dict[int, tuple[str, CarteiraTitulos]],
        falhas: list[str],
    ) -> None:
        """Lê uma carteira legada e acumula divergências de leitura."""
        dados, erro = _ler_json(path)
        if erro or dados is None:
            falhas.append(f"{path.name}: JSON inválido ({erro})")
            return
        ticker = path.stem.strip().upper()
        try:
            carteira = carteira_legada_de_dict(dados)
        except (
            PersistenceValidationError,
            TypeError,
            ValueError,
            KeyError,
            ArithmeticError,
        ) as exc:
            falhas.append(f"{ticker}: carteira inválida ({exc})")
            return
        instrumento_id = self._repo.resolver_instrumento(
            carteira.ticker or ticker
        )
        if instrumento_id is None:
            falhas.append(f"{ticker}: instrumento ausente")
            return
        legado[instrumento_id] = (carteira.ticker or ticker, carteira)

    def _checks(
        self: RendaFixaEquivalenceValidator,
        legado: dict[int, tuple[str, CarteiraTitulos]],
        falhas_leitura: list[str],
        banco: dict[int, LinhaSnapshotDireitos],
    ) -> list[EquivalenceCheck]:
        """Monta as verificações comparando legado e banco."""
        comuns = sorted(set(legado) & set(banco))
        return [
            EquivalenceCheck(
                "direitos_leitura",
                not falhas_leitura,
                "; ".join(falhas_leitura[:5]),
            ),
            EquivalenceCheck(
                "direitos_contagem",
                len(legado) == len(banco),
                f"legado={len(legado)} banco={len(banco)}",
            ),
            EquivalenceCheck(
                "direitos_instrumentos",
                sorted(legado) == sorted(banco),
                "conjunto de instrumentos divergente",
            ),
            self._check_cabecalho(legado, banco, comuns),
            self._check_carteira(legado, banco, comuns),
            self._check_contagens(legado, banco, comuns),
        ]

    def _check_cabecalho(
        self: RendaFixaEquivalenceValidator,
        legado: dict[int, tuple[str, CarteiraTitulos]],
        banco: dict[int, LinhaSnapshotDireitos],
        comuns: list[int],
    ) -> EquivalenceCheck:
        """Compara cabeçalho tipado com os campos da carteira legada."""
        falhas: list[str] = []
        for instrumento_id in comuns:
            ticker, carteira = legado[instrumento_id]
            esperado = _cabecalho_de_carteira(carteira)
            atual = {
                campo: banco[instrumento_id].cabecalho.get(campo)
                for campo in _CAMPOS_CABECALHO
            }
            if atual != esperado:
                falhas.append(f"{ticker}: cabeçalho divergente")
        return EquivalenceCheck(
            "direitos_cabecalho",
            not falhas,
            "; ".join(falhas[:5]),
        )

    def _check_carteira(
        self: RendaFixaEquivalenceValidator,
        legado: dict[int, tuple[str, CarteiraTitulos]],
        banco: dict[int, LinhaSnapshotDireitos],
        comuns: list[int],
    ) -> EquivalenceCheck:
        """Compara a carteira decodificada campo a campo."""
        falhas: list[str] = []
        for instrumento_id in comuns:
            ticker, esperado = legado[instrumento_id]
            try:
                atual = carteira_de_payload(
                    banco[instrumento_id].payload_json, rights_codec()
                )
            except (
                PersistenceValidationError,
                PersistenceDecimalError,
                ValueError,
                TypeError,
                KeyError,
            ) as exc:
                falhas.append(f"{ticker}: payload inválido ({exc})")
                continue
            divergencias = _campos_divergentes(esperado, atual)
            if divergencias:
                falhas.append(
                    f"{ticker}: campos divergentes {', '.join(divergencias)}"
                )
        return EquivalenceCheck(
            "direitos_carteira",
            not falhas,
            "; ".join(falhas[:5]),
        )

    def _check_contagens(
        self: RendaFixaEquivalenceValidator,
        legado: dict[int, tuple[str, CarteiraTitulos]],
        banco: dict[int, LinhaSnapshotDireitos],
        comuns: list[int],
    ) -> EquivalenceCheck:
        """Compara contagens de títulos, agregados, ausências e fontes."""
        falhas: list[str] = []
        for instrumento_id in comuns:
            ticker, esperado = legado[instrumento_id]
            try:
                atual = carteira_de_payload(
                    banco[instrumento_id].payload_json, rights_codec()
                )
            except (
                PersistenceValidationError,
                PersistenceDecimalError,
                ValueError,
                TypeError,
                KeyError,
            ) as exc:
                falhas.append(f"{ticker}: {exc}")
                continue
            if _contagens(esperado) != _contagens(atual):
                falhas.append(f"{ticker}: contagens divergentes")
        return EquivalenceCheck(
            "direitos_contagens",
            not falhas,
            "; ".join(falhas[:5]),
        )


def _cabecalho_de_carteira(
    carteira: CarteiraTitulos,
) -> dict[str, object]:
    """Extrai o cabeçalho tipado esperado de uma carteira."""
    return {
        "parser_version": carteira.parser_version,
        "data_referencia": (
            carteira.data_referencia.isoformat()
            if carteira.data_referencia is not None
            else None
        ),
        "adquirido_em": carteira.adquirido_em,
        "assinatura": carteira.assinatura,
        "cnpj": carteira.cnpj,
        "tipo_ativo": carteira.tipo_ativo,
    }


def _campos_divergentes(
    esperado: CarteiraTitulos, atual: CarteiraTitulos
) -> list[str]:
    """Lista os campos da carteira cujos valores diferem."""
    return [
        campo.name
        for campo in fields(CarteiraTitulos)
        if getattr(esperado, campo.name) != getattr(atual, campo.name)
    ]


def _contagens(carteira: CarteiraTitulos) -> tuple[int, ...]:
    """Retorna as contagens das coleções e fontes da carteira."""
    return (
        len(carteira.obrigacoes),
        len(carteira.direitos),
        len(carteira.agregados),
        len(carteira.ausencias),
        len(carteira.fontes),
    )


def validar_direitos(
    repo: TitulosSQLiteRepository, paths: DataPaths
) -> EquivalenceReport:
    """Atalho de validação de equivalência do domínio de direitos."""
    return RendaFixaEquivalenceValidator(repo, paths).validar()


__all__ = ["RendaFixaEquivalenceValidator", "validar_direitos"]
