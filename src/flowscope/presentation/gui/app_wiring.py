"""Montagem das dependências da interface gráfica principal.

Consome o núcleo neutro de composição (:func:`~flowscope.presentation.composicao.montar_nucleo`)
e acrescenta apenas o que é específico da GUI (presenter, background e a ligação
da lista de tickers), mantendo ``app.py`` restrito à composição da janela.

Os adaptadores de documentos e notícias são reexportados deste módulo por
compatibilidade com os imports existentes.
"""

from flowscope.application.migracao_automatica import EventoProgressoMigracao
from flowscope.infrastructure.feature_flags import feature_flag
from flowscope.presentation.composicao import (
    AdaptadoresDocumentos,
    AdaptadoresMapaMental,
    AdaptadoresNoticias,
    AdaptadoresRendaFixa,
    montar_adaptadores_documentos,
    montar_adaptadores_mapa_mental,
    montar_adaptadores_noticias,
    montar_adaptadores_renda_fixa,
    montar_nucleo,
    resolvedor_chave_documento,
    resolver_data_referencia_seguro,
)
from flowscope.presentation.gui.background.job import JobHandle, Politica
from flowscope.presentation.gui.background.manager import BackgroundManager
from flowscope.presentation.gui.controller import FlowScopeController
from flowscope.presentation.gui.presenter import FlowScopePresenter

__all__ = [
    "AdaptadoresDocumentos",
    "AdaptadoresMapaMental",
    "AdaptadoresNoticias",
    "AdaptadoresRendaFixa",
    "WiringMixin",
    "montar_adaptadores_documentos",
    "montar_adaptadores_mapa_mental",
    "montar_adaptadores_noticias",
    "montar_adaptadores_renda_fixa",
    "montar_nucleo",
    "resolvedor_chave_documento",
]


