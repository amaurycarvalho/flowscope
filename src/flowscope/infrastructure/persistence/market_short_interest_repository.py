"""Repositório SQLite de short interest."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from decimal import Decimal

from flowscope.domain.market import (
    TIPO_ALIAS_ISIN,
    TIPO_ALIAS_NOME_EXIBICAO,
    TIPO_ALIAS_TICKER,
    TIPO_ALIAS_TIPO_NEGOCIACAO,
    ShortInterestRegistro,
)
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.decimals import (
    DecimalCodec,
)
from flowscope.infrastructure.persistence.market_decimals import market_codec
from flowscope.infrastructure.persistence.market_repository_common import (
    _agora,
    _garantir_instrumento,
    _instrumento_por_alias_ativo,
    _salvar_alias,
)


def _saldo_inteiro(codec: DecimalCodec, valor: int | Decimal) -> int:
    """Valida e codifica a quantidade inteira de ações alugadas."""
    return int(codec.encode("short_interest", "acoes_alugadas", valor))


def _campos_enriquecimento(
    dados: Mapping[str, object] | None,
) -> tuple[str | None, str | None, str | None, str | None]:
    """Extrai ISIN, empresa, tipo e mercado do enriquecimento."""
    if not dados:
        return (None, None, None, None)
    return (
        _texto_opcional(dados.get("isin")),
        _texto_opcional(dados.get("empresa")),
        _texto_opcional(dados.get("tipo")),
        _texto_opcional(dados.get("mercado")),
    )


def _texto_opcional(valor: object) -> str | None:
    """Retorna valor opcional em texto não vazio."""
    if valor is None:
        return None
    texto = str(valor).strip()
    return texto or None


class MarketShortInterestRepository:
    """Implementação SQLite do short interest por instrumento e data."""

    def __init__(
        self: MarketShortInterestRepository, manager: DatabaseManager, codec: DecimalCodec | None = None
    ) -> None:
        """Recebe o gerenciador e o codec decimal central."""
        self._manager = manager
        self._codec = codec or market_codec()

    def salvar_saldos(
        self: MarketShortInterestRepository,
        data_referencia: date,
        saldos: Mapping[str, int | Decimal],
        *,
        enriquecimento: Mapping[str, Mapping[str, object]] | None = None,
        fonte: str = "B3",
        observado_em: str | None = None,
    ) -> dict[str, int]:
        """Grava saldos e aliases enriquecidos em transação própria."""
        with self._manager.write_transaction() as conn:
            return self.salvar_saldos_em(
                conn,
                data_referencia,
                saldos,
                enriquecimento=enriquecimento,
                fonte=fonte,
                observado_em=observado_em,
            )

    def salvar_saldos_em(
        self: MarketShortInterestRepository,
        connection: object,
        data_referencia: date,
        saldos: Mapping[str, int | Decimal],
        *,
        enriquecimento: Mapping[str, Mapping[str, object]] | None = None,
        fonte: str = "B3",
        observado_em: str | None = None,
    ) -> dict[str, int]:
        """Variante transacional de gravação de saldos."""
        momento = observado_em or _agora()
        contagem = {"inserted": 0, "updated": 0, "ignored": 0}
        for ticker, valor in saldos.items():
            resultado = self._salvar_saldo(
                connection,
                ticker=ticker,
                data_referencia=data_referencia,
                valor=valor,
                enriquecimento=enriquecimento,
                fonte=fonte,
                momento=momento,
            )
            contagem[resultado] += 1
        return contagem

    def _salvar_saldo(
        self: MarketShortInterestRepository,
        connection: object,
        *,
        ticker: str,
        data_referencia: date,
        valor: int | Decimal,
        enriquecimento: Mapping[str, Mapping[str, object]] | None,
        fonte: str,
        momento: str,
    ) -> str:
        """Insere/atualiza um saldo e enriquece o instrumento."""
        normalizado = ticker.strip().upper()
        saldo = _saldo_inteiro(self._codec, valor)
        dados = _enriquecimento_do_ticker(enriquecimento, normalizado)
        isin, empresa, tipo, mercado = _campos_enriquecimento(dados)
        instrumento_id = _garantir_instrumento(
            connection,
            ticker=normalizado,
            mercado=mercado,
            fonte=fonte,
            observado_em=momento,
        )
        self._registrar_enriquecimento(
            connection,
            instrumento_id,
            ticker=normalizado,
            isin=isin,
            empresa=empresa,
            tipo=tipo,
            fonte=fonte,
            momento=momento,
        )
        existente = connection.execute(  # type: ignore[attr-defined]
            "SELECT acoes_alugadas, isin, empresa, tipo, mercado, fonte "
            "FROM short_interest WHERE instrumento_id = ? "
            "AND data_referencia = ?",
            (instrumento_id, data_referencia.isoformat()),
        ).fetchone()
        if existente is not None and tuple(existente) == (
            saldo,
            isin,
            empresa,
            tipo,
            mercado,
            fonte,
        ):
            return "ignored"
        return self._gravar_saldo(
            connection,
            instrumento_id=instrumento_id,
            data_referencia=data_referencia,
            saldo=saldo,
            campos=(isin, empresa, tipo, mercado),
            fonte=fonte,
            momento=momento,
            existente=existente is not None,
        )

    def _registrar_enriquecimento(
        self: MarketShortInterestRepository,
        connection: object,
        instrumento_id: int,
        *,
        ticker: str,
        isin: str | None,
        empresa: str | None,
        tipo: str | None,
        fonte: str,
        momento: str,
    ) -> None:
        """Registra aliases adicionais trazidos pela nova aquisição."""
        del ticker
        for tipo_alias, valor in (
            (TIPO_ALIAS_ISIN, isin),
            (TIPO_ALIAS_NOME_EXIBICAO, empresa),
            (TIPO_ALIAS_TIPO_NEGOCIACAO, tipo),
        ):
            if valor:
                _salvar_alias(
                    connection,
                    instrumento_id,
                    tipo=tipo_alias,
                    valor=valor,
                    fonte=fonte,
                    observado_em=momento,
                )

    def _gravar_saldo(
        self: MarketShortInterestRepository,
        connection: object,
        *,
        instrumento_id: int,
        data_referencia: date,
        saldo: int,
        campos: tuple[str | None, str | None, str | None, str | None],
        fonte: str,
        momento: str,
        existente: bool,
    ) -> str:
        """Insere ou atualiza a linha de short interest."""
        dia = data_referencia.isoformat()
        if existente:
            connection.execute(  # type: ignore[attr-defined]
                "UPDATE short_interest SET acoes_alugadas = ?, isin = ?, "
                "empresa = ?, tipo = ?, mercado = ?, fonte = ?, atualizado_em = ? "
                "WHERE instrumento_id = ? AND data_referencia = ?",
                (saldo, *campos, fonte, momento, instrumento_id, dia),
            )
            return "updated"
        connection.execute(  # type: ignore[attr-defined]
            "INSERT INTO short_interest "
            "(instrumento_id, data_referencia, acoes_alugadas, isin, empresa, "
            "tipo, mercado, fonte, atualizado_em) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (instrumento_id, dia, saldo, *campos, fonte, momento),
        )
        return "inserted"

    def obter_registro(
        self: MarketShortInterestRepository, ticker: str, data_referencia: date
    ) -> ShortInterestRegistro | None:
        """Retorna o saldo exato do ticker na data."""
        with self._manager.connection() as conn:
            instrumento_id = _instrumento_por_alias_ativo(
                conn, TIPO_ALIAS_TICKER, ticker
            )
            if instrumento_id is None:
                return None
            linha = conn.execute(
                "SELECT acoes_alugadas, isin, empresa, tipo, mercado, fonte "
                "FROM short_interest WHERE instrumento_id = ? "
                "AND data_referencia = ?",
                (instrumento_id, data_referencia.isoformat()),
            ).fetchone()
        if linha is None:
            return None
        return _short_interest_de_linha(
            ticker, data_referencia, linha, instrumento_id
        )

    def obter_mapa(
        self: MarketShortInterestRepository, data_referencia: date
    ) -> dict[str, ShortInterestRegistro]:
        """Retorna todos os saldos persistidos da data por ticker."""
        with self._manager.connection() as conn:
            linhas = conn.execute(
                "SELECT a.valor, s.acoes_alugadas, s.isin, s.empresa, s.tipo, "
                "s.mercado, s.fonte, s.instrumento_id FROM short_interest s "
                "JOIN instrumento_alias a ON a.instrumento_id = s.instrumento_id "
                "AND a.tipo = ? AND a.vigente_ate IS NULL "
                "WHERE s.data_referencia = ?",
                (TIPO_ALIAS_TICKER, data_referencia.isoformat()),
            ).fetchall()
        return {
            str(linha[0]).upper(): _short_interest_de_linha(
                str(linha[0]), data_referencia, linha[1:], int(linha[7])
            )
            for linha in linhas
        }

    def datas_referencia_disponiveis(
        self: MarketShortInterestRepository,
    ) -> list[date]:
        """Lista datas de referência com saldos persistidos."""
        with self._manager.connection() as conn:
            linhas = conn.execute(
                "SELECT DISTINCT data_referencia FROM short_interest "
                "ORDER BY data_referencia"
            ).fetchall()
        return [date.fromisoformat(str(linha[0])) for linha in linhas]

    def datas_disponiveis(self: MarketShortInterestRepository) -> list[date]:
        """Retorna as datas de referência persistidas."""
        return self.datas_referencia_disponiveis()


def _enriquecimento_do_ticker(
    enriquecimento: Mapping[str, Mapping[str, object]] | None,
    ticker: str,
) -> Mapping[str, object] | None:
    """Busca o enriquecimento do ticker ignorando caixa."""
    if not enriquecimento:
        return None
    if ticker in enriquecimento:
        return enriquecimento[ticker]
    for chave, valor in enriquecimento.items():
        if str(chave).strip().upper() == ticker:
            return valor
    return None


def _short_interest_de_linha(
    ticker: str,
    data_referencia: date,
    linha: Sequence[object],
    instrumento_id: int,
) -> ShortInterestRegistro:
    """Mapeia linha de short interest para o modelo de domínio."""
    return ShortInterestRegistro(
        ticker=ticker.strip().upper(),
        data_referencia=data_referencia,
        acoes_alugadas=int(linha[0]),
        instrumento_id=instrumento_id,
        isin=str(linha[1]) if linha[1] is not None else None,
        empresa=str(linha[2]) if linha[2] is not None else None,
        tipo=str(linha[3]) if linha[3] is not None else None,
        mercado=str(linha[4]) if linha[4] is not None else None,
        fonte=str(linha[5]),
    )
