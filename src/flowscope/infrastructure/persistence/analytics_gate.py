"""Adaptadores SQLite e gate de fonte ativa dos motores analíticos.

Os adaptadores expõem as mesmas operações dos stores JSONL legados de
avaliação completa e simplificada, preservando os contratos dos consumidores.
O gate seleciona legado antes do cutover e somente SQLite depois dele, sem
dual-write e sem ler JSONL como fonte de verdade após a ativação.
"""

from __future__ import annotations

from datetime import date

from flowscope.application.analytics_ports import (
    PERFIL_COMPLETO,
    TIPO_GB_SIMPLE,
    TIPO_GRAHAM_BUFFETT,
    AnalyticsSourceGate,
)
from flowscope.domain.fundamental.models import ResultadoAvaliacao
from flowscope.domain.fundamental_simplificado.models import (
    PERFIL_SIMPLIFICADO,
    AvaliacaoSimplificada,
)
from flowscope.domain.persistence import DOMINIO_MOTORES_ANALITICOS
from flowscope.infrastructure.persistence.analytics_codecs import AnalyticsCodec
from flowscope.infrastructure.persistence.analytics_repository import (
    AnalyticsRepository,
)
from flowscope.infrastructure.persistence.errors import (
    PersistenceValidationError,
)


class _SQLiteRatingStoreBase:
    """Base dos adaptadores SQLite com contrato dos stores de rating."""

    def __init__(
        self: _SQLiteRatingStoreBase,
        repo: AnalyticsRepository,
        *,
        tipo_analise: str,
        perfil: str,
        classe_resultado: type,
        codec: AnalyticsCodec | None = None,
    ) -> None:
        """Recebe repositório, identidade do motor e classe do resultado."""
        self._repo = repo
        self._tipo_analise = tipo_analise
        self._perfil = perfil
        self._classe_resultado = classe_resultado
        self._codec = codec or repo.codec

    def registrar(self: _SQLiteRatingStoreBase, *args: object) -> None:
        """Anexa uma execução ao histórico, aceitando ``(resultado)`` ou par."""
        resultado, ticker = self._normalizar_argumentos(args)
        registro = self._codec.registro_de_resultado(
            resultado, ticker=ticker
        )
        if registro.tipo_analise != self._tipo_analise:
            raise PersistenceValidationError(
                "Resultado incompatível com o store solicitado"
            )
        self._repo.anexar(registro)

    adicionar = registrar
    salvar = registrar

    def _normalizar_argumentos(
        self: _SQLiteRatingStoreBase, args: tuple[object, ...]
    ) -> tuple[object, str]:
        """Normaliza as assinaturas de escrita aceitas pelos stores legados."""
        if len(args) == 1 and isinstance(args[0], self._classe_resultado):
            return args[0], str(getattr(args[0], "ticker", ""))
        if (
            len(args) == 2
            and isinstance(args[0], str)
            and isinstance(args[1], self._classe_resultado)
        ):
            return args[1], args[0]
        raise TypeError(
            "Use registrar(resultado) ou registrar(ticker, resultado)"
        )

    def historico(
        self: _SQLiteRatingStoreBase,
        ticker: str,
        *,
        incluir_invalidos: bool = False,
    ) -> list[object]:
        """Retorna o histórico persistido válido em ordem de append."""
        del incluir_invalidos
        registros = self._repo.historico(
            ticker,
            tipo_analise=self._tipo_analise,
            perfil=self._perfil,
        )
        return [registro.resultado for registro in registros]

    listar = historico

    def obter(
        self: _SQLiteRatingStoreBase,
        ticker: str,
        data_referencia: date | None = None,
    ) -> object | None:
        """Retorna a execução corrente aplicável à data de referência."""
        registro = self._repo.obter_ultimo(
            ticker,
            tipo_analise=self._tipo_analise,
            perfil=self._perfil,
            data_referencia=data_referencia,
        )
        return None if registro is None else registro.resultado

    def obter_exato(
        self: _SQLiteRatingStoreBase,
        ticker: str,
        data_referencia: date,
    ) -> object | None:
        """Retorna a última execução daquela data exata, se existir."""
        registros = self._repo.historico(
            ticker,
            tipo_analise=self._tipo_analise,
            perfil=self._perfil,
        )
        candidatos = [
            registro.resultado
            for registro in registros
            if registro.data_referencia == data_referencia
        ]
        return candidatos[-1] if candidatos else None

    def auditar(
        self: _SQLiteRatingStoreBase,
        ticker: str,
        data_referencia: date | None = None,
    ) -> object | None:
        """Alias de consulta para auditoria por ticker e data."""
        return self.obter(ticker, data_referencia)

    def tickers(self: _SQLiteRatingStoreBase) -> list[str]:
        """Lista tickers com resultados persistidos no tipo/perfil."""
        return self._repo.tickers(
            tipo_analise=self._tipo_analise, perfil=self._perfil
        )

    def compactar(
        self: _SQLiteRatingStoreBase,
        ticker: str,
        *,
        manter_ultimas: int | None = None,
        antes_de: date | None = None,
    ) -> int:
        """Não remove histórico: o repositório SQLite é append-only."""
        del ticker, manter_ultimas, antes_de
        return 0


