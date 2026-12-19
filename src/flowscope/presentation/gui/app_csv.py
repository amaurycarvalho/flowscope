"""Geração e cópia de dados CSV da interface gráfica do FlowScope."""

import tkinter as tk
from datetime import date

from flowscope.application.fundamental.linhas import montar_csv
from flowscope.presentation.gui.app_tabs import CHAT_AI_TAB

CSV_HEADER = "RptDt;TckrSymb;MinPric;MaxPric;TradAvrgPric;LastPric;TradQty;FinInstrmQty;NtlFinVol"


class CsvMixin:
    """Constrói o CSV dos dados carregados e copia para a área de transferência."""

    def _build_raw_csv(self: "CsvMixin") -> str:
        tickers = self._csv_tickers(self._current_main_tab())
        if not tickers:
            self._flash_status("Nenhum ticker disponível para cópia.")
            return ""
        sampling_dates = self._csv_sampling_dates(tickers)
        lines = [CSV_HEADER]
        for ticker in tickers:
            lines.extend(self._csv_ticker_lines(ticker, sampling_dates))
        return "\n".join(lines)

    def _current_main_tab(self: "CsvMixin") -> str:
        try:
            return self._main_notebook.tab(self._main_notebook.select(), "text")
        except tk.TclError:
            return "Análise Geral"

    def _csv_tickers(self: "CsvMixin", main_tab: str) -> list[str]:
        if main_tab == "Análise do Ticker":
            ticker = self._ticker_apresentado()
            return [ticker] if ticker else []
        calcular = getattr(self, "_tickers_ativos", None)
        if callable(calcular):
            return list(calcular())
        return list(self._ticker_list.get_tickers())

    def _csv_sampling_dates(self: "CsvMixin", tickers: list[str]) -> list[date]:
        if self._sampling_dates:
            return list(self._sampling_dates)
        return sorted({
            day["date"]
            for t in tickers
            for day in self._current_data.get(t, {}).get("daily_data", [])
        })

    def _csv_ticker_lines(self: "CsvMixin", ticker: str, sampling_dates: list[date]) -> list[str]:
        daily = self._current_data.get(ticker, {}).get("daily_data", [])
        by_date = {day["date"]: day for day in daily}
        lines = []
        for sd in sampling_dates:
            day = by_date.get(sd)
            if day:
                lines.append(self._csv_day_line(sd, ticker, day))
            else:
                lines.append(self._csv_missing_line(sd, ticker))
        return lines

    def _csv_day_line(self: "CsvMixin", sd: date, ticker: str, day: dict) -> str:
        min_p = str(day["min_price"]).replace(".", ",")
        max_p = str(day["max_price"]).replace(".", ",")
        avg_p = str(day["avg_price"]).replace(".", ",")
        last_p = str(day["last_price"]).replace(".", ",")
        fin_v = str(day["fin_vol"]).replace(".", ",")
        return (
            f"{sd.isoformat()};{ticker};{min_p};{max_p};"
            f"{avg_p};{last_p};{day['trades_qty']};"
            f"{day['fin_instr_qty']};{fin_v}"
        )

    def _csv_missing_line(self: "CsvMixin", sd: date, ticker: str) -> str:
        return f"{sd.isoformat()};{ticker};;;;;;;"

    def _copy_data(self: "CsvMixin") -> None:
        if getattr(self, "_inicializando", False):
            return
        texto = self._texto_para_copiar()
        if not texto:
            return
        with self._presenter.busy():
            try:
                import pyxclip

                pyxclip.copy(texto)
                self._flash_status("Dados copiados!")
            except (OSError, ImportError):
                self._fallback_clipboard_text(texto)

    def _texto_para_copiar(self: "CsvMixin") -> str:
        """Seleciona o conteúdo conforme a aba ou sub-aba ativa.

        Na sub-aba "Documentos", copia o texto exibido no campo de
        pré-visualização; na aba "Chat AI", copia o conteúdo da sessão; nas
        demais, monta o CSV do contexto atual.
        """
        tabs = self._current_tabs()
        if tabs == ("Análise do Ticker", "Documentos"):
            painel = getattr(self, "_documents_panel", None)
            return painel.texto_atual() if painel is not None else ""
        if tabs == ("Análise Geral", "Notícias"):
            painel = getattr(self, "_noticias_panel", None)
            return painel.texto_atual() if painel is not None else ""
        if tabs == ("Análise do Ticker", "Mapa Mental"):
            return ""
        painel_chat = self._chat_panel_para_tabs(tabs)
        if painel_chat is not None:
            return painel_chat.conteudo_sessao()
        return self._build_csv_for_current_tab()

    def _chat_panel_para_tabs(
        self: "CsvMixin", tabs: tuple[str, str] | None
    ) -> object | None:
        """Retorna o painel de chat quando a aba ativa é a "Chat AI"."""
        if tabs is not None and tabs[0] == CHAT_AI_TAB:
            return getattr(self, "_chat_panel", None)
        return None

    def _build_csv_for_current_tab(self: "CsvMixin") -> str:
        """Monta o CSV do contexto atual: tabela de Fundamentos ou CSV bruto."""
        if self._current_tabs() == ("Análise Geral", "Fundamentos"):
            return self._build_fundamental_csv()
        return self._build_raw_csv()

    def _build_fundamental_csv(self: "CsvMixin") -> str:
        """Monta o CSV da tabela com os tickers ativos exibidos."""
        calcular = getattr(self, "_tickers_ativos", None)
        tickers = (
            list(calcular())
            if callable(calcular)
            else list(self._ticker_list.get_tickers())
        )
        dados = getattr(self, "_fundamental_data", {})
        filtrados = {ticker: dados[ticker] for ticker in tickers if ticker in dados}
        if not filtrados:
            self._flash_status("Nenhum ticker disponível para cópia.")
            return ""
        avaliacoes = getattr(self, "_avaliacoes_fundamentais_atuais", None)
        return montar_csv(
            filtrados,
            avaliacoes=avaliacoes() if callable(avaliacoes) else None,
        )

    def _fallback_clipboard_text(self: "CsvMixin", csv_text: str) -> None:
        if not csv_text:
            return
        self.clipboard_clear()
        self.clipboard_append(csv_text)
        self._flash_status("Dados copiados! (fallback)")
