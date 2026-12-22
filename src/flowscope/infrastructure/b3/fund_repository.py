"""Repositório de identidade de fundos na B3 (RFC-008 §3)."""

import logging
from dataclasses import dataclass
from datetime import UTC, datetime

from flowscope.application.market_ports import (
    MarketIdentityPort,
    MarketSourceGate,
)
from flowscope.domain.b3 import B3Fund
from flowscope.domain.cvm import normalizar_cnpj
from flowscope.domain.market import DOMINIO_MERCADO, IdentidadeFundo
from flowscope.infrastructure.b3.fund_identity_store import (
    FundIdentityRecord,
    JsonFundIdentityStore,
)
from flowscope.infrastructure.b3.funds_client import (
    B3FundosClient,
    ResolucaoCandidato,
    _chave_cache,
)
from flowscope.infrastructure.b3.funds_client.constants import (
    _PREFIXO_IDENTIDADE_FRESCOR,
    TTL_RESOLUCAO_TICKER_DIAS,
)
from flowscope.infrastructure.cache import CacheManager

_DIGITOS_CNPJ = 14

logger = logging.getLogger("flowscope")


@dataclass(frozen=True)
class _ResolucaoCompativel:
    """Adapta clientes antigos, sem ``obter_candidato``, ao novo contrato."""

    candidato: dict | None
    completa: bool
    tipo_fund: str | None = None


