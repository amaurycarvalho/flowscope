"""Resultados e mensagens do lote de atualização de documentos da watchlist."""

from __future__ import annotations

from dataclasses import dataclass, field

from flowscope.application.documentos.lote_execucao import ResultadoResumos
from flowscope.application.mapa_mental.modelos import ResultadoMapa, StatusMapa
from flowscope.presentation.gui.documentos_job import ResultadoAtualizacao
from flowscope.presentation.gui.documentos_watchlist_mapas_msg import (
    mensagem_mapas,
)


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
class ResultadoLoteDocumentos:
    """Desfecho agregado da atualização e do resumo automático da watchlist."""

    atualizacoes: dict[str, ResultadoAtualizacao] = field(default_factory=dict)
    resumos: dict[str, ResultadoResumoTicker] = field(default_factory=dict)
    resumo_cota_esgotada: bool = False
    resumo_cancelado: bool = False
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


def _mensagem_atualizacoes(
    resultado: ResultadoLoteDocumentos,
) -> tuple[str | None, str]:
    """Monta a parte da mensagem referente à atualização dos tickers."""
    if not resultado.atualizacoes:
        return None, ""
    falhas = resultado.tickers_com_falha
    texto = (
        f"Atualização: {resultado.tickers_atualizados} atualizado(s), "
        f"{resultado.tickers_sem_novidades} sem novidades, "
        f"{falhas} com falha"
    )
    return texto, "⚠" if falhas else ""


def _mensagem_resumos(
    resultado: ResultadoLoteDocumentos,
) -> tuple[str | None, str]:
    """Monta a parte da mensagem referente ao resumo automático."""
    houve_resumo = bool(
        resultado.resumos
        or resultado.resumo_cota_esgotada
        or resultado.resumo_cancelado
    )
    if not houve_resumo:
        return None, ""
    total = resultado.total_resumidos
    if resultado.resumo_cota_esgotada:
        return (
            f"Resumos interrompidos: cota da I.A. esgotada ({total} gerado(s))",
            "⚠",
        )
    if resultado.resumo_cancelado:
        return f"Resumos interrompidos ({total} gerado(s))", "⚠"
    falhas = resultado.total_falhas_resumo
    texto = (
        f"Resumos: {total} gerado(s), "
        f"{resultado.total_nao_conclusivos} não conclusivo(s), "
        f"{falhas} falha(s)"
    )
    return texto, "⚠" if falhas else ""


def mensagem_lote_documentos(
    resultado: ResultadoLoteDocumentos,
) -> tuple[str, str]:
    """Monta a mensagem agregada do desfecho do lote da watchlist."""
    partes: list[str] = []
    icone = ""
    for texto, icone_parte in (
        _mensagem_atualizacoes(resultado),
        _mensagem_resumos(resultado),
        mensagem_mapas(resultado),
    ):
        if texto:
            partes.append(texto)
            icone = icone or icone_parte
    if not partes:
        return ("Nenhuma atualização de documentos realizada.", "ℹ")
    return ("; ".join(partes) + ".", icone or "✓")
