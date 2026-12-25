"""Mixin de leitura/fallback do histórico no caso de uso fundamentalista."""

from __future__ import annotations

import logging
from datetime import date

from flowscope.application.fundamental_aquisicao import DesfechoAquisicao
from flowscope.application.fundamental_cache_policy import (
    AcaoCacheFundamental,
    DecisaoCacheFundamental,
    DesfechoFundamental,
    EstadoCacheObservacao,
    decidir_cache_fundamental,
    hoje_local,
)
from flowscope.application.fundamental_ports import (
    SCHEMA_VERSION_FUNDAMENTOS,
    ObservacaoArmazenada,
    observacao_completa,
)
from flowscope.domain.fii import AnaliseFundamental

logger = logging.getLogger("flowscope")


class FundamentalHistoryCacheMixin:
    """Aplica a política pura de cache ao read-through do histórico."""

    def _analisar_ou_cache(
        self: FundamentalHistoryCacheMixin,
        ticker: str,
        reference_date: date,
        force_refresh: bool,
        *,
        tickers: list[str] | None = None,
    ) -> tuple[AnaliseFundamental, bool]:
        """Serve a observação aplicável ou analisa, registrando no histórico.

        A decisão segue a política pura de cache: data passada com cache válido
        é servida sem rede; hoje exige idade dentro do TTL de 24h; falha total
        de conexão pode exibir cache defasado com aviso ou sugerir data válida.
        """
        self._desfecho_ticker = DesfechoFundamental()
        agora = self._now()
        hoje = hoje_local(agora)
        estado, armazenada = self._observacao_para_decisao(
            ticker, reference_date
        )
        decisao = decidir_cache_fundamental(
            data_pedida=reference_date,
            hoje=hoje,
            agora=agora,
            observacao=estado,
            force_refresh=force_refresh,
        )
        if (
            decisao.acao is AcaoCacheFundamental.SERVIR_CACHE
            and armazenada is not None
        ):
            return self._com_guidance(armazenada.analise), True
        try:
            resultado, de_cache = self._analisar_ticker(
                ticker, reference_date
            )
        except Exception:
            recuperada = self._observacao_para_fallback(armazenada)
            if recuperada is not None:
                return self._com_guidance(recuperada), True
            raise
        aquisicao = self._ultimo_desfecho_aquisicao
        datas_validas = self._datas_validas_se_preciso(
            aquisicao,
            reference_date,
            hoje,
            estado,
            tickers or [ticker],
        )
        decisao = decidir_cache_fundamental(
            data_pedida=reference_date,
            hoje=hoje,
            agora=agora,
            observacao=estado,
            aquisicao=aquisicao,
            datas_validas=datas_validas,
            force_refresh=force_refresh,
        )
        return self._aplicar_decisao_aquisicao(
            resultado=resultado,
            de_cache=de_cache,
            decisao=decisao,
            armazenada=armazenada,
            ticker=ticker,
            reference_date=reference_date,
            force_refresh=force_refresh,
            aquisicao=aquisicao,
        )

    def _observacao_para_decisao(
        self: FundamentalHistoryCacheMixin,
        ticker: str,
        reference_date: date,
    ) -> tuple[EstadoCacheObservacao | None, ObservacaoArmazenada | None]:
        """Lê a observação armazenada com metadados, tolerando store legado."""
        if self._historico_store is None:
            return None, None
        obter_meta = getattr(
            self._historico_store, "obter_com_metadados", None
        )
        if callable(obter_meta):
            armazenada = obter_meta(ticker, reference_date)
        else:
            observacao = self._historico_store.obter(
                ticker, reference_date
            )
            armazenada = (
                None
                if observacao is None
                else ObservacaoArmazenada(
                    analise=observacao,
                    fetched_at=None,
                    completa=observacao_completa(observacao),
                    schema_version=SCHEMA_VERSION_FUNDAMENTOS,
                )
            )
        if armazenada is None:
            return None, None
        estado = EstadoCacheObservacao(
            existe=True,
            completa=armazenada.completa,
            schema_atual=(
                armazenada.schema_version == SCHEMA_VERSION_FUNDAMENTOS
            ),
            fetched_at=armazenada.fetched_at,
        )
        return estado, armazenada

    @staticmethod
    def _observacao_para_fallback(
        armazenada: ObservacaoArmazenada | None,
    ) -> AnaliseFundamental | None:
        """Devolve a análise completa atual para exibição em falha."""
        if armazenada is None:
            return None
        if armazenada.schema_version != SCHEMA_VERSION_FUNDAMENTOS:
            return None
        if not observacao_completa(armazenada.analise):
            return None
        return armazenada.analise

    def _datas_validas_se_preciso(
        self: FundamentalHistoryCacheMixin,
        aquisicao: DesfechoAquisicao,
        reference_date: date,
        hoje: date,
        estado: EstadoCacheObservacao | None,
        tickers: list[str],
    ) -> list[date]:
        """Consulta datas válidas somente quando há falha total de conexão."""
        if not aquisicao.indisponibilidade_total_conexao:
            return []
        if (
            reference_date == hoje
            and estado is not None
            and estado.existe
            and estado.completa
            and estado.schema_atual
        ):
            return []
        return self._datas_validas_cache(tickers)

    def _datas_validas_cache(
        self: FundamentalHistoryCacheMixin, tickers: list[str]
    ) -> list[date]:
        """Consulta na porta do histórico as datas válidas para os tickers."""
        if self._historico_store is None:
            return []
        obter = getattr(
            self._historico_store, "datas_com_cache_valido", None
        )
        if not callable(obter):
            return []
        try:
            return list(obter(tickers))
        except Exception:  # consulta auxiliar não deve derrubar a análise
            logger.warning(
                "Falha ao consultar datas com cache válido", exc_info=True
            )
            return []

    def _aplicar_decisao_aquisicao(
        self: FundamentalHistoryCacheMixin,
        *,
        resultado: AnaliseFundamental,
        de_cache: bool,
        decisao: DecisaoCacheFundamental,
        armazenada: ObservacaoArmazenada | None,
        ticker: str,
        reference_date: date,
        force_refresh: bool,
        aquisicao: DesfechoAquisicao,
    ) -> tuple[AnaliseFundamental, bool]:
        """Aplica a decisão pós-aquisição, registrando quando aplicável."""
        acao = decisao.acao
        if acao is AcaoCacheFundamental.SERVIR_CACHE_STALE_COM_AVISO:
            self._desfecho_ticker = DesfechoFundamental(
                erro_conexao=True, aviso_cache_existente=True
            )
            analise = (
                armazenada.analise if armazenada is not None else resultado
            )
            return self._com_guidance(analise), True
        if acao is AcaoCacheFundamental.SUGERIR_DATA:
            self._desfecho_ticker = DesfechoFundamental(
                erro_conexao=True, data_sugerida=decisao.data_sugerida
            )
            return resultado, de_cache
        if acao is AcaoCacheFundamental.ERRO_CONEXAO:
            self._desfecho_ticker = DesfechoFundamental(erro_conexao=True)
            return resultado, de_cache
        if self._pode_registrar(aquisicao):
            self._registrar_observacao(
                ticker,
                reference_date,
                resultado,
                force_refresh
                or decisao.substituir_observacao_existente,
            )
        return resultado, de_cache

    @staticmethod
    def _pode_registrar(aquisicao: DesfechoAquisicao) -> bool:
        """Indica se o resultado obtido pode alimentar o histórico."""
        if aquisicao.indisponibilidade_total_conexao:
            return False
        return not aquisicao.falhas or aquisicao.contribuicao_utilizavel

    def _mesclar_desfecho(
        self: FundamentalHistoryCacheMixin,
        parcial: DesfechoFundamental,
    ) -> None:
        """Agrega o desfecho de um ticker ao desfecho da carga."""
        atual = self.desfecho
        self.desfecho = DesfechoFundamental(
            erro_conexao=atual.erro_conexao or parcial.erro_conexao,
            aviso_cache_existente=(
                atual.aviso_cache_existente or parcial.aviso_cache_existente
            ),
            data_sugerida=atual.data_sugerida or parcial.data_sugerida,
        )

