"""Operações SQLite pós-cutover da listagem e resolução de fundos."""

from __future__ import annotations

import logging
from datetime import UTC, datetime

import requests

from flowscope.infrastructure.b3.funds_client.constants import (
    TTL_FUNDOS_DIAS,
    TTL_IDENTIDADE_DIAS,
    TTL_RESOLUCAO_TICKER_DIAS,
)
from flowscope.infrastructure.b3.funds_client.fundos_helpers import (
    _candidato_de_identidade,
    _cnpj_valido,
    _fund_root,
    _listagem_de_snapshot,
    _selecionar_fund,
)
from flowscope.infrastructure.b3.funds_client.fundos_types import (
    ListagemFundos,
    ResolucaoCandidato,
)

logger = logging.getLogger(__name__)


def _snapshot_listagem_fresco(snapshot: object, ttl_dias: int) -> bool:
    """Verifica o TTL do instante observado do snapshot de listagem."""
    try:
        momento = datetime.fromisoformat(str(snapshot.observado_em))
    except ValueError:
        return False
    if momento.tzinfo is None:
        momento = momento.replace(tzinfo=UTC)
    return (datetime.now(UTC) - momento).days < ttl_dias


class FundosSqliteMixin:
    """Métodos SQLite pós-cutover de listagem/resolução de fundos."""

    def _obter_listagem_sqlite(
        self: FundosSqliteMixin, type_fund: str
    ) -> ListagemFundos:
        """Pós-cutover: lê snapshot e mantém apenas frescor no cache."""
        key = self._chave_cache("fundos_listados", type_fund)
        vigente = self._index_port.obter_listagem_vigente(type_fund)
        if vigente is not None and (
            self._frescor_valido(key, TTL_FUNDOS_DIAS)
            or (
                self._cache.read_meta(key) is None
                and _snapshot_listagem_fresco(vigente, TTL_FUNDOS_DIAS)
            )
        ):
            return _listagem_de_snapshot(vigente)
        try:
            listagem = self._coletar_fundos(type_fund)
        except requests.RequestException:
            logger.warning("Falha ao listar fundos da B3", exc_info=True)
            return (
                _listagem_de_snapshot(vigente)
                if vigente is not None
                else ListagemFundos()
            )
        if not listagem.completa:
            logger.warning(
                "Listagem de fundos %s incompleta: %d de %d registro(s)",
                type_fund,
                len(listagem.fundos),
                listagem.total_records,
            )
            return listagem
        agora = datetime.now(UTC).isoformat()
        self._index_port.salvar_listagem_fundos(
            type_fund,
            listagem.fundos,
            completa=True,
            total_records=listagem.total_records,
            observado_em=agora,
            fonte="B3",
        )
        self._cache.write_meta(
            key, {"cached_at": agora, "tipo_fundo": type_fund}
        )
        return listagem

    def _candidatos_sqlite(
        self: FundosSqliteMixin,
        ticker: str,
        tipo: str | None,
        id_primario: str,
        chave: str,
    ) -> tuple[list[dict], bool]:
        """Pós-cutover: persiste identidade e serve apenas metadado de frescor."""
        identidade = self._identity_port.obter_identidade_fundo(ticker)
        if identidade is not None and self._frescor_valido(
            chave, TTL_IDENTIDADE_DIAS
        ):
            return [_candidato_de_identidade(identidade)], True
        try:
            dados = self._get_json(
                "GetListClassFund",
                {
                    "language": "pt-br",
                    "idFNET": id_primario,
                    "idCEM": _fund_root(ticker),
                    "typeFund": tipo,
                },
            )
        except requests.RequestException as e:
            logger.warning("Falha ao listar candidatos de %s: %s", ticker, e)
            return [], False
        candidatos = (
            [item for item in dados if isinstance(item, dict)]
            if isinstance(dados, list)
            else []
        )
        if not candidatos:
            return [], False
        self._persistir_candidato_sqlite(ticker, tipo, candidatos, chave)
        return candidatos, True

    def _persistir_candidato_sqlite(
        self: FundosSqliteMixin,
        ticker: str,
        tipo: str | None,
        candidatos: list[dict],
        chave: str,
    ) -> None:
        """Grava o candidato selecionado no registro de instrumentos."""
        selecionado = _selecionar_fund(candidatos)
        if selecionado is None or not selecionado.get("id"):
            return
        agora = datetime.now(UTC).isoformat()
        trading_name = selecionado.get("tradingName")
        cnpj = _cnpj_valido(trading_name)
        self._identity_port.salvar_identidade_fundo(
            ticker,
            id_fnet=str(selecionado["id"]),
            primary_id=(
                str(selecionado["idMain"])
                if selecionado.get("idMain") is not None
                else None
            ),
            name=str(selecionado.get("fundName") or ""),
            trading_name=(
                str(trading_name) if trading_name is not None else None
            ),
            cnpj=cnpj,
            type_fund=tipo,
            fonte="B3",
            observado_em=agora,
        )
        self._cache.write_meta(chave, {"cached_at": agora})

    def _obter_candidato_sqlite(
        self: FundosSqliteMixin, ticker: str
    ) -> ResolucaoCandidato:
        """Pós-cutover: usa identidade persistida e metadado versionado."""
        chave = self._chave_cache("fund_resolution", ticker.upper())
        identidade = self._identity_port.obter_identidade_fundo(ticker)
        if identidade is not None and self._frescor_valido(
            chave, TTL_RESOLUCAO_TICKER_DIAS
        ):
            return ResolucaoCandidato(
                _candidato_de_identidade(identidade),
                True,
                identidade.type_fund,
            )
        resultado = self._obter_candidato_da_b3(ticker, None)
        if resultado.candidato is not None:
            self._cache.write_meta(
                chave,
                {
                    "cached_at": datetime.now(UTC).isoformat(),
                    "ticker": ticker.upper(),
                },
            )
        return resultado
