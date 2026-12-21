"""Ações do filtro global de Fundamentos na interface gráfica."""

from collections.abc import Mapping

from flowscope.application.fundamental.colunas import (
    PreferenciaColunasFundamental,
    colunas_efetivas,
    preferencia_de_selecao,
)
from flowscope.application.fundamental.filtros import (
    FiltroFundamental,
    tickers_ativos,
)
from flowscope.application.fundamental.linhas import montar_linhas
from flowscope.presentation.gui.charts.fundamental_filter_dialog import (
    FundamentalFilterDialog,
)


class FilterActionsMixin:
    """Coordena abertura do diálogo e reaplicação do filtro global."""

    def _abrir_filtro_fundamentos(
        self: "FilterActionsMixin",
    ) -> FundamentalFilterDialog:
        """Abre o diálogo modal restaurando o filtro e as colunas vigentes."""
        filtro = getattr(self, "_filtro_fundamental", FiltroFundamental())
        visiveis = self._colunas_fundamentais_visiveis(
            self._dados_fundamental_atuais()
        )
        return FundamentalFilterDialog(
            self,
            filtro_inicial=filtro,
            on_apply=self._aplicar_filtro_fundamental,
            colunas_visiveis=visiveis,
            on_apply_colunas=self._aplicar_colunas_fundamental,
        )

    def _dados_fundamental_atuais(
        self: "FilterActionsMixin",
    ) -> dict[str, object]:
        """Retorna os dados de fundamentos dos tickers ativos atuais."""
        dados = getattr(self, "_fundamental_data", {}) or {}
        if getattr(self, "_ticker_list", None) is None:
            return dict(dados)
        ativos = self._tickers_ativos()
        return {ticker: dados[ticker] for ticker in ativos if ticker in dados}

    def _avaliacoes_fundamentais_atuais(
        self: "FilterActionsMixin",
    ) -> Mapping[str, object]:
        """Retorna avaliações do perfil configurado, sem recalcular regras."""
        from flowscope.application.fundamental_simplificado.perfis import (
            PERFIL_COMPLETO,
            normalizar_perfil,
        )

        perfil = normalizar_perfil(
            getattr(self, "_fundamental_profile", None)
        )
        if perfil == PERFIL_COMPLETO:
            existentes = getattr(self, "_fundamental_avaliacoes", None)
            if existentes is not None:
                return existentes
            store = getattr(self, "_fundamental_rating_store", None)
            if store is None:
                return {}
            return self._ler_avaliacoes_store(store)
        store_simplificado = getattr(
            self, "_fundamental_simplificado_rating_store", None
        )
        if store_simplificado is not None:
            existentes_simplificadas = getattr(
                self, "_fundamental_avaliacoes_simplificadas", None
            )
            if existentes_simplificadas is not None:
                return existentes_simplificadas
            return self._ler_avaliacoes_store(store_simplificado)
        existentes = getattr(self, "_fundamental_avaliacoes", None)
        if existentes is not None:
            return existentes
        store = getattr(self, "_fundamental_rating_store", None)
        if store is None:
            return {}
        return self._ler_avaliacoes_store(store)

    def _ler_avaliacoes_store(
        self: "FilterActionsMixin", store: object
    ) -> dict[str, object]:
        """Lê a execução mais recente de cada ticker no store informado."""
        dados = getattr(self, "_fundamental_data", {}) or {}
        resultado: dict[str, object] = {}
        for ticker in dados:
            try:
                avaliacao = store.obter(ticker)  # type: ignore[attr-defined]
            except Exception:
                avaliacao = None
            if avaliacao is not None:
                resultado[ticker] = avaliacao
        return resultado

    def _colunas_fundamentais_visiveis(
        self: "FilterActionsMixin", dados: Mapping[str, object]
    ) -> frozenset[str]:
        """Resolve as colunas visíveis para os dados informados."""
        preferencia = getattr(
            self,
            "_preferencia_colunas_fundamental",
            PreferenciaColunasFundamental(),
        )
        return colunas_efetivas(
            preferencia,
            montar_linhas(
                dados,
                avaliacoes=self._avaliacoes_fundamentais_atuais(),
            ),
        )

    def _aplicar_colunas_fundamental(
        self: "FilterActionsMixin", selecionadas: frozenset[str]
    ) -> None:
        """Armazena a seleção de colunas como ajustes sobre o padrão atual."""
        linhas = montar_linhas(
            self._dados_fundamental_atuais(),
            avaliacoes=self._avaliacoes_fundamentais_atuais(),
        )
        self._preferencia_colunas_fundamental = preferencia_de_selecao(
            selecionadas, linhas
        )

    def _atualizar_painel_fundamental(
        self: "FilterActionsMixin", chart: object, tickers: list[str]
    ) -> None:
        """Atualiza a tabela de Fundamentos com filtro, colunas e avaliações."""
        dados = getattr(self, "_fundamental_data", {})
        filtro = getattr(self, "_filtro_fundamental", FiltroFundamental())
        selecionados = {t: dados[t] for t in tickers if t in dados}
        chart.set_visible_columns(
            self._colunas_fundamentais_visiveis(selecionados)
        )
        obter_avaliacoes = getattr(
            self, "_avaliacoes_fundamentais_atuais", None
        )
        avaliacoes = (
            obter_avaliacoes() if callable(obter_avaliacoes) else None
        )
        chart.update(
            selecionados,
            filtro_ativo=not filtro.vazio,
            avaliacoes=avaliacoes,
        )
        self._sincronizar_selecao_fundamental()


    def _aplicar_filtro_fundamental(
        self: "FilterActionsMixin", filtro: FiltroFundamental
    ) -> None:
        """Armazena o filtro confirmado e atualiza a exibição global."""
        self._filtro_fundamental = FiltroFundamental(filtro.regras)
        self._sincronizar_icone_filtro()
        atualizar = getattr(self, "_atualizar_filtro_global", None)
        if callable(atualizar):
            atualizar()

    def _sincronizar_icone_filtro(self: "FilterActionsMixin") -> None:
        """Reflete o estado do filtro no ícone do botão da watchlist."""
        lista = getattr(self, "_ticker_list", None)
        atualizar = getattr(lista, "set_filter_active", None)
        if not callable(atualizar):
            atualizar = getattr(
                lista, "set_fundamental_filter_active", None
            )
        if callable(atualizar):
            filtro = getattr(self, "_filtro_fundamental", FiltroFundamental())
            atualizar(not filtro.vazio)

    def _tickers_ativos(self: "FilterActionsMixin") -> list[str]:
        """Retorna a watchlist completa ou o subconjunto que satisfaz o filtro."""
        filtro = getattr(self, "_filtro_fundamental", FiltroFundamental())
        lista = getattr(self, "_ticker_list", None)
        watchlist = lista.get_tickers() if lista is not None else []
        dados = getattr(self, "_fundamental_data", {}) or {}
        return tickers_ativos(dados, watchlist, filtro)

    def _atualizar_filtro_global(self: "FilterActionsMixin") -> None:
        """Reaplica o filtro à exibição corrente sem disparar carga ou cálculo."""
        atualizar_contador = getattr(self, "_update_ticker_counter", None)
        if callable(atualizar_contador):
            atualizar_contador()
        atual = self._resolve_current_chart()
        if atual is not None and self._deve_atualizar(atual):
            self._do_update(atual)
