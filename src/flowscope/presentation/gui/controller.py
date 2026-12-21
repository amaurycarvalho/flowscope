"""Controlador da interface gráfica do FlowScope."""

from datetime import date

from flowscope.application.calendar.service import CalendarService
from flowscope.application.load_portfolio_use_case import (
    LoadIndexPortfolioUseCase,
)
from flowscope.application.logging_port import LogPort
from flowscope.application.operation_guard import OperationGuard
from flowscope.application.use_cases import AnalyzeTickersUseCase
from flowscope.presentation.gui.controller_data import DataLoadMixin
from flowscope.presentation.gui.controller_fundamental import FundamentalMixin
from flowscope.presentation.gui.controller_performance import PerformanceMixin
from flowscope.presentation.gui.presenter import FlowScopePresenter


class FlowScopeController(DataLoadMixin, FundamentalMixin, PerformanceMixin):
    """Controlador que orquestra as operações de carga e análise de dados."""

    def __init__(
        self: "FlowScopeController",
        guard: OperationGuard,
        load_portfolio: LoadIndexPortfolioUseCase,
        analyze: AnalyzeTickersUseCase,
        presenter: FlowScopePresenter,
        logger: LogPort,
        fundamental_repo: object | None = None,
        fundamental_provider: object | None = None,
        fundamental_ffo_provider: object | None = None,
        fundamental_dividend_provider: object | None = None,
        fundamental_acionistas_provider: object | None = None,
        fundamental_indexadores_provider: object | None = None,
        fundamental_history_store: object | None = None,
        fundamental_rating_store: object | None = None,
        fundamental_simplificado_rating_store: object | None = None,
        fundamental_profile: str = "gb_simple_v1",
        fundamental_qualitative_provider: object | None = None,
        fundamental_resolver_fiagro: object | None = None,
        fundamental_classificador_fundo: object | None = None,
        fundamental_classificador_bdr: object | None = None,
        fundamental_bdr_provider: object | None = None,
        fundamental_guidance_store: object | None = None,
        fundamental_short_interest_provider: object | None = None,
        fundamental_mercado_factory: object | None = None,
        background: object | None = None,
        calendar: CalendarService | None = None,
        performance_use_case: object | None = None,
        performance_cache: object | None = None,
        performance_snapshot_store: object | None = None,
    ) -> None:
        """Inicializa o controlador com as dependências da aplicação."""
        self._guard = guard
        self._load_portfolio = load_portfolio
        self._analyze = analyze
        self._presenter = presenter
        self._logger = logger
        self._fundamental_repo = fundamental_repo
        self._fundamental_provider = fundamental_provider
        self._fundamental_ffo_provider = fundamental_ffo_provider
        self._fundamental_dividend_provider = fundamental_dividend_provider
        self._fundamental_acionistas_provider = fundamental_acionistas_provider
        self._fundamental_indexadores_provider = fundamental_indexadores_provider
        self._fundamental_history_store = fundamental_history_store
        self._fundamental_rating_store = fundamental_rating_store
        self._fundamental_simplificado_rating_store = (
            fundamental_simplificado_rating_store
        )
        self._fundamental_profile = fundamental_profile
        self._fundamental_qualitative_provider = fundamental_qualitative_provider
        self._fundamental_avaliacoes = None
        self._fundamental_avaliacoes_simplificadas = None
        self._fundamental_resolver_fiagro = fundamental_resolver_fiagro
        self._fundamental_classificador_fundo = fundamental_classificador_fundo
        self._fundamental_classificador_bdr = fundamental_classificador_bdr
        self._fundamental_bdr_provider = fundamental_bdr_provider
        self._fundamental_guidance_store = fundamental_guidance_store
        self._fundamental_short_interest_provider = (
            fundamental_short_interest_provider
        )
        self._fundamental_mercado_factory = fundamental_mercado_factory
        self._background = background
        self._calendar = calendar
        self._performance_use_case = performance_use_case
        self._performance_cache = performance_cache
        self._performance_snapshot_store = performance_snapshot_store

    def on_today(self: "FlowScopeController") -> None:
        """Carrega os dados para a data atual, já resolvida quando possível."""
        hoje = date.today()
        if self._calendar is not None:
            try:
                resolucao = self._calendar.resolve_business_day(hoje.isoformat())
                hoje = date.fromisoformat(resolucao.data_resolvida)
            except Exception:
                pass
        self._presenter._gui._date_entry.set_date(hoje)
        self.on_load_data()
