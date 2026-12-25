"""Leitura e persistência SQLite do provider de dividendos de BDR."""

from __future__ import annotations

from datetime import UTC, date, datetime
from pathlib import Path

from flowscope.application.market_ports import MarketProventosPort
from flowscope.domain.bdr import AvisoBdr, DadosBdr, DividendoBdr
from flowscope.domain.fii.dividends import DividendoConsolidado, consolidar_dividendos
from flowscope.infrastructure.b3.bdr.cache import PdfCache
from flowscope.infrastructure.fii.fundamentus.normalizers import para_data


def dados_bdr_sqlite(
    port: MarketProventosPort, ticker: str, reference_date: date
) -> DadosBdr | None:
    """Reconstrói dados de BDR a partir dos proventos persistidos."""
    registros = _registros_bdr(port, ticker)
    if not registros:
        return None
    primeiro = registros[0]
    return DadosBdr(
        dividendos=tuple(_dividendos_bdr(registros, reference_date)),
        nome_empresa=primeiro.entidade_nome,
        isin=primeiro.codigo_isin,
        avisos=_avisos_bdr(registros),
    )


def _registros_bdr(
    port: MarketProventosPort, ticker: str
) -> list[object]:
    """Filtra proventos com evidência ou fonte BDR."""
    return [
        registro
        for registro in port.obter_proventos(ticker)
        if _eh_bdr(registro)
    ]


def _eh_bdr(registro: object) -> bool:
    """Indica se o provento tem origem BDR."""
    if getattr(registro, "fonte_principal", "").upper() == "BDR":
        return True
    return any(
        evidencia.fonte.upper() == "BDR"
        for evidencia in getattr(registro, "evidencias", ())
    )


def _dividendos_bdr(
    registros: list[object], reference_date: date
) -> list[DividendoConsolidado]:
    """Retorna os proventos BDR em dividendos consolidados do período."""
    dividendos = [
        DividendoConsolidado(
            data_base=registro.data_base,
            valor=registro.valor_por_unidade,
            fonte="BDR",
        )
        for registro in registros
        if _elegivel_bdr(registro, reference_date)
    ]
    return consolidar_dividendos(dividendos)


def _elegivel_bdr(registro: object, reference_date: date) -> bool:
    """Indica se o provento tem data-base até a referência."""
    data_base = getattr(registro, "data_base", None)
    return data_base is not None and data_base <= reference_date


def _avisos_bdr(registros: list[object]) -> tuple[str, ...]:
    """Extrai os identificadores de avisos das evidências."""
    return tuple(
        evidencia.documento_id
        for registro in registros
        for evidencia in getattr(registro, "evidencias", ())
        if evidencia.documento_id
    )


def persistir_evento_bdr(
    port: MarketProventosPort,
    pdf_cache: PdfCache,
    cache_root: Path,
    ticker: str,
    evento: DividendoBdr,
    aviso: AvisoBdr,
    reference_date: date,
    *,
    data_aviso: object,
) -> None:
    """Grava evento de dividendo BDR como provento com PDF relativo."""
    if evento.valor is None:
        return
    caminho = pdf_cache.caminho(
        ticker, data_aviso(aviso, reference_date), aviso.id_noticia  # type: ignore[operator]
    )
    port.salvar_provento(
        ticker,
        tipo=evento.tipo or "Rendimento",
        valor_por_unidade=evento.valor,
        data_base=evento.data_com,
        data_pagamento=evento.data_pagamento,
        codigo_isin=evento.isin,
        entidade_nome=evento.empresa,
        fonte="BDR",
        documento_relativo=_relativo_ou_nome(caminho, cache_root),
        documento_id=aviso.id_noticia,
        observado_em=datetime.now(UTC).isoformat(),
    )


def _relativo_ou_nome(caminho: Path, raiz: Path) -> str:
    """Retorna caminho relativo à raiz lógica, ou o nome quando fora dela."""
    try:
        return caminho.resolve().relative_to(raiz.resolve()).as_posix()
    except ValueError:
        return caminho.name


def data_aviso(aviso: AvisoBdr, reference_date: date) -> date:
    """Resolve a data de referência do aviso para a árvore de cache."""
    texto = (aviso.data_publicacao or "").strip()
    if texto:
        try:
            return date.fromisoformat(texto[:10])
        except ValueError:
            convertida = para_data(texto)
            if convertida is not None:
                return convertida
    return reference_date


__all__ = ["dados_bdr_sqlite", "data_aviso", "persistir_evento_bdr"]