class ResultadoCompletoSQLiteStore(_SQLiteRatingStoreBase):
    """Store SQLite compatível com ``RatingStorePort`` completo."""

    def __init__(
        self: ResultadoCompletoSQLiteStore,
        repo: AnalyticsRepository,
        *,
        codec: AnalyticsCodec | None = None,
    ) -> None:
        """Configura o store para resultados Graham/Buffett completos."""
        super().__init__(
            repo,
            tipo_analise=TIPO_GRAHAM_BUFFETT,
            perfil=PERFIL_COMPLETO,
            classe_resultado=ResultadoAvaliacao,
            codec=codec,
        )


class ResultadoSimplificadoSQLiteStore(_SQLiteRatingStoreBase):
    """Store SQLite compatível com ``RatingSimplificadoStorePort``."""

    def __init__(
        self: ResultadoSimplificadoSQLiteStore,
        repo: AnalyticsRepository,
        *,
        codec: AnalyticsCodec | None = None,
    ) -> None:
        """Configura o store para resultados do perfil ``GB_SIMPLE_V1``."""
        super().__init__(
            repo,
            tipo_analise=TIPO_GB_SIMPLE,
            perfil=PERFIL_SIMPLIFICADO,
            classe_resultado=AvaliacaoSimplificada,
            codec=codec,
        )

    ultima = _SQLiteRatingStoreBase.obter


class _GatedRatingStoreBase:
    """Base de delegação gateada entre store legado e SQLite."""

    def __init__(
        self: _GatedRatingStoreBase,
        *,
        gate: AnalyticsSourceGate,
        legacy: object,
        sqlite: object,
    ) -> None:
        """Recebe o gate de cutover, o store legado e o adaptador SQLite."""
        self._gate = gate
        self._legacy = legacy
        self._sqlite = sqlite

    def _ativo(self: _GatedRatingStoreBase) -> object:
        """Retorna o store da fonte ativa do domínio."""
        if (
            self._gate.active_source(DOMINIO_MOTORES_ANALITICOS)
            == "sqlite"
        ):
            return self._sqlite
        return self._legacy

    def registrar(self: _GatedRatingStoreBase, *args: object) -> None:
        """Registra somente na fonte ativa, sem dual-write."""
        self._ativo().registrar(*args)  # type: ignore[attr-defined]

    adicionar = registrar
    salvar = registrar

    def historico(self: _GatedRatingStoreBase, *args: object, **kwargs: object) -> list:
        """Consulta o histórico somente na fonte ativa."""
        return self._ativo().historico(*args, **kwargs)  # type: ignore[attr-defined]

    listar = historico

    def obter(self: _GatedRatingStoreBase, *args: object, **kwargs: object) -> object | None:
        """Consulta a execução corrente somente na fonte ativa."""
        return self._ativo().obter(*args, **kwargs)  # type: ignore[attr-defined]

    def obter_exato(self: _GatedRatingStoreBase, *args: object, **kwargs: object) -> object | None:
        """Consulta a execução exata somente na fonte ativa."""
        return self._ativo().obter_exato(*args, **kwargs)  # type: ignore[attr-defined]

    def auditar(self: _GatedRatingStoreBase, *args: object, **kwargs: object) -> object | None:
        """Consulta de auditoria somente na fonte ativa."""
        return self._ativo().auditar(*args, **kwargs)  # type: ignore[attr-defined]

    def tickers(self: _GatedRatingStoreBase) -> list[str]:
        """Lista tickers somente na fonte ativa."""
        return list(self._ativo().tickers())  # type: ignore[attr-defined]

    def compactar(self: _GatedRatingStoreBase, *args: object, **kwargs: object) -> int:
        """Delega compactação explícita à fonte ativa."""
        return int(self._ativo().compactar(*args, **kwargs))  # type: ignore[attr-defined]

    def __getattr__(self: _GatedRatingStoreBase, nome: str) -> object:
        """Encaminha atributos auxiliares para a fonte ativa."""
        if nome.startswith("_"):
            raise AttributeError(nome)
        return getattr(self._ativo(), nome)


class GatedFundamentalRatingStore(_GatedRatingStoreBase):
    """Seleciona legado ou SQLite para o perfil completo."""


class GatedFundamentalSimplificadoStore(_GatedRatingStoreBase):
    """Seleciona legado ou SQLite para o perfil simplificado."""


__all__ = [
    "GatedFundamentalRatingStore",
    "GatedFundamentalSimplificadoStore",
    "ResultadoCompletoSQLiteStore",
    "ResultadoSimplificadoSQLiteStore",
]
