"""Contextos de progresso e cancelamento do lote da watchlist."""

from __future__ import annotations

from flowscope.domain.llm import LLMRateLimitError


class _ContextoProgressoWatchlist:
    """Contexto que prefixa ticker, fase e contagem ao progresso do lote."""

    def __init__(
        self: _ContextoProgressoWatchlist,
        ctx: object,
        prefixo: str,
        indice: int,
        total_tickers: int,
        ticker: str,
    ) -> None:
        self._ctx = ctx
        self._prefixo = prefixo
        self._indice = indice
        self._total_tickers = max(total_tickers, 1)
        self._ticker = ticker

    @property
    def token(self: _ContextoProgressoWatchlist) -> object:
        """Retorna o token de cancelamento do job."""
        return self._ctx.token

    def raise_if_cancelled(self: _ContextoProgressoWatchlist) -> None:
        """Repassa a verificação de cancelamento ao contexto do job."""
        self._ctx.raise_if_cancelled()

    def progress(
        self: _ContextoProgressoWatchlist,
        detalhe: str = "",
        atual: int | None = None,
        total: int | None = None,
        dados: object = None,
    ) -> None:
        """Publica o progresso com ticker, fase e contagem interna."""
        label = f"{self._prefixo} ({self._indice}/{self._total_tickers})"
        if self._ticker:
            label = f"{label}: {self._ticker}"
        if detalhe:
            label = f"{label} — {detalhe}"
        if atual is not None and total:
            label = f"{label} ({atual}/{total})"
        self._ctx.progress(
            detalhe=label,
            atual=self._indice - 1,
            total=self._total_tickers,
            dados=dados,
        )

    def __getattr__(self: _ContextoProgressoWatchlist, nome: str) -> object:
        return getattr(self._ctx, nome)


class _ContextoResumoWatchlist(_ContextoProgressoWatchlist):
    """Contexto do lote de resumo que contabiliza erros, cota e resultados."""

    def __init__(
        self: _ContextoResumoWatchlist,
        ctx: object,
        prefixo: str,
        indice: int,
        total_tickers: int,
        ticker: str,
    ) -> None:
        super().__init__(ctx, prefixo, indice, total_tickers, ticker)
        self.erros: list[BaseException] = []
        self.resumidos = 0
        self.cota_esgotada = False

    def erro(
        self: _ContextoResumoWatchlist,
        excecao: BaseException,
        dados: object = None,
    ) -> None:
        """Registra falha por item e sinaliza esgotamento de cota."""
        self.erros.append(excecao)
        if isinstance(excecao, LLMRateLimitError):
            self.cota_esgotada = True

    def resultado(
        self: _ContextoResumoWatchlist,
        valor: object = None,
        dados: object = None,
    ) -> None:
        """Contabiliza resumos efetivamente gerados no lote."""
        if isinstance(valor, tuple) and valor and valor[0] is not None:
            self.resumidos += 1


def _cancelado(ctx: object) -> bool:
    """Indica se o token do job recebeu solicitação de cancelamento."""
    token = getattr(ctx, "token", None)
    return bool(getattr(token, "is_set", False))