class WiringMixin:
    """Constrói o controller e os providers usados pela janela principal."""

    def _wire_ports(self: "WiringMixin") -> None:
        """Injeta as portas de releases, LLM e clipboard usadas pela janela."""
        from flowscope.infrastructure.clipboard_image import ClipboardImageAdapter
        from flowscope.infrastructure.llm.config_adapter import InfrastructureLLMConfig
        from flowscope.infrastructure.releases import obter_ultima_release

        self._release_checker = obter_ultima_release
        self._clipboard = ClipboardImageAdapter()
        self._llm_config = InfrastructureLLMConfig()
        self._reference_date_provider = resolver_data_referencia_seguro
        self._performance_snapshot_provider = (
            self._obter_nucleo().performance_snapshot_store.ler
        )
        self._about_diagnostic_provider = (
            lambda: self._obter_nucleo().persistence_operations.diagnostico()
        )
        self._backups_dir_provider = (
            lambda: self._obter_nucleo().persistence.paths.backups_dir
        )
        self._integrity_check_provider = (
            lambda: self._obter_nucleo().persistence_operations.integridade()
        )

    def _obter_nucleo(self: "WiringMixin") -> object:
        """Devolve o núcleo neutro, montando-o sob demanda uma única vez."""
        nucleo = getattr(self, "_nucleo", None)
        if nucleo is None:
            nucleo = montar_nucleo()
            self._nucleo = nucleo
        return nucleo

    def _wire_documentos(self: "WiringMixin") -> None:
        """Monta os adaptadores de documentos antes da construção das abas."""
        self._documentos_adapters = self._obter_nucleo().documentos

    def _wire_noticias(self: "WiringMixin") -> None:
        """Monta notícias e avaliações antes da construção das abas."""
        self._noticias_adapters = self._obter_nucleo().noticias
        self._wire_fundamental_avaliacoes()

    def _wire_fundamental_avaliacoes(self: "WiringMixin") -> str:
        """Monta stores e provedor de avaliações antes da construção das abas."""
        from flowscope.application.fundamental_simplificado.perfis import (
            ProvedorPerfisFundamental,
            normalizar_perfil,
        )

        nucleo = self._obter_nucleo()
        self._fundamental_history_store = nucleo.history_store
        self._fundamental_rating_store = nucleo.fundamental_rating_store
        self._fundamental_simplificado_rating_store = (
            nucleo.fundamental_simplificado_rating_store
        )
        perfil_fundamental = normalizar_perfil(
            (getattr(self, "_prefs", None) or {}).get(
                "fundamental_profile"
            )
        )
        self._fundamental_profile = perfil_fundamental
        self._fundamental_avaliacoes_provider = ProvedorPerfisFundamental(
            simplificado_store=nucleo.fundamental_simplificado_rating_store,
            completo_store=nucleo.fundamental_rating_store,
            perfil_padrao=perfil_fundamental,
        )
        self._guidance_store = nucleo.guidance_store
        return perfil_fundamental

    def _on_background_iniciado(self: "WiringMixin", handle: "JobHandle") -> None:
        """Reflete o início de um job no estado ocupado do apresentador."""
        self._presenter.enter()
        if handle.cancelavel:
            self._presenter.job_cancelavel_iniciado()

    def _on_background_terminado(self: "WiringMixin", handle: "JobHandle") -> None:
        """Reflete o término de um job, incluindo o desfecho, no apresentador.

        Jobs substituídos por uma submissão mais nova não reportam o desfecho
        como cancelamento: a substituição é rotineira e não deve exibir
        "Processamento interrompido" ao usuário.
        """
        if handle.cancelavel:
            self._presenter.job_cancelavel_finalizado()
        outcome = None if handle.substituido else handle.outcome
        self._presenter.exit(outcome, handle.falha_reportada)

    def _wire_controller(self: "WiringMixin") -> None:
        """Monta o grafo de dependências e conecta a lista de tickers."""
        nucleo = self._obter_nucleo()
        presenter = FlowScopePresenter(view=self)
        self._presenter = presenter
        background = BackgroundManager(agendar=self.agendar)
        background.ao_iniciar(self._on_background_iniciado)
        background.ao_terminar(self._on_background_terminado)
        presenter.attach_background(background)
        self._background = background

        self._documentos_adapters = nucleo.documentos
        self._noticias_adapters = nucleo.noticias
        self._mapa_mental_adapters = nucleo.mapa_mental
        self._renda_fixa_adapters = nucleo.renda_fixa
        self._aquisicao_documentos = nucleo.aquisicao_documentos
        self._aquisicao_titulos = (
            nucleo.renda_fixa.aquisicao
            if feature_flag("renda_fixa.atualizar_titulos", True)
            else None
        )
        self._aquisicao_noticias = nucleo.aquisicao_noticias
        self._deduplicar_documentos = nucleo.deduplicar_documentos
        self._deduplicar_noticias = nucleo.deduplicar_noticias
        perfil_fundamental = self._wire_fundamental_avaliacoes()

        self._controller = FlowScopeController(
            guard=nucleo.guard,
            load_portfolio=nucleo.load_portfolio,
            analyze=nucleo.analyze,
            presenter=presenter,
            logger=nucleo.logger,
            fundamental_repo=nucleo.fundamental_repo,
            fundamental_provider=nucleo.fundamental_provider,
            fundamental_ffo_provider=nucleo.fundamental_ffo_provider,
            fundamental_dividend_provider=nucleo.fundamental_dividend_provider,
            fundamental_acionistas_provider=nucleo.fundamental_acionistas_provider,
            fundamental_indexadores_provider=nucleo.fundamental_indexadores_provider,
            fundamental_history_store=nucleo.history_store,
            fundamental_rating_store=nucleo.fundamental_rating_store,
            fundamental_simplificado_rating_store=(
                nucleo.fundamental_simplificado_rating_store
            ),
            fundamental_profile=perfil_fundamental,
            fundamental_qualitative_provider=nucleo.fundamental_qualitative_provider,
            fundamental_resolver_fiagro=nucleo.resolver_fiagro,
            fundamental_classificador_fundo=getattr(
                nucleo, "resolver_classificacao_fundo", None
            ),
            fundamental_classificador_bdr=getattr(
                nucleo, "resolver_classificacao_bdr", None
            ),
            fundamental_bdr_provider=nucleo.fundamental_bdr_provider,
            fundamental_guidance_store=nucleo.guidance_store,
            fundamental_short_interest_provider=(
                nucleo.fundamental_short_interest_provider
            ),
            fundamental_mercado_factory=nucleo.mercado_factory,
            background=background,
            calendar=nucleo.calendar.service,
            performance_use_case=nucleo.performance_use_case,
            performance_cache=nucleo.performance_cache,
            performance_snapshot_store=nucleo.performance_snapshot_store,
        )
        self._ticker_list.rebind(
            on_load=self._controller.on_load_data,
            on_data_needed=self._controller.on_load_data,
            on_file_changed=self._on_watchlist_file_changed,
            on_content_changed=self._on_watchlist_content_changed,
            on_filter_fundamentos=self._abrir_filtro_fundamentos,
            on_new=self._on_new_watchlist,
            current_file_name=self._watchlist_display_name,
            on_edit_mode_changed=self._on_watchlist_edit_mode_changed,
            on_index_click={
                "IBOV": lambda: self._on_index_click("IBOV"),
                "IDIV": lambda: self._on_index_click("IDIV"),
                "IFIX": lambda: self._on_index_click("IFIX"),
            },
        )
        self._wire_watchlist_action_buttons()
        self._agendar_migracao_automatica(nucleo, background)

    def _agendar_migracao_automatica(
        self: "WiringMixin", nucleo: object, background: BackgroundManager
    ) -> None:
        """Agenda a migração automática com diálogo modal de acompanhamento."""
        orquestrador = getattr(nucleo, "migration_orchestrator", None)
        if orquestrador is None:
            return
        pendencias = self._dominios_pendentes_migracao(orquestrador)
        total_etapas = max(len(pendencias) * 3, 1)
        dialogo = None
        if pendencias:
            dialogo = self._criar_dialogo_migracao(total_etapas)
            if dialogo is not None:
                self._agendar_exibicao_migracao(dialogo)
        ao_progresso, ao_termino = self._callbacks_migracao(dialogo)

        def trabalho(contexto: object) -> None:
            self._executar_migracao_contexto(
                contexto,
                orquestrador,
                nucleo,
                total_etapas,
            )

        background.submit(
            trabalho,
            grupo="migracao",
            politica=Politica.PARALLEL,
            limite_inatividade_s=3600.0,
            ao_progresso=ao_progresso,
            ao_termino=ao_termino,
        )

    def _dominios_pendentes_migracao(
        self: "WiringMixin", orquestrador: object
    ) -> tuple[str, ...]:
        """Obtém os domínios pendentes para dimensionar o diálogo."""
        metodo = getattr(orquestrador, "dominios_pendentes", None)
        if not callable(metodo):
            return ()
        try:
            return tuple(metodo())
        except Exception:
            return ()

    def _criar_dialogo_migracao(
        self: "WiringMixin", total: int
    ) -> object | None:
        """Cria o diálogo modal de acompanhamento, tolerando falha de Tk."""
        try:
            from flowscope.presentation.gui.migracao_dialog import (
                MigracaoDialog,
            )

            return MigracaoDialog(self, total=total)
        except Exception:
            import logging

            logging.getLogger("flowscope").warning(
                "Falha ao criar diálogo de acompanhamento da migração",
                exc_info=True,
            )
            return None

    def _agendar_exibicao_migracao(
        self: "WiringMixin", dialogo: object
    ) -> None:
        """Exibe o diálogo modal após a janela principal ficar visível."""
        mostrar = getattr(dialogo, "mostrar_modal", None)
        if not callable(mostrar):
            return
        agendar = getattr(self, "after", None)
        if callable(agendar):
            try:
                agendar(120, mostrar)
                return
            except Exception:
                pass
        mostrar()

    def _callbacks_migracao(
        self: "WiringMixin", dialogo: object | None
    ) -> tuple[object, object]:
        """Cria callbacks de progresso e término para o job de migração."""

        def ao_progresso(evento: object) -> None:
            if dialogo is None:
                return
            dados = getattr(evento, "dados", None)
            if isinstance(dados, EventoProgressoMigracao):
                dialogo.registrar_evento(dados)  # type: ignore[attr-defined]
            elif getattr(evento, "detalhe", ""):
                dialogo.registrar_linha(  # type: ignore[attr-defined]
                    str(evento.detalhe)  # type: ignore[attr-defined]
                )

        def ao_termino(evento: object) -> None:
            if dialogo is not None:
                dialogo.concluir(  # type: ignore[attr-defined]
                    getattr(evento, "outcome", None)
                )

        return ao_progresso, ao_termino

    def _executar_migracao_contexto(
        self: "WiringMixin",
        contexto: object | None,
        orquestrador: object,
        nucleo: object,
        total_etapas: int,
    ) -> None:
        """Executa migração e housekeeping publicando progresso no job."""

        def emitir(evento: EventoProgressoMigracao) -> None:
            self._emitir_contexto(contexto, evento)

        emitir_orquestrador = emitir if contexto is not None else None
        self._executar_orquestrador(orquestrador, emitir_orquestrador)
        self._executar_housekeeping_com_log(
            contexto, nucleo, total_etapas
        )

    @staticmethod
    def _executar_orquestrador(
        orquestrador: object, emitir: object | None
    ) -> None:
        """Invoca o orquestrador com callback quando suportado."""
        if emitir is None:
            orquestrador.executar()  # type: ignore[attr-defined]
            return
        try:
            orquestrador.executar(ao_progresso=emitir)  # type: ignore[attr-defined]
        except TypeError as exc:
            if "ao_progresso" not in str(exc):
                raise
            orquestrador.executar()  # type: ignore[attr-defined]

    def _executar_housekeeping_com_log(
        self: "WiringMixin",
        contexto: object | None,
        nucleo: object,
        total_etapas: int,
    ) -> None:
        """Executa o housekeeping automático e registra seu resumo no log."""
        self._emitir_contexto(
            contexto,
            EventoProgressoMigracao(
                None,
                "housekeeping",
                "Limpeza automática: verificando arquivos legados...",
                total_etapas,
                total_etapas,
            ),
        )
        from flowscope.presentation.composicao import (
            executar_housekeeping_automatico,
            executar_manutencao_automatica,
        )

        resultado = executar_housekeeping_automatico(nucleo)
        executar_manutencao_automatica(nucleo)
        if resultado is None:
            if contexto is not None and getattr(
                nucleo, "housekeeping_service", None
            ) is not None:
                self._emitir_contexto(
                    contexto,
                    EventoProgressoMigracao(
                        None,
                        "housekeeping",
                        "Limpeza automática falhou ou foi adiada; será retomada depois.",
                        total_etapas,
                        total_etapas,
                        "warning",
                    ),
                )
            return
        if contexto is None:
            return
        self._emitir_contexto(
            contexto,
            self._evento_housekeeping(resultado, total_etapas),
        )

    @staticmethod
    def _emitir_contexto(
        contexto: object | None, evento: EventoProgressoMigracao
    ) -> None:
        """Publica um evento de migração como progresso do job."""
        if contexto is None:
            return
        progresso = getattr(contexto, "progress", None)
        if callable(progresso):
            progresso(
                detalhe=evento.mensagem,
                atual=evento.atual,
                total=evento.total,
                dados=evento,
            )

    @staticmethod
    def _evento_housekeeping(
        resultado: dict[str, object], total_etapas: int
    ) -> EventoProgressoMigracao:
        """Monta a linha de log do resultado do housekeeping."""
        if resultado.get("bloqueado"):
            motivo = str(resultado.get("motivo") or "operação em andamento")
            mensagem = f"Limpeza automática não executada: {motivo}."
            nivel = "warning"
        else:
            removidos = int(resultado.get("removidos", 0) or 0)
            preservados = int(resultado.get("preservados", 0) or 0)
            falhas = int(resultado.get("falhas", 0) or 0)
            mensagem = (
                f"Limpeza automática: {removidos} arquivo(s) removido(s), "
                f"{preservados} preservado(s)."
            )
            if falhas:
                mensagem = f"{mensagem} {falhas} falha(s)."
            nivel = "warning" if falhas else "info"
        return EventoProgressoMigracao(
            None,
            "housekeeping",
            mensagem,
            total_etapas,
            total_etapas,
            nivel,
        )

    def _wire_watchlist_action_buttons(self: "WiringMixin") -> None:
        """Cria os botões de ação de atualização da watchlist."""
        self._fundamental_refresh_btn = self._ticker_list.add_action_button(
            self._on_atualizar_fundamentos,
            icon="view-refresh-plus.png",
            tooltip="Atualizar fundamentos",
        )
        self._ticker_list.set_action_button_visible(
            self._fundamental_refresh_btn, False
        )
        self._watchlist_docs_refresh_btn = self._ticker_list.add_action_button(
            self._on_atualizar_todos_documentos,
            icon="insert-object.png",
            tooltip="Atualizar tudo",
        )
