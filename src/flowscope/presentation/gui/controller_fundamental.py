"""Mixin de análise fundamentalista em background do controlador."""

from datetime import date

from flowscope.application.fundamental_analysis import FundamentalAnalysisUseCase
from flowscope.presentation.gui.background.events import Erro, Progresso, Resultado
from flowscope.presentation.gui.fundamental_job import (
    GRUPO,
    POLITICA,
    executar_fundamental,
)


class FundamentalMixin:
    """Mixin que dispara a análise fundamentalista em background."""

    def _iniciar_analise_fundamental(
        self: "FundamentalMixin",
        tickers: list[str],
        ref_date: date,
        result: dict,
        force: bool = False,
    ) -> None:
        """Dispara a análise fundamentalista em background, se configurada."""
        if self._fundamental_repo is None:
            return
        daily = {
            ticker: dados.get("daily_data", [])
            for ticker, dados in result.items()
            if isinstance(dados, dict)
        }
        mercado = None
        if self._fundamental_mercado_factory is not None:
            mercado = self._fundamental_mercado_factory(daily)
        caso = FundamentalAnalysisUseCase(
            repository=self._fundamental_repo,
            mercado=mercado,
            fundamental_provider=self._fundamental_provider,
            ffo_provider=self._fundamental_ffo_provider,
            historico_dividendos=self._fundamental_dividend_provider,
            acionistas_provider=self._fundamental_acionistas_provider,
            free_float_provider=self._fundamental_acionistas_provider,
            short_interest_provider=self._fundamental_short_interest_provider,
            indexadores_provider=self._fundamental_indexadores_provider,
            historico_store=self._fundamental_history_store,
            resolver_fiagro=self._fundamental_resolver_fiagro,
            resolver_classificacao_fundo=getattr(
                self, "_fundamental_classificador_fundo", None
            ),
            resolver_classificacao_bdr=getattr(
                self, "_fundamental_classificador_bdr", None
            ),
            bdr_provider=self._fundamental_bdr_provider,
            guidance_store=self._fundamental_guidance_store,
        )
        self._presenter.on_progress(0, len(tickers), "⏳ Fundamentos...")
        if self._background is None:
            return
        self._background.submit(
            lambda ctx: executar_fundamental(
                ctx, caso, tickers, ref_date, force
            ),
            grupo=GRUPO,
            politica=POLITICA,
            cancelavel=True,
            ao_progresso=self._ao_progresso_fundamental,
            ao_resultado=self._ao_resultado_fundamental,
            ao_erro=self._ao_erro_fundamental,
        )

    def on_atualizar_fundamentos(self: "FundamentalMixin") -> None:
        """Força a recomputação dos fundamentos da data, ignorando o cache."""
        if self._fundamental_repo is None:
            return
        if self._background is not None and self._background.tem_ativo(GRUPO):
            return
        tickers = self._presenter.get_current_tickers()
        if not tickers:
            return
        ref_date, _, _ = self._resolver_referencia(
            self._presenter.get_reference_date()
        )
        self._ajustar_data_exibida(ref_date)
        self._presenter._gui.set_date_label(f"Dados: {ref_date}")
        current = getattr(self._presenter._gui, "_current_data", {}) or {}
        self._iniciar_analise_fundamental(tickers, ref_date, current, force=True)

    def _ao_progresso_fundamental(self: "FundamentalMixin", evento: Progresso) -> None:
        """Repassa o progresso do job ao presenter."""
        self._presenter.on_fundamental_progress(
            evento.detalhe, evento.atual, evento.total
        )

    def _ao_resultado_fundamental(self: "FundamentalMixin", evento: Resultado) -> None:
        """Aplica o resultado do job no presenter e reexecuta a performance."""
        self._avaliar_fundamentalistas_persistidas(evento.valor)
        self._presenter.on_fundamental_result(
            evento.valor, evento.falhou, evento.dados
        )
        iniciar = getattr(self, "_iniciar_analise_performance", None)
        if iniciar is None:
            return
        tickers = self._presenter.get_current_tickers()
        if tickers:
            current = getattr(self._presenter._gui, "_current_data", {}) or {}
            iniciar(tickers, self._presenter.get_reference_date(), current)

    def _avaliar_fundamentalistas_persistidas(self: "FundamentalMixin", dados: object) -> None:
        """Avalia e persiste perfis completo e simplificado, isolando falhas."""
        if not isinstance(dados, dict):
            return
        self._avaliar_perfil_completo(dados)
        self._avaliar_perfil_simplificado(dados)

    def _avaliar_perfil_completo(self: "FundamentalMixin", dados: dict) -> None:
        """Avalia e persiste o perfil completo sem afetar o simplificado."""
        store = getattr(self, "_fundamental_rating_store", None)
        if store is None:
            return
        from flowscope.application.fundamental.rating_service import (
            AvaliacaoFundamentalService,
        )

        try:
            servico = AvaliacaoFundamentalService(
                store,
                qualitative_provider=getattr(
                    self, "_fundamental_qualitative_provider", None
                ),
            )
            avaliacoes = servico.avaliar_lote(dados)
        except Exception:
            return
        self._fundamental_avaliacoes = avaliacoes
        view = getattr(self._presenter, "_view", None)
        setter = getattr(view, "set_fundamental_avaliacoes", None)
        if callable(setter):
            setter(avaliacoes)

    def _avaliar_perfil_simplificado(self: "FundamentalMixin", dados: dict) -> None:
        """Avalia e persiste o perfil simplificado, padrão de exibição."""
        store = getattr(self, "_fundamental_simplificado_rating_store", None)
        if store is None:
            return
        from flowscope.application.fundamental_simplificado.service import (
            AvaliacaoFundamentalSimplificadaService,
        )

        try:
            servico = AvaliacaoFundamentalSimplificadaService(store)
            avaliacoes = servico.avaliar_lote(dados)
        except Exception:
            avaliacoes = {}
        self._fundamental_avaliacoes_simplificadas = avaliacoes
        view = getattr(self._presenter, "_view", None)
        setter = getattr(
            view, "set_fundamental_avaliacoes_simplificadas", None
        )
        if callable(setter):
            setter(avaliacoes)

    def _ao_erro_fundamental(self: "FundamentalMixin", evento: Erro) -> None:
        """Reporta a falha catastrófica do job ao presenter."""
        self._presenter.on_fundamental_error()