class B3FundRepository:
    """Resolve tickers para a identidade normalizada do fundo na B3."""

    def __init__(
        self: "B3FundRepository",
        client: B3FundosClient | None = None,
        identity_store: JsonFundIdentityStore | None = None,
        *,
        identity_port: MarketIdentityPort | None = None,
        gate: MarketSourceGate | None = None,
        cache: CacheManager | None = None,
    ) -> None:
        """Inicializa o repositório com cliente, store e porta de identidade."""
        self._client = client or B3FundosClient()
        self._identity_store = identity_store
        self._identity_port = identity_port
        self._gate = gate
        self._cache = cache

    def _sqlite_ativo(self: "B3FundRepository") -> bool:
        """Indica se o domínio de mercado está em SQLite."""
        return (
            self._identity_port is not None
            and self._gate is not None
            and self._gate.active_source(DOMINIO_MERCADO) == "sqlite"
        )

    def tipo_fundo(self: "B3FundRepository", ticker: str) -> str | None:
        """Retorna o tipo de fundo do ticker na B3, ou ``None`` sem dados."""
        return self._client.tipo_fundo(ticker)

    def obter_tipo_fundo(self: "B3FundRepository", ticker: str) -> str | None:
        """Retorna o tipo persistido da identidade, consultando a B3 se preciso."""
        if self._sqlite_ativo():
            identidade = self._identity_port.obter_identidade_fundo(ticker)
            if identidade is not None and identidade.type_fund:
                return identidade.type_fund
            return self.tipo_fundo(ticker)
        if self._identity_store is not None:
            registro = self._identity_store.obter(ticker)
            if registro is not None and registro.type_fund:
                return registro.type_fund
        return self.tipo_fundo(ticker)

    def find_by_ticker(self: "B3FundRepository", ticker: str) -> B3Fund | None:
        """Retorna a identidade do fundo do ticker, ou ``None`` sem dados.

        Uma listagem completa prevalece sobre a identidade persistida: se o
        ticker não estiver nela, retorna ``None``. Em falha ou listagem
        incompleta, recorre ao registro persistido, quando existir.
        """
        chave = ticker.strip().upper()
        if self._sqlite_ativo():
            return self._find_by_ticker_sqlite(chave)
        try:
            resolucao = self._resolver(chave)
        except Exception:  # resolução tolerante
            return self._identidade_persistida(chave)
        fundo = self._fundo_de_resolucao(chave, resolucao)
        if fundo is not None:
            self._persistir(fundo, resolucao.tipo_fund)
            return fundo
        if resolucao.completa:
            return None
        return self._identidade_persistida(chave)

    def _find_by_ticker_sqlite(
        self: "B3FundRepository", chave: str
    ) -> B3Fund | None:
        """Resolve usando o registro de instrumentos e metadados de frescor."""
        identidade = self._identity_port.obter_identidade_fundo(chave)
        if identidade is not None and self._fresco(chave):
            return _fundo_de_identidade(identidade)
        try:
            resolucao = self._resolver(chave)
        except Exception:  # fallback para identidade persistida
            return _fundo_de_identidade(identidade) if identidade else None
        fundo = self._fundo_de_resolucao(chave, resolucao)
        if fundo is not None:
            self._persistir_sqlite(fundo, resolucao.tipo_fund, chave)
            return fundo
        if resolucao.completa:
            return None
        return _fundo_de_identidade(identidade) if identidade else None

    def _fresco(self: "B3FundRepository", ticker: str) -> bool:
        """Verifica o TTL do metadado de frescor da identidade do ticker."""
        if self._cache is None:
            return False
        meta = self._cache.read_meta(
            _chave_cache(_PREFIXO_IDENTIDADE_FRESCOR, ticker)
        )
        if not isinstance(meta, dict):
            return False
        bruto = meta.get("cached_at")
        if not isinstance(bruto, str):
            return False
        try:
            momento = datetime.fromisoformat(bruto)
        except ValueError:
            return False
        if momento.tzinfo is None:
            momento = momento.replace(tzinfo=UTC)
        return (
            datetime.now(UTC) - momento
        ).days < TTL_RESOLUCAO_TICKER_DIAS

    def _persistir_sqlite(
        self: "B3FundRepository",
        fundo: B3Fund,
        type_fund: str | None,
        chave: str,
    ) -> None:
        """Grava a identidade no registro de instrumentos e metadados."""
        cnpj = normalizar_cnpj(fundo.trading_name)
        cnpj_valido = cnpj if len(cnpj) == _DIGITOS_CNPJ else None
        agora = datetime.now(UTC).isoformat()
        self._identity_port.salvar_identidade_fundo(
            fundo.ticker,
            id_fnet=fundo.fnet_id,
            primary_id=fundo.primary_id,
            name=fundo.name,
            trading_name=fundo.trading_name,
            cnpj=cnpj_valido,
            type_fund=type_fund,
            fonte="B3",
            observado_em=agora,
        )
        if self._cache is not None:
            self._cache.write_meta(
                _chave_cache(_PREFIXO_IDENTIDADE_FRESCOR, chave),
                {"cached_at": agora, "ticker": chave},
            )

    def resolver_code_cvm(
        self: "B3FundRepository", ticker: str
    ) -> str | None:
        """Resolve o ``codeCVM`` do ticker pelo cliente B3, de forma tolerante."""
        obter = getattr(self._client, "resolver_code_cvm", None)
        if not callable(obter):
            return None
        try:
            return obter(ticker.strip().upper())
        except Exception:  # resolução tolerante
            logger.warning(
                "Falha ao resolver codeCVM de %s", ticker, exc_info=True
            )
            return None

    def obter_nome_negociacao(
        self: "B3FundRepository", ticker: str
    ) -> str | None:
        """Retorna o nome de exibição da empresa listada (ação/BDR), ou ``None``.

        Usa a identidade B3 já consultada (``GetInitialCompanies``) sem nova
        fonte de dados.
        """
        return self._client.obter_nome_negociacao(ticker)

    def obter_empresa_listada(
        self: "B3FundRepository", ticker: str
    ) -> dict[str, object] | None:
        """Retorna a identidade de empresa listada (inclui ``typeBDR``/CNPJ)."""
        obter = getattr(self._client, "obter_empresa_listada", None)
        if not callable(obter):
            return None
        try:
            dados = obter(ticker.strip().upper())
        except Exception:  # resolução tolerante
            logger.warning(
                "Falha ao obter empresa listada de %s", ticker, exc_info=True
            )
            return None
        return dados if isinstance(dados, dict) else None

    def obter_type_bdr(
        self: "B3FundRepository", ticker: str
    ) -> str | None:
        """Retorna o ``typeBDR`` da B3 para o ticker, ou ``None``."""
        dados = self.obter_empresa_listada(ticker)
        if not dados:
            return None
        valor = dados.get("typeBDR")
        return str(valor) if valor else None

    def obter_cnpj_listada(
        self: "B3FundRepository", ticker: str
    ) -> str | None:
        """Retorna o CNPJ normalizado da empresa listada, ou ``None``."""
        dados = self.obter_empresa_listada(ticker)
        if not dados:
            return None
        raw = dados.get("cnpj")
        if not raw:
            return None
        cnpj = normalizar_cnpj(str(raw))
        return cnpj if len(cnpj) == _DIGITOS_CNPJ else None

    def _resolver(
        self: "B3FundRepository", ticker: str
    ) -> ResolucaoCandidato | _ResolucaoCompativel:
        """Resolve o candidato usando o novo contrato ou um cliente legado."""
        obter = getattr(self._client, "obter_candidato", None)
        if callable(obter):
            return obter(ticker)
        candidato = self._client.selecionar_candidato(ticker)
        return _ResolucaoCompativel(candidato, bool(candidato))

    def _fundo_de_resolucao(
        self: "B3FundRepository",
        ticker: str,
        resolucao: ResolucaoCandidato | _ResolucaoCompativel,
    ) -> B3Fund | None:
        """Monta o ``B3Fund`` a partir do candidato selecionado."""
        candidato = resolucao.candidato
        if not candidato or not candidato.get("id"):
            return None
        id_main = candidato.get("idMain")
        return B3Fund(
            ticker=ticker,
            fnet_id=str(candidato["id"]),
            primary_id=str(id_main) if id_main is not None else None,
            name=str(candidato.get("fundName") or ""),
            trading_name=candidato.get("tradingName"),
        )

    def _persistir(
        self: "B3FundRepository", fundo: B3Fund, type_fund: str | None
    ) -> None:
        """Grava a identidade resolvida no store persistente, se configurado."""
        if self._identity_store is None:
            return
        cnpj = normalizar_cnpj(fundo.trading_name)
        self._identity_store.salvar(
            fundo.ticker,
            id_fnet=fundo.fnet_id,
            primary_id=fundo.primary_id,
            name=fundo.name,
            trading_name=fundo.trading_name,
            cnpj=cnpj if len(cnpj) == _DIGITOS_CNPJ else None,
            type_fund=type_fund,
        )

    def _identidade_persistida(
        self: "B3FundRepository", ticker: str
    ) -> B3Fund | None:
        """Reconstrói o ``B3Fund`` a partir do registro persistido do ticker."""
        if self._identity_store is None:
            return None
        registro = self._identity_store.obter(ticker)
        if registro is None:
            return None
        return _fundo_do_registro(registro)


def _fundo_de_identidade(identidade: IdentidadeFundo) -> B3Fund:
    """Reconstrói ``B3Fund`` a partir da identidade persistida em SQLite."""
    return B3Fund(
        ticker=identidade.ticker,
        fnet_id=identidade.id_fnet,
        primary_id=identidade.primary_id,
        name=identidade.name,
        trading_name=identidade.cnpj or identidade.trading_name,
    )


def _fundo_do_registro(registro: FundIdentityRecord) -> B3Fund:
    """Reconstrói a identidade normalizada a partir do registro persistido."""
    return B3Fund(
        ticker=registro.ticker,
        fnet_id=registro.id_fnet,
        primary_id=registro.primary_id,
        name=registro.name,
        trading_name=registro.cnpj or registro.trading_name,
    )
