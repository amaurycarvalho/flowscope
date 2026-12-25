"""Validação de equivalência entre o legado fundamentalista e o SQLite."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from pathlib import Path

from flowscope.infrastructure.persistence.cutover import (
    EquivalenceCheck,
    EquivalenceReport,
    validate_equivalence,
)
from flowscope.infrastructure.persistence.errors import (
    PersistenceDecimalError,
    PersistenceValidationError,
)
from flowscope.infrastructure.persistence.fundamental_codecs import (
    RegistroFundamental,
    colunas_de_registro,
    projecao_de_registro,
    registro_de_legado,
    registro_de_payload,
)
from flowscope.infrastructure.persistence.fundamental_decimals import (
    FUNDAMENTAL_PROJECTION_FIELDS,
)
from flowscope.infrastructure.persistence.fundamental_repository import (
    FundamentalHistoryRepository,
    LinhaFundamental,
)
from flowscope.infrastructure.persistence.market_importer_common import (
    _ler_json,
)
from flowscope.infrastructure.persistence.paths import DataPaths

_ChaveObservacao = tuple[int, str]
_EntradaLegada = tuple[str, RegistroFundamental]


class FundamentalEquivalenceValidator:
    """Compara ``fundamentos/*.json`` com as observações persistidas."""

    def __init__(
        self: FundamentalEquivalenceValidator,
        repo: FundamentalHistoryRepository,
        paths: DataPaths,
    ) -> None:
        """Recebe o repositório de fundamentos e os caminhos lógicos."""
        self._repo = repo
        self._paths = paths
        self._root = Path(paths.legacy_root)

    def validar(self: FundamentalEquivalenceValidator) -> EquivalenceReport:
        """Executa todas as verificações e devolve o relatório consolidado."""
        legado, falhas_leitura = self._legado()
        if not legado and not falhas_leitura:
            return validate_equivalence(
                [
                    EquivalenceCheck(
                        "fundamentos_vazio",
                        True,
                        "nenhum store legado de fundamentos encontrado",
                    )
                ]
            )
        banco = {
            (linha.instrumento_id, linha.data): linha
            for linha in self._repo.listar_linhas()
        }
        checks = self._checks(legado, falhas_leitura, banco)
        return validate_equivalence(checks)

    def _legado(
        self: FundamentalEquivalenceValidator,
    ) -> tuple[dict[_ChaveObservacao, _EntradaLegada], list[str]]:
        """Lê o legado e indexa observações válidas pela chave natural."""
        legado: dict[_ChaveObservacao, _EntradaLegada] = {}
        falhas: list[str] = []
        for path in sorted((self._root / "fundamentos").glob("*.json")):
            self._ler_arquivo(path, legado, falhas)
        return legado, falhas

    def _ler_arquivo(
        self: FundamentalEquivalenceValidator,
        path: Path,
        legado: dict[_ChaveObservacao, _EntradaLegada],
        falhas: list[str],
    ) -> None:
        """Lê um arquivo legado de fundamentos e acumula divergências de leitura."""
        dados, erro = _ler_json(path)
        if erro or dados is None:
            falhas.append(f"{path.name}: JSON inválido ({erro})")
            return
        observacoes = dados.get("observacoes")
        if not isinstance(observacoes, Mapping):
            falhas.append(f"{path.name}: observacoes ausente")
            return
        ticker = path.stem.strip().upper()
        instrumento_id = self._repo.resolver_instrumento(ticker)
        if instrumento_id is None:
            falhas.append(f"{ticker}: instrumento ausente")
            return
        for data_iso, registro in observacoes.items():
            self._ler_observacao(
                ticker, instrumento_id, str(data_iso), registro, legado, falhas
            )

    def _ler_observacao(
        self: FundamentalEquivalenceValidator,
        ticker: str,
        instrumento_id: int,
        data_iso: str,
        registro: object,
        legado: dict[_ChaveObservacao, _EntradaLegada],
        falhas: list[str],
    ) -> None:
        """Decodifica uma observação legada e a adiciona ao mapa esperado."""
        try:
            decodificado = registro_de_legado(
                ticker, data_iso, registro  # type: ignore[arg-type]
            )
        except PersistenceValidationError as exc:
            falhas.append(f"{ticker}|{data_iso}: {exc}")
            return
        chave = (instrumento_id, decodificado.data.isoformat())
        if chave in legado and legado[chave][1].analise != decodificado.analise:
            falhas.append(f"{ticker}|{data_iso}: duplicidade divergente")
            return
        legado[chave] = (ticker, decodificado)

    def _checks(
        self: FundamentalEquivalenceValidator,
        legado: dict[_ChaveObservacao, _EntradaLegada],
        falhas_leitura: list[str],
        banco: dict[_ChaveObservacao, LinhaFundamental],
    ) -> list[EquivalenceCheck]:
        """Monta as verificações comparando legado e banco."""
        comuns = sorted(set(legado) & set(banco))
        checks = [
            EquivalenceCheck(
                "fundamentos_leitura",
                not falhas_leitura,
                "; ".join(falhas_leitura[:5]),
            ),
            EquivalenceCheck(
                "fundamentos_contagem",
                len(legado) == len(banco),
                f"legado={len(legado)} banco={len(banco)}",
            ),
            self._check_instrumentos(legado, banco),
            self._check_datas(legado, banco),
            self._check_metadados(legado, banco, comuns),
            self._check_payload(legado, banco, comuns),
            self._check_projecao(legado, banco, comuns),
            self._check_ausencia_zero(legado, banco, comuns),
        ]
        return checks

    def _check_instrumentos(
        self: FundamentalEquivalenceValidator,
        legado: dict[_ChaveObservacao, _EntradaLegada],
        banco: dict[_ChaveObservacao, LinhaFundamental],
    ) -> EquivalenceCheck:
        """Compara o conjunto de instrumentos com observações."""
        instrumentos_legado = sorted({chave[0] for chave in legado})
        instrumentos_banco = sorted({chave[0] for chave in banco})
        return EquivalenceCheck(
            "fundamentos_instrumentos",
            instrumentos_legado == instrumentos_banco,
            f"legado={len(instrumentos_legado)} banco={len(instrumentos_banco)}",
        )

    def _check_datas(
        self: FundamentalEquivalenceValidator,
        legado: dict[_ChaveObservacao, _EntradaLegada],
        banco: dict[_ChaveObservacao, LinhaFundamental],
    ) -> EquivalenceCheck:
        """Compara as datas persistidas por instrumento."""
        por_instrumento_legado = _datas_por_instrumento(
            (instrumento_id, data) for instrumento_id, data in legado
        )
        por_instrumento_banco = _datas_por_instrumento(
            (instrumento_id, data) for instrumento_id, data in banco
        )
        return EquivalenceCheck(
            "fundamentos_datas",
            por_instrumento_legado == por_instrumento_banco,
            "conjunto de datas divergente",
        )

    def _check_metadados(
        self: FundamentalEquivalenceValidator,
        legado: dict[_ChaveObservacao, _EntradaLegada],
        banco: dict[_ChaveObservacao, LinhaFundamental],
        comuns: list[_ChaveObservacao],
    ) -> EquivalenceCheck:
        """Compara versão, completude, parser e ``fetched_at``."""
        falhas: list[str] = []
        for chave in comuns:
            _, esperado = legado[chave]
            linha = banco[chave]
            try:
                atual = registro_de_payload(
                    linha.payload_json,
                    legado[chave][0],
                    _data_valida(chave[1]),
                )
            except PersistenceValidationError as exc:
                falhas.append(f"{chave}: payload inválido ({exc})")
                continue
            if _metadados_divergem(esperado, atual):
                falhas.append(f"{chave[0]}|{chave[1]}: metadados divergentes")
        return EquivalenceCheck(
            "fundamentos_metadados",
            not falhas,
            "; ".join(falhas[:5]),
        )

    def _check_payload(
        self: FundamentalEquivalenceValidator,
        legado: dict[_ChaveObservacao, _EntradaLegada],
        banco: dict[_ChaveObservacao, LinhaFundamental],
        comuns: list[_ChaveObservacao],
    ) -> EquivalenceCheck:
        """Compara a análise decodificada do payload com o legado."""
        falhas: list[str] = []
        for chave in comuns:
            ticker, esperado = legado[chave]
            try:
                atual = registro_de_payload(
                    banco[chave].payload_json,
                    ticker,
                    _data_valida(chave[1]),
                )
            except PersistenceValidationError as exc:
                falhas.append(f"{ticker}|{chave[1]}: {exc}")
                continue
            if atual.analise != esperado.analise:
                falhas.append(f"{ticker}|{chave[1]}: análise divergente")
        return EquivalenceCheck(
            "fundamentos_payload",
            not falhas,
            "; ".join(falhas[:5]),
        )

    def _check_projecao(
        self: FundamentalEquivalenceValidator,
        legado: dict[_ChaveObservacao, _EntradaLegada],
        banco: dict[_ChaveObservacao, LinhaFundamental],
        comuns: list[_ChaveObservacao],
    ) -> EquivalenceCheck:
        """Verifica coerência entre colunas tipadas e payload persistido."""
        falhas: list[str] = []
        for chave in comuns:
            ticker = legado[chave][0]
            try:
                atual = registro_de_payload(
                    banco[chave].payload_json,
                    ticker,
                    _data_valida(chave[1]),
                )
                colunas = colunas_de_registro(atual, self._repo.codec)
            except (PersistenceValidationError, PersistenceDecimalError) as exc:
                falhas.append(f"{ticker}|{chave[1]}: {exc}")
                continue
            if banco[chave].colunas != colunas:
                falhas.append(f"{ticker}|{chave[1]}: colunas x payload")
        return EquivalenceCheck(
            "fundamentos_projecao",
            not falhas,
            "; ".join(falhas[:5]),
        )

    def _check_ausencia_zero(
        self: FundamentalEquivalenceValidator,
        legado: dict[_ChaveObservacao, _EntradaLegada],
        banco: dict[_ChaveObservacao, LinhaFundamental],
        comuns: list[_ChaveObservacao],
    ) -> EquivalenceCheck:
        """Compara a projeção esperada com as colunas, preservando NULL e zero."""
        falhas: list[str] = []
        for chave in comuns:
            ticker, esperado = legado[chave]
            try:
                projecao = projecao_de_registro(esperado, self._repo.codec)
            except PersistenceDecimalError as exc:
                falhas.append(f"{ticker}|{chave[1]}: {exc}")
                continue
            for campo in FUNDAMENTAL_PROJECTION_FIELDS:
                if banco[chave].colunas.get(campo) != projecao[campo]:
                    falhas.append(f"{ticker}|{chave[1]}: {campo}")
                    break
        return EquivalenceCheck(
            "fundamentos_ausencia_zero",
            not falhas,
            "; ".join(falhas[:5]),
        )


def _datas_por_instrumento(
    chaves: object,
) -> dict[int, list[str]]:
    """Agrupa datas ISO por instrumento."""
    agrupado: dict[int, list[str]] = {}
    for instrumento_id, data in chaves:  # type: ignore[union-attr]
        agrupado.setdefault(int(instrumento_id), []).append(str(data))
    return {chave: sorted(valores) for chave, valores in agrupado.items()}


def _metadados_divergem(
    esperado: RegistroFundamental, atual: RegistroFundamental
) -> bool:
    """Indica se os metadados do envelope divergem do legado."""
    return (
        esperado.schema_version != atual.schema_version
        or esperado.completa != atual.completa
        or esperado.parser_version != atual.parser_version
        or esperado.fetched_at != atual.fetched_at
    )


def _data_valida(valor: str) -> date:
    """Retorna a chave ISO como ``date``."""
    return date.fromisoformat(valor)


def validar_fundamentos(
    repo: FundamentalHistoryRepository, paths: DataPaths
) -> EquivalenceReport:
    """Atalho de validação de equivalência do domínio de fundamentos."""
    return FundamentalEquivalenceValidator(repo, paths).validar()


__all__ = ["FundamentalEquivalenceValidator", "validar_fundamentos"]
