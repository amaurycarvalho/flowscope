"""Repositório SQLite de identidade de instrumentos e aliases."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from flowscope.domain.market import (
    TIPO_ALIAS_CNPJ,
    TIPO_ALIAS_ID_FNET,
    TIPO_ALIAS_ID_FNET_PRINCIPAL,
    TIPO_ALIAS_NOME_EXIBICAO,
    TIPO_ALIAS_NOME_NEGOCIACAO,
    TIPO_ALIAS_TICKER,
    TIPO_ALIAS_TIPO_FUNDO,
    AliasInstrumento,
    IdentidadeFundo,
    Instrumento,
)
from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.market_repository_common import (
    _agora,
    _atualizar_atributos,
    _garantir_instrumento,
    _instrumento_por_alias_ativo,
    _registrar_ticker,
    _resolver_ou_criar_identidade,
    _salvar_alias,
)


class MarketIdentityRepository:
    """Implementação SQLite da porta de identidade/aliases."""

    def __init__(self: MarketIdentityRepository, manager: DatabaseManager) -> None:
        """Recebe o gerenciador central de conexões."""
        self._manager = manager

    def resolver_instrumento(self: MarketIdentityRepository, tipo: str, valor: str) -> int | None:
        """Resolve o instrumento pelo alias ativo."""
        with self._manager.connection() as conn:
            return _instrumento_por_alias_ativo(conn, tipo, valor)

    def resolver_em(
        self: MarketIdentityRepository, connection: object, tipo: str, valor: str
    ) -> int | None:
        """Variante transacional de resolução por alias."""
        return _instrumento_por_alias_ativo(connection, tipo, valor)

    def obter_aliases(self: MarketIdentityRepository, ticker: str) -> tuple[AliasInstrumento, ...]:
        """Retorna aliases (inclusive históricos) do instrumento do ticker."""
        with self._manager.connection() as conn:
            instrumento_id = _instrumento_por_alias_ativo(
                conn, TIPO_ALIAS_TICKER, ticker
            )
            if instrumento_id is None:
                return ()
            linhas = conn.execute(
                "SELECT instrumento_id, tipo, valor, fonte, observado_em, "
                "vigente_desde, vigente_ate FROM instrumento_alias "
                "WHERE instrumento_id = ? ORDER BY id",
                (instrumento_id,),
            ).fetchall()
        return tuple(_alias_de_linha(linha) for linha in linhas)

    def obter_instrumento(self: MarketIdentityRepository, ticker: str) -> Instrumento | None:
        """Retorna o registro do instrumento associado ao ticker."""
        with self._manager.connection() as conn:
            instrumento_id = _instrumento_por_alias_ativo(
                conn, TIPO_ALIAS_TICKER, ticker
            )
            if instrumento_id is None:
                return None
            linha = conn.execute(
                "SELECT id, categoria, mercado, criado_em, atualizado_em "
                "FROM instrumento WHERE id = ?",
                (instrumento_id,),
            ).fetchone()
        if linha is None:
            return None
        return Instrumento(
            id=int(linha[0]),
            categoria=linha[1],
            mercado=linha[2],
            criado_em=str(linha[3]),
            atualizado_em=str(linha[4]),
        )

    def obter_identidade_fundo(self: MarketIdentityRepository, ticker: str) -> IdentidadeFundo | None:
        """Reconstrói a identidade persistida a partir dos aliases ativos."""
        with self._manager.connection() as conn:
            instrumento_id = _instrumento_por_alias_ativo(
                conn, TIPO_ALIAS_TICKER, ticker
            )
            if instrumento_id is None:
                return None
            aliases = self._aliases_ativos(conn, instrumento_id)
            linha = conn.execute(
                "SELECT categoria, atualizado_em FROM instrumento WHERE id = ?",
                (instrumento_id,),
            ).fetchone()
        return _identidade_de_aliases(
            ticker=ticker,
            aliases=aliases,
            updated_at=str(linha[1]) if linha is not None else "",
            categoria=str(linha[0]) if linha is not None and linha[0] else None,
        )

    def salvar_identidade(
        self: MarketIdentityRepository, connection: object, ticker: str, **dados: object
    ) -> int:
        """Variante transacional de :meth:`salvar_identidade_fundo`."""
        return self._salvar_identidade_em(connection, ticker, **dados)

    def salvar_identidade_fundo(
        self: MarketIdentityRepository,
        ticker: str,
        *,
        id_fnet: str,
        primary_id: str | None = None,
        name: str = "",
        trading_name: str | None = None,
        cnpj: str | None = None,
        type_fund: str | None = None,
        fonte: str = "B3",
        observado_em: str | None = None,
        categoria: str | None = None,
        mercado: str | None = None,
    ) -> int:
        """Grava/atualiza a identidade do fundo e seus aliases."""
        with self._manager.write_transaction() as conn:
            return self._salvar_identidade_em(
                conn,
                ticker,
                id_fnet=id_fnet,
                primary_id=primary_id,
                name=name,
                trading_name=trading_name,
                cnpj=cnpj,
                type_fund=type_fund,
                fonte=fonte,
                observado_em=observado_em,
                categoria=categoria,
                mercado=mercado,
            )

    def _salvar_identidade_em(
        self: MarketIdentityRepository,
        connection: object,
        ticker: str,
        *,
        id_fnet: str,
        primary_id: str | None = None,
        name: str = "",
        trading_name: str | None = None,
        cnpj: str | None = None,
        type_fund: str | None = None,
        fonte: str = "B3",
        observado_em: str | None = None,
        categoria: str | None = None,
        mercado: str | None = None,
    ) -> int:
        """Implementação transacional do salvamento de identidade."""
        agora = observado_em or _agora()
        instrumento_id = _resolver_ou_criar_identidade(
            connection,
            ticker,
            id_fnet=id_fnet,
            cnpj=cnpj,
            fonte=fonte,
            observado_em=agora,
        )
        _atualizar_atributos(
            connection,
            instrumento_id,
            categoria=categoria or type_fund,
            mercado=mercado,
            agora=agora,
        )
        _registrar_ticker(
            connection, instrumento_id, ticker, fonte=fonte, observado_em=agora
        )
        self._gravar_aliases_identidade(
            connection,
            instrumento_id,
            id_fnet=id_fnet,
            primary_id=primary_id,
            name=name,
            trading_name=trading_name,
            cnpj=cnpj,
            type_fund=type_fund,
            fonte=fonte,
            agora=agora,
        )
        return instrumento_id

    def _gravar_aliases_identidade(
        self: MarketIdentityRepository,
        connection: object,
        instrumento_id: int,
        *,
        id_fnet: str,
        primary_id: str | None,
        name: str,
        trading_name: str | None,
        cnpj: str | None,
        type_fund: str | None,
        fonte: str,
        agora: str,
    ) -> None:
        """Grava os aliases de identidade preenchidos."""
        itens = (
            (TIPO_ALIAS_ID_FNET, str(id_fnet)),
            (TIPO_ALIAS_ID_FNET_PRINCIPAL, primary_id),
            (TIPO_ALIAS_CNPJ, cnpj),
            (TIPO_ALIAS_NOME_EXIBICAO, name or None),
            (TIPO_ALIAS_NOME_NEGOCIACAO, trading_name),
        )
        for tipo, valor in itens:
            if valor is None or not str(valor).strip():
                continue
            _salvar_alias(
                connection,
                instrumento_id,
                tipo=tipo,
                valor=str(valor),
                fonte=fonte,
                observado_em=agora,
            )

    def salvar_aliases(
        self: MarketIdentityRepository,
        ticker: str,
        aliases: Mapping[str, str],
        *,
        fonte: str = "B3",
        observado_em: str | None = None,
        categoria: str | None = None,
        mercado: str | None = None,
    ) -> int:
        """Grava aliases adicionais do instrumento do ticker."""
        with self._manager.write_transaction() as conn:
            return self.salvar_aliases_em(
                conn,
                ticker,
                aliases,
                fonte=fonte,
                observado_em=observado_em,
                categoria=categoria,
                mercado=mercado,
            )

    def salvar_aliases_em(
        self: MarketIdentityRepository,
        connection: object,
        ticker: str,
        aliases: Mapping[str, str],
        *,
        fonte: str = "B3",
        observado_em: str | None = None,
        categoria: str | None = None,
        mercado: str | None = None,
    ) -> int:
        """Variante transacional de gravação de aliases adicionais."""
        agora = observado_em or _agora()
        instrumento_id = _garantir_instrumento(
            connection,
            ticker=ticker,
            categoria=categoria,
            mercado=mercado,
            fonte=fonte,
            observado_em=agora,
        )
        for tipo, valor in aliases.items():
            if valor is None or not str(valor).strip():
                continue
            _salvar_alias(
                connection,
                instrumento_id,
                tipo=tipo,
                valor=str(valor),
                fonte=fonte,
                observado_em=agora,
            )
        return instrumento_id

    def _aliases_ativos(
        self: MarketIdentityRepository, connection: object, instrumento_id: int
    ) -> dict[str, str]:
        """Retorna o mapa tipo→valor dos aliases ativos do instrumento."""
        linhas = connection.execute(  # type: ignore[attr-defined]
            "SELECT tipo, valor FROM instrumento_alias "
            "WHERE instrumento_id = ? AND vigente_ate IS NULL ORDER BY id",
            (instrumento_id,),
        ).fetchall()
        resultado: dict[str, str] = {}
        for linha in linhas:
            resultado.setdefault(str(linha[0]), str(linha[1]))
        return resultado


def _alias_de_linha(linha: Sequence[object]) -> AliasInstrumento:
    """Mapeia linha de alias para o modelo de domínio."""
    return AliasInstrumento(
        instrumento_id=int(linha[0]),
        tipo=str(linha[1]),
        valor=str(linha[2]),
        fonte=str(linha[3]),
        observado_em=str(linha[4]),
        vigente_desde=str(linha[5]) if linha[5] is not None else None,
        vigente_ate=str(linha[6]) if linha[6] is not None else None,
    )


def _identidade_de_aliases(
    *,
    ticker: str,
    aliases: Mapping[str, str],
    updated_at: str,
    categoria: str | None = None,
) -> IdentidadeFundo | None:
    """Monta a identidade a partir do mapa de aliases ativos."""
    id_fnet = aliases.get(TIPO_ALIAS_ID_FNET)
    if not id_fnet:
        return None
    return IdentidadeFundo(
        ticker=ticker.strip().upper(),
        id_fnet=id_fnet,
        primary_id=aliases.get(TIPO_ALIAS_ID_FNET_PRINCIPAL),
        name=aliases.get(TIPO_ALIAS_NOME_EXIBICAO) or "",
        trading_name=aliases.get(TIPO_ALIAS_NOME_NEGOCIACAO),
        cnpj=aliases.get(TIPO_ALIAS_CNPJ),
        type_fund=aliases.get(TIPO_ALIAS_TIPO_FUNDO) or categoria,
        updated_at=updated_at,
    )
