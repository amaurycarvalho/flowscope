"""Execução em background da atualização do mapa mental."""

from __future__ import annotations

from flowscope.application.mapa_mental.modelos import ResultadoMapa, StatusMapa
from flowscope.domain.llm import LLMError
from flowscope.presentation.gui.background.job import Politica

GRUPO = "mapa-mental"
POLITICA = Politica.LATEST_WINS


def executar_atualizacao_mapa(
    ctx: object, caso_uso: object, ticker: str
) -> ResultadoMapa:
    """Executa o caso de uso propagando progresso e cancelamento do job."""
    progresso = getattr(ctx, "progress", None)

    def reportar(
        detalhe: str,
        atual: int | None = None,
        total: int | None = None,
    ) -> None:
        if callable(progresso):
            progresso(
                detalhe=detalhe,
                atual=0 if atual is None else atual,
                total=1 if total is None else total,
            )

    try:
        resultado = caso_uso.atualizar(
            ticker,
            cancel_token=getattr(ctx, "token", None),
            progress=reportar,
        )
    except LLMError as exc:
        return ResultadoMapa(ticker, StatusMapa.FALHA, detalhe=str(exc))
    if not isinstance(resultado, ResultadoMapa):
        return ResultadoMapa(ticker, StatusMapa.FALHA, detalhe="resultado inválido")
    return resultado
