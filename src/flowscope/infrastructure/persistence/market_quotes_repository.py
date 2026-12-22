"""Repositório SQLite de cotações, proveniência e datas."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from decimal import Decimal

from flowscope.domain.entities import TradeDay
from flowscope.domain.market import (
    TIPO_ALIAS_TICKER,
    ArquivoMercadoB3,
)
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.decimals import (
    DecimalCodec,
)
from flowscope.infrastructure.persistence.errors import (
    PersistenceValidationError,
)
from flowscope.infrastructure.persistence.market_codecs import (
    trade_day_de_linha,
)
from flowscope.infrastructure.persistence.market_decimals import market_codec
from flowscope.infrastructure.persistence.market_repository_common import (
    _agora,
    _data,
    _garantir_instrumento,
    _validar_relativo,
)


def _arquivo_de_linha(linha: Sequence[object]) -> ArquivoMercadoB3:
    """Mapeia linha de proveniência para o modelo de domínio."""
    return ArquivoMercadoB3(
        id=int(linha[0]),
        data_pregao=_data(linha[1]),
        caminho_relativo=str(linha[2]),
        hash_sha256=str(linha[3]),
        import_run_id=int(linha[4]) if linha[4] is not None else None,
        processado_em=str(linha[5]),
        divergencia=bool(linha[6]),
    )


class MarketQuotesRepository:
    """Implementação SQLite de cotações, proveniência e datas."""

    def __init__(
        self: MarketQuotesRepository, manager: DatabaseManager, codec: DecimalCodec | None = None
    ) -> None:
        """Recebe o gerenciador e o codec decimal central."""
        self._manager = manager
        self._codec = codec or market_codec()

    def salvar_arquivo(
        self: MarketQuotesRepository,
        *,
        data_pregao: date,
        caminho_relativo: str,
        hash_sha256: str,
        import_run_id: int | None = None,
        processado_em: str | None = None,
    ) -> ArquivoMercadoB3:
        """Registra a proveniência de um arquivo em transação própria."""
        with self._manager.write_transaction() as conn:
            arquivo, _ = self.salvar_arquivo_em(
                conn,
                data_pregao=data_pregao,
                caminho_relativo=caminho_relativo,
                hash_sha256=hash_sha256,
                import_run_id=import_run_id,
                processado_em=processado_em,
            )
            return arquivo

    def salvar_arquivo_em(
        self: MarketQuotesRepository,
        connection: object,
        *,
        data_pregao: date,
        caminho_relativo: str,
        hash_sha256: str,
        import_run_id: int | None = None,
        processado_em: str | None = None,
    ) -> tuple[ArquivoMercadoB3, bool]:
        """Variante transacional; retorna (arquivo, criado)."""
        relativo = _validar_relativo(caminho_relativo)
        if not isinstance(hash_sha256, str) or len(hash_sha256) != 64:
            raise PersistenceValidationError(
                f"Hash SHA-256 inválido para arquivo B3: {hash_sha256!r}"
            )
        dia = data_pregao.isoformat()
        existente = connection.execute(  # type: ignore[attr-defined]
            "SELECT id, data_pregao, caminho_relativo, hash_sha256, "
            "import_run_id, processado_em, divergencia FROM arquivo_mercado_b3 "
            "WHERE data_pregao = ? AND hash_sha256 = ?",
            (dia, hash_sha256),
        ).fetchone()
        if existente is not None:
            return _arquivo_de_linha(existente), False
        divergente = connection.execute(  # type: ignore[attr-defined]
            "SELECT 1 FROM arquivo_mercado_b3 WHERE data_pregao = ? LIMIT 1",
            (dia,),
        ).fetchone()
        momento = processado_em or _agora()
        cursor = connection.execute(  # type: ignore[attr-defined]
            "INSERT INTO arquivo_mercado_b3 "
            "(data_pregao, caminho_relativo, hash_sha256, import_run_id, "
            "processado_em, divergencia) VALUES (?, ?, ?, ?, ?, ?)",
            (
                dia,
                relativo,
                hash_sha256,
                import_run_id,
                momento,
                1 if divergente is not None else 0,
            ),
        )
        return (
            ArquivoMercadoB3(
                id=int(cursor.lastrowid),
                data_pregao=data_pregao,
                caminho_relativo=relativo,
                hash_sha256=hash_sha256,
                import_run_id=import_run_id,
                processado_em=momento,
                divergencia=divergente is not None,
            ),
            True,
        )

    def salvar_cotacao(
        self: MarketQuotesRepository,
        trade: TradeDay,
        *,
        arquivo_id: int | None = None,
        fonte: str = "B3",
        observado_em: str | None = None,
    ) -> str:
        """Grava uma cotação em transação própria."""
        with self._manager.write_transaction() as conn:
            return self.salvar_cotacao_em(
                conn,
                trade,
                arquivo_id=arquivo_id,
                fonte=fonte,
                observado_em=observado_em,
            )

    def salvar_cotacao_em(
        self: MarketQuotesRepository,
        connection: object,
        trade: TradeDay,
        *,
        arquivo_id: int | None = None,
        fonte: str = "B3",
        observado_em: str | None = None,
    ) -> str:
        """Variante transacional; retorna inserted/updated/ignored."""
        momento = observado_em or _agora()
        instrumento_id = _garantir_instrumento(
            connection,
            ticker=trade.ticker.value,
            fonte=fonte,
            observado_em=momento,
        )
        valores = self._valores_cotacao(trade)
        existente = connection.execute(  # type: ignore[attr-defined]
            "SELECT preco_minimo, preco_maximo, preco_medio, preco_ultimo, "
            "qtd_negocios, volume_financeiro, qtd_instrumentos, arquivo_id "
            "FROM cotacao_diaria WHERE instrumento_id = ? AND data_pregao = ? "
            "AND segmento = ?",
            (instrumento_id, trade.date.isoformat(), trade.segment),
        ).fetchone()
        if existente is not None and tuple(existente) == (
            *valores,
            arquivo_id,
        ):
            return "ignored"
        return self._gravar_cotacao(
            connection,
            instrumento_id=instrumento_id,
            trade=trade,
            valores=valores,
            arquivo_id=arquivo_id,
            momento=momento,
            existente=existente is not None,
        )

    def _valores_cotacao(self: MarketQuotesRepository, trade: TradeDay) -> tuple[int, ...]:
        """Codifica os campos decimais/inteiros da cotação."""
        codificar = self._codec.encode
        return (
            int(codificar("cotacao_diaria", "preco_minimo", trade.min_price.value)),
            int(codificar("cotacao_diaria", "preco_maximo", trade.max_price.value)),
            int(codificar("cotacao_diaria", "preco_medio", trade.avg_price.value)),
            int(codificar("cotacao_diaria", "preco_ultimo", trade.last_price.value)),
            int(codificar("cotacao_diaria", "qtd_negocios", trade.trades_qty.value)),
            int(
                codificar(
                    "cotacao_diaria", "volume_financeiro", trade.fin_vol
                )
            ),
            int(
                codificar(
                    "cotacao_diaria", "qtd_instrumentos", trade.fin_instr_qty
                )
            ),
        )

    def _gravar_cotacao(
        self: MarketQuotesRepository,
        connection: object,
        *,
        instrumento_id: int,
        trade: TradeDay,
        valores: tuple[int, ...],
        arquivo_id: int | None,
        momento: str,
        existente: bool,
    ) -> str:
        """Insere ou atualiza uma cotação codificada."""
        if existente:
            connection.execute(  # type: ignore[attr-defined]
                "UPDATE cotacao_diaria SET preco_minimo = ?, preco_maximo = ?, "
                "preco_medio = ?, preco_ultimo = ?, qtd_negocios = ?, "
                "volume_financeiro = ?, qtd_instrumentos = ?, arquivo_id = ?, "
                "atualizado_em = ? WHERE instrumento_id = ? AND data_pregao = ? "
                "AND segmento = ?",
                (
                    *valores,
                    arquivo_id,
                    momento,
                    instrumento_id,
                    trade.date.isoformat(),
                    trade.segment,
                ),
            )
            return "updated"
        connection.execute(  # type: ignore[attr-defined]
            "INSERT INTO cotacao_diaria "
            "(instrumento_id, data_pregao, segmento, preco_minimo, "
            "preco_maximo, preco_medio, preco_ultimo, qtd_negocios, "
            "volume_financeiro, qtd_instrumentos, arquivo_id, atualizado_em) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                instrumento_id,
                trade.date.isoformat(),
                trade.segment,
                *valores,
                arquivo_id,
                momento,
            ),
        )
        return "inserted"

    def obter_cotacoes(
        self: MarketQuotesRepository,
        inicio: date,
        fim: date,
        tickers: Sequence[str] | None = None,
    ) -> list[TradeDay]:
        """Retorna negociações persistidas no intervalo inclusivo."""
        with self._manager.connection() as conn:
            linhas = self._consultar_cotacoes(
                conn, inicio=inicio, fim=fim, tickers=tickers
            )
        return [trade_day_de_linha(linha, self._codec) for linha in linhas]

    def _consultar_cotacoes(
        self: MarketQuotesRepository,
        connection: object,
        *,
        inicio: date | None,
        fim: date | None,
        tickers: Sequence[str] | None,
        limite: int | None = None,
    ) -> list[tuple[object, ...]]:
        """Executa a consulta parametrizada de cotações com alias de ticker."""
        sql = (
            "SELECT c.data_pregao, a.valor, c.segmento, c.preco_minimo, "
            "c.preco_maximo, c.preco_medio, c.preco_ultimo, c.qtd_negocios, "
            "c.volume_financeiro, c.qtd_instrumentos FROM cotacao_diaria c "
            "JOIN instrumento_alias a ON a.instrumento_id = c.instrumento_id "
            "AND a.tipo = ? AND a.vigente_ate IS NULL WHERE 1 = 1"
        )
        params: list[object] = [TIPO_ALIAS_TICKER]
        if inicio is not None:
            sql += " AND c.data_pregao >= ?"
            params.append(inicio.isoformat())
        if fim is not None:
            sql += " AND c.data_pregao <= ?"
            params.append(fim.isoformat())
        if tickers:
            marcas = ",".join("?" for _ in tickers)
            sql += f" AND a.valor IN ({marcas})"
            params.extend(item.strip().upper() for item in tickers)
        sql += " ORDER BY c.data_pregao, a.valor, c.segmento"
        if limite is not None:
            sql += " LIMIT ?"
            params.append(limite)
        return list(connection.execute(sql, params).fetchall())  # type: ignore[attr-defined]

    def datas_disponiveis(
        self: MarketQuotesRepository, inicio: date | None = None, fim: date | None = None
    ) -> list[date]:
        """Lista datas com cotações persistidas."""
        sql = "SELECT DISTINCT data_pregao FROM cotacao_diaria WHERE 1 = 1"
        params: list[object] = []
        if inicio is not None:
            sql += " AND data_pregao >= ?"
            params.append(inicio.isoformat())
        if fim is not None:
            sql += " AND data_pregao <= ?"
            params.append(fim.isoformat())
        sql += " ORDER BY data_pregao"
        with self._manager.connection() as conn:
            linhas = conn.execute(sql, params).fetchall()
        return [date.fromisoformat(str(linha[0])) for linha in linhas]

    def possui_dados(self: MarketQuotesRepository, data: date) -> bool:
        """Indica se há cotação persistida para a data."""
        with self._manager.connection() as conn:
            linha = conn.execute(
                "SELECT 1 FROM cotacao_diaria WHERE data_pregao = ? LIMIT 1",
                (data.isoformat(),),
            ).fetchone()
        return linha is not None

    def obter_ultima_cotacao(
        self: MarketQuotesRepository, ticker: str, reference_date: date
    ) -> TradeDay | None:
        """Retorna a última cotação do ticker até a data de referência."""
        with self._manager.connection() as conn:
            linhas = self._consultar_cotacoes(
                conn,
                inicio=None,
                fim=reference_date,
                tickers=[ticker],
                limite=1,
            )
        return trade_day_de_linha(linhas[0], self._codec) if linhas else None

    def obter_extremos(
        self: MarketQuotesRepository, ticker: str, inicio: date, fim: date
    ) -> tuple[Decimal, Decimal] | None:
        """Retorna ``(mínimo, máximo)`` positivos das cotações no intervalo."""
        with self._manager.connection() as conn:
            linhas = conn.execute(
                "SELECT c.preco_minimo, c.preco_maximo FROM cotacao_diaria c "
                "JOIN instrumento_alias a ON a.instrumento_id = c.instrumento_id "
                "AND a.tipo = ? AND a.vigente_ate IS NULL "
                "WHERE a.valor = ? AND c.data_pregao BETWEEN ? AND ?",
                (
                    TIPO_ALIAS_TICKER,
                    ticker.strip().upper(),
                    inicio.isoformat(),
                    fim.isoformat(),
                ),
            ).fetchall()
        minimos: list[Decimal] = []
        maximos: list[Decimal] = []
        for minimo_bruto, maximo_bruto in linhas:
            minimo = self._codec.decode(
                "cotacao_diaria", "preco_minimo", minimo_bruto
            )
            maximo = self._codec.decode(
                "cotacao_diaria", "preco_maximo", maximo_bruto
            )
            if minimo > 0:
                minimos.append(minimo)
            if maximo > 0:
                maximos.append(maximo)
        if not minimos or not maximos:
            return None
        return min(minimos), max(maximos)

    def obter_proveniencia(
        self: MarketQuotesRepository, data_pregao: date
    ) -> tuple[ArquivoMercadoB3, ...]:
        """Retorna os arquivos registrados para a data de pregão."""
        with self._manager.connection() as conn:
            linhas = conn.execute(
                "SELECT id, data_pregao, caminho_relativo, hash_sha256, "
                "import_run_id, processado_em, divergencia "
                "FROM arquivo_mercado_b3 WHERE data_pregao = ? ORDER BY id",
                (data_pregao.isoformat(),),
            ).fetchall()
        return tuple(_arquivo_de_linha(linha) for linha in linhas)
