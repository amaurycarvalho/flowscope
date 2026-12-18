"""Resultados e mensagens do lote de atualização de documentos da watchlist."""

from __future__ import annotations

from dataclasses import dataclass, field

from flowscope.application.documentos.lote_execucao import ResultadoResumos
from flowscope.application.mapa_mental.modelos import ResultadoMapa, StatusMapa
from flowscope.presentation.gui.documentos_job import ResultadoAtualizacao


@dataclass(frozen=True)
class ResultadoResumoTicker:
    """Desfecho do resumo automático de um ticker."""

    ticker: str
    resultado: ResultadoResumos = field(default_factory=ResultadoResumos)
    resumidos: int = 0
    falhas: int = 0
    cota_esgotada: bool = False
    cancelado: bool = False

    @property
    def nao_conclusivos(self: ResultadoResumoTicker) -> int:
        """Quantidade de itens de extração não conclusiva processados."""
        return len(self.resultado.nao_conclusivos)


@dataclass(frozen=True)
class ResultadoNoticiasWatchlist:
    """Desfecho da aquisição de notícias dentro do lote."""

    adquiridos: int = 0
    falha: bool = False
    cancelado: bool = False


@dataclass(frozen=True)
class ResultadoResumoNoticias:
    """Desfecho do resumo em lote das notícias pendentes do lote."""

    resultado: ResultadoResumos = field(default_factory=ResultadoResumos)
    resumidos: int = 0
    falhas: int = 0
    cota_esgotada: bool = False
    cancelado: bool = False

    @property
    def nao_conclusivos(self: ResultadoResumoNoticias) -> int:
        """Quantidade de itens de extração não conclusiva processados."""
        return len(self.resultado.nao_conclusivos)


@dataclass(frozen=True)
class ResultadoLoteDocumentos:
    """Desfecho agregado da atualização e do resumo automático da watchlist."""

    atualizacoes: dict[str, ResultadoAtualizacao] = field(default_factory=dict)
    noticias: ResultadoNoticiasWatchlist | None = None
    resumos: dict[str, ResultadoResumoTicker] = field(default_factory=dict)
    resumo_cota_esgotada: bool = False
    resumo_cancelado: bool = False
    resumo_noticias: ResultadoResumoNoticias | None = None
    mapas: dict[str, ResultadoMapa] = field(default_factory=dict)
    mapa_cota_esgotada: bool = False
    mapa_cancelado: bool = False

    @staticmethod
    def _teve_novidade(resultado: ResultadoAtualizacao) -> bool:
        return bool(
            resultado.documentos.novos
            or resultado.titulos.novos
            or resultado.titulos.atualizados
        )

    @property
    def tickers_com_falha(self: ResultadoLoteDocumentos) -> int:
        """Tickers cuja atualização terminou com alguma falha."""
        return sum(
            1 for resultado in self.atualizacoes.values() if resultado.falhas
        )

    @property
    def tickers_atualizados(self: ResultadoLoteDocumentos) -> int:
        """Tickers sem falha que adquiriram ou atualizaram itens."""
        return sum(
            1
            for resultado in self.atualizacoes.values()
            if not resultado.falhas and self._teve_novidade(resultado)
        )

    @property
    def tickers_sem_novidades(self: ResultadoLoteDocumentos) -> int:
        """Tickers sem falha e sem itens novos ou atualizados."""
        return sum(
            1
            for resultado in self.atualizacoes.values()
            if not resultado.falhas and not self._teve_novidade(resultado)
        )

    @property
    def total_resumidos(self: ResultadoLoteDocumentos) -> int:
        """Total de resumos gerados na fase automática."""
        return sum(resumo.resumidos for resumo in self.resumos.values())

    @property
    def total_nao_conclusivos(self: ResultadoLoteDocumentos) -> int:
        """Total de itens não conclusivos encontrados no resumo automático."""
        return sum(resumo.nao_conclusivos for resumo in self.resumos.values())

    @property
    def total_falhas_resumo(self: ResultadoLoteDocumentos) -> int:
        """Total de falhas registradas na fase de resumo automático."""
        return sum(resumo.falhas for resumo in self.resumos.values())

    @property
    def total_resumidos_noticias(self: ResultadoLoteDocumentos) -> int:
        """Total de resumos de notícias gerados na fase automática."""
        if self.resumo_noticias is None:
            return 0
        return self.resumo_noticias.resumidos

    @property
    def total_nao_conclusivos_noticias(self: ResultadoLoteDocumentos) -> int:
        """Total de itens não conclusivos no resumo de notícias."""
        if self.resumo_noticias is None:
            return 0
        return self.resumo_noticias.nao_conclusivos

    @property
    def total_falhas_resumo_noticias(self: ResultadoLoteDocumentos) -> int:
        """Total de falhas registradas no resumo de notícias."""
        if self.resumo_noticias is None:
            return 0
        return self.resumo_noticias.falhas

    @property
    def total_mapas_atualizados(self: ResultadoLoteDocumentos) -> int:
        """Tickers com mapa mental gerado ou atualizado."""
        return sum(
            1 for r in self.mapas.values() if r.status is StatusMapa.ATUALIZADO
        )

    @property
    def total_mapas_ja_atualizados(self: ResultadoLoteDocumentos) -> int:
        """Tickers cujo mapa já estava atualizado."""
        return sum(
            1
            for r in self.mapas.values()
            if r.status is StatusMapa.JA_ATUALIZADO
        )

    @property
    def total_mapas_sem_fontes(self: ResultadoLoteDocumentos) -> int:
        """Tickers sem fontes elegíveis para o mapa mental."""
        return sum(
            1 for r in self.mapas.values() if r.status is StatusMapa.SEM_FONTES
        )

    @property
    def total_falhas_mapa(self: ResultadoLoteDocumentos) -> int:
        """Tickers com falha na atualização do mapa mental."""
        return sum(
            1 for r in self.mapas.values() if r.status is StatusMapa.FALHA
        )


from flowscope.presentation.gui.documentos_watchlist_mensagens import (
    mensagem_lote_documentos,
)

__all__ = [
    "ResultadoLoteDocumentos",
    "ResultadoNoticiasWatchlist",
    "ResultadoResumoNoticias",
    "ResultadoResumoTicker",
    "mensagem_lote_documentos",
]
