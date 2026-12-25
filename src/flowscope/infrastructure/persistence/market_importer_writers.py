"""Escritores de domínio dos importadores legados de mercado."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date

from flowscope.domain.market import (
    TIPO_ALIAS_CODE_CVM,
    TIPO_ALIAS_ISIN,
    TIPO_ALIAS_TIPO_BDR,
)
from flowscope.infrastructure.persistence.import_framework import ImportRecord
from flowscope.infrastructure.persistence.market_repositories import MarketRepository
from flowscope.infrastructure.persistence.market_repository_common import (
    _atualizar_atributos,
    _garantir_instrumento,
    _instrumento_por_alias_ativo,
    _salvar_alias,
)
from flowscope.infrastructure.persistence.paths import DataPaths


class _WriterBase:
    """Escritor base orientado ao domínio com a conexão do lote."""

    def __init__(self: _WriterBase, repo: MarketRepository, paths: DataPaths) -> None:
        """Recebe repositório e caminhos lógicos."""
        self._repo = repo
        self._paths = paths


class _FundIdentityWriter(_WriterBase):
    """Grava identidades do store legado ``fund_identity``."""

    def upsert(self: _FundIdentityWriter, connection: object, record: ImportRecord) -> str:
        """Grava identidade preservando campos ausentes como nulos."""
        dados = record.payload
        ticker = str(dados["ticker"])
        existente = self._repo.resolver_em(
            connection, "ticker", ticker
        )
        self._repo.salvar_identidade(
            connection,
            ticker,
            id_fnet=str(dados["id_fnet"]),
            primary_id=_texto(dados.get("primary_id")),
            name=str(dados.get("name") or ""),
            trading_name=_texto(dados.get("trading_name")),
            cnpj=_texto(dados.get("cnpj")),
            type_fund=_texto(dados.get("type_fund")),
            fonte="fund_identity",
            observado_em=str(dados["observado_em"]),
        )
        return "updated" if existente is not None else "inserted"


class _IdentityAliasesWriter(_WriterBase):
    """Grava identidades parciais (resolução, classes, codeCVM) como aliases."""

    def upsert(self: _IdentityAliasesWriter, connection: object, record: ImportRecord) -> str:
        """Grava aliases/atributos sem inventar ticker ausente."""
        dados = record.payload
        ticker = str(dados.get("ticker") or "")
        aliases = _aliases_do_payload(dados)
        existente = _identidade_existente(connection, ticker, aliases)
        instrumento_id = (
            existente
            if existente is not None
            else _garantir_instrumento(
                connection,
                ticker=ticker or None,
                fonte=str(dados.get("fonte") or "legado"),
                observado_em=str(dados["observado_em"]),
            )
        )
        _atualizar_atributos(
            connection,
            instrumento_id,
            categoria=(
                _texto(dados.get("categoria"))
                or _texto(dados.get("type_fund"))
            ),
            mercado=_texto(dados.get("mercado")),
            agora=str(dados["observado_em"]),
        )
        for tipo, valor in aliases:
            _salvar_alias(
                connection,
                instrumento_id,
                tipo=tipo,
                valor=valor,
                fonte=str(dados.get("fonte") or "legado"),
                observado_em=str(dados["observado_em"]),
            )
        return "updated" if existente is not None else "inserted"


def _identidade_existente(
    connection: object, ticker: str, aliases: Sequence[tuple[str, str]]
) -> int | None:
    """Retorna instrumento já existente para o ticker/aliases informados."""
    if ticker:
        existente = _instrumento_por_alias_ativo(connection, "ticker", ticker)
        if existente is not None:
            return existente
    for tipo, valor in aliases:
        existente = _instrumento_por_alias_ativo(connection, tipo, valor)
        if existente is not None:
            return existente
    return None


def _aliases_do_payload(dados: Mapping[str, object]) -> list[tuple[str, str]]:
    """Extrai pares tipo/valor de aliases preenchidos do payload."""
    mapa = (
        ("id_fnet", _texto(dados.get("id_fnet"))),
        ("id_fnet_principal", _texto(dados.get("primary_id"))),
        ("cnpj", _texto(dados.get("cnpj"))),
        ("nome_exibicao", _texto(dados.get("name"))),
        ("nome_negociacao", _texto(dados.get("trading_name"))),
        (TIPO_ALIAS_CODE_CVM, _texto(dados.get("code_cvm"))),
        (TIPO_ALIAS_ISIN, _texto(dados.get("isin"))),
        (TIPO_ALIAS_TIPO_BDR, _texto(dados.get("tipo_bdr"))),
    )
    return [(tipo, valor) for tipo, valor in mapa if valor]


class _PortfolioWriter(_WriterBase):
    """Grava snapshots de carteira legados (sem data de referência)."""

    def upsert(self: _PortfolioWriter, connection: object, record: ImportRecord) -> str:
        """Grava snapshot apenas quando a composição é nova."""
        dados = record.payload
        _, criado = self._repo._salvar_snapshot_carteira_em(
            connection,
            indice=str(dados["indice"]),
            itens=dados["itens"],
            observado_em=str(dados["observado_em"]),
            data_referencia=None,
            fonte=str(dados.get("fonte") or "portfolio"),
        )
        return "inserted" if criado else "updated"


class _ListingWriter(_WriterBase):
    """Grava snapshots de listagem de fundos legados."""

    def upsert(self: _ListingWriter, connection: object, record: ImportRecord) -> str:
        """Grava snapshot com completude preservada."""
        dados = record.payload
        _, criado = self._repo._salvar_listagem_em(
            connection,
            tipo_fundo=str(dados["tipo_fundo"]),
            itens=dados["itens"],
            completa=bool(dados["completa"]),
            total_records=int(dados["total_records"]),
            observado_em=str(dados["observado_em"]),
            fonte=str(dados.get("fonte") or "listagem_fundos"),
        )
        return "inserted" if criado else "updated"


class _IndexHistoryWriter(_WriterBase):
    """Grava séries históricas de índice legadas."""

    def upsert(self: _IndexHistoryWriter, connection: object, record: ImportRecord) -> str:
        """Grava fechamentos por (índice, data) sem duplicar."""
        dados = record.payload
        contagem = self._repo.salvar_fechamentos_em(
            connection,
            str(dados["indice"]),
            dados["closes"],
            ano_atual=date.today().year,
        )
        return _desfecho_contagem(contagem)


class _ShortInterestWriter(_WriterBase):
    """Grava mapas legados de short interest sem campos enriquecidos."""

    def upsert(self: _ShortInterestWriter, connection: object, record: ImportRecord) -> str:
        """Grava saldos inteiros; campos enriquecidos ficam nulos."""
        dados = record.payload
        contagem = self._repo.salvar_saldos_em(
            connection,
            dados["data_referencia"],
            dados["saldos"],
            enriquecimento=None,
            fonte="B3",
            observado_em=str(dados["observado_em"]),
        )
        return _desfecho_contagem(contagem)


class _QuotesCsvWriter(_WriterBase):
    """Grava CSV consolidado normalizado e sua proveniência."""

    def upsert(self: _QuotesCsvWriter, connection: object, record: ImportRecord) -> str:
        """Registra arquivo/hash e cotações CASH em uma transação."""
        dados = record.payload
        arquivo, arquivo_criado = self._repo.salvar_arquivo_em(
            connection,
            data_pregao=dados["data_pregao"],
            caminho_relativo=str(dados["caminho_relativo"]),
            hash_sha256=str(dados["hash_sha256"]),
            processado_em=str(dados["observado_em"]),
        )
        contagem = {"inserted": 0, "updated": 0, "ignored": 0}
        for trade in dados["trades"]:
            resultado = self._repo.salvar_cotacao_em(
                connection,
                trade,
                arquivo_id=arquivo.id,
                fonte="B3",
                observado_em=str(dados["observado_em"]),
            )
            contagem[resultado] += 1
        if arquivo_criado or contagem["inserted"]:
            return "inserted"
        if contagem["updated"]:
            return "updated"
        return "ignored"



def _identidade_existente(
    connection: object, ticker: str, aliases: Sequence[tuple[str, str]]
) -> int | None:
    """Retorna instrumento já existente para o ticker/aliases informados."""
    if ticker:
        existente = _instrumento_por_alias_ativo(connection, "ticker", ticker)
        if existente is not None:
            return existente
    for tipo, valor in aliases:
        existente = _instrumento_por_alias_ativo(connection, tipo, valor)
        if existente is not None:
            return existente
    return None


def _aliases_do_payload(dados: Mapping[str, object]) -> list[tuple[str, str]]:
    """Extrai pares tipo/valor de aliases preenchidos do payload."""
    mapa = (
        ("id_fnet", _texto(dados.get("id_fnet"))),
        ("id_fnet_principal", _texto(dados.get("primary_id"))),
        ("cnpj", _texto(dados.get("cnpj"))),
        ("nome_exibicao", _texto(dados.get("name"))),
        ("nome_negociacao", _texto(dados.get("trading_name"))),
        (TIPO_ALIAS_CODE_CVM, _texto(dados.get("code_cvm"))),
        (TIPO_ALIAS_ISIN, _texto(dados.get("isin"))),
        (TIPO_ALIAS_TIPO_BDR, _texto(dados.get("tipo_bdr"))),
    )
    return [(tipo, valor) for tipo, valor in mapa if valor]



def _desfecho_contagem(contagem: Mapping[str, int]) -> str:
    """Traduz contadores do repositório em desfecho do framework."""
    if contagem.get("inserted"):
        return "inserted"
    if contagem.get("updated"):
        return "updated"
    return "ignored"


def _texto(valor: object) -> str | None:
    """Retorna valor opcional em texto não vazio."""
    if valor is None:
        return None
    texto = str(valor).strip()
    return texto or None


