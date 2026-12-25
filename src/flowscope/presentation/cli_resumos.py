"""Resumo em lote headless dos documentos e das notícias pendentes.

Constrói uma fachada headless mínima (sem Tk) sobre o núcleo de lote da
aplicação e resolve os itens pendentes a partir do catálogo local. É reusado
pelos subcomandos ``flowscope resumir ...`` e pela preparação do ``mcp``.
"""

from __future__ import annotations

import logging

from flowscope.application.document_preview import (
    SELETOR_CONTEUDO_DETALHE,
    tem_texto,
)
from flowscope.application.documentos.lote_execucao import executar_resumos
from flowscope.application.noticias.lote import pendentes_ordenados
from flowscope.domain.documents import DocumentoArquivo
from flowscope.presentation.documentos_lote import (
    PainelDocumentosHeadless,
    detectar_pendencias_documentos,
)

logger = logging.getLogger("flowscope")


class AcaoError(Exception):
    """Erro de domínio recuperável de um subcomando de ação."""

    def __init__(self: AcaoError, motivo: str, detalhe: str = "") -> None:
        """Guarda o motivo canônico e um detalhe legível."""
        super().__init__(motivo, detalhe)
        self.motivo = motivo
        self.detalhe = detalhe


def last_tickers() -> list[str]:
    """Lê a watchlist carregada (``last_tickers``) do ``config.json``."""
    from flowscope.infrastructure.referencia import carregar_config

    tickers = carregar_config().get("last_tickers")
    if not isinstance(tickers, list):
        return []
    return [t for t in tickers if isinstance(t, str) and t.strip()]


def progresso_stderr(mensagem: str) -> None:
    """Publica uma mensagem de progresso em ``stderr``."""
    import sys

    print(mensagem, file=sys.stderr)


class _ContextoHeadless:
    """Contexto mínimo de progresso/cancelamento para o lote headless."""

    def __init__(self: _ContextoHeadless) -> None:
        """Acumula os erros publicados durante o lote."""
        self.erros: list[BaseException] = []

    def raise_if_cancelled(self: _ContextoHeadless) -> None:
        """Não há cancelamento interativo no modo headless."""

    def descrever(self: _ContextoHeadless, texto: str) -> None:
        """Publica a descrição do item corrente em ``stderr``."""
        progresso_stderr(texto)

    def progress(
        self: _ContextoHeadless,
        detalhe: str = "",
        atual: int | None = None,
        total: int | None = None,
        dados: object = None,
    ) -> None:
        """Publica o progresso do lote em ``stderr``."""
        sufixo = f" ({atual}/{total})" if atual is not None else ""
        if detalhe:
            progresso_stderr(f"{detalhe}{sufixo}")

    def erro(
        self: _ContextoHeadless, excecao: BaseException, dados: object = None
    ) -> None:
        """Acumula e publica a falha do item em ``stderr``."""
        self.erros.append(excecao)
        progresso_stderr(f"ERRO: {excecao}")

    def resultado(
        self: _ContextoHeadless, valor: object, dados: object = None
    ) -> None:
        """Ignora o resultado por item (a contagem é derivada do desfecho)."""


def _exigir_llm(disponivel: bool) -> None:
    """Falha com erro estruturado quando a LLM não está configurada."""
    if not disponivel:
        raise AcaoError(
            "llm_nao_configurada",
            "nenhum provedor de LLM configurado; configure antes de resumir",
        )


def _pendentes_documentos(nucleo: object, ticker: str) -> list[DocumentoArquivo]:
    """Resolve os documentos pendentes (resumo e guidance) de um ticker."""
    documentos = nucleo.documentos
    pendencias = detectar_pendencias_documentos(
        catalogo_use_case=documentos.catalogo_use_case,
        summary_service=documentos.summary_service,
        text_store=documentos.text_store,
        guidance_service=getattr(documentos, "guidance_service", None),
        inferencia=_inferencia_de(nucleo),
        ticker=ticker,
    )
    return list(pendencias.documentos)


def _erro_resumo(excecao: BaseException) -> dict:
    """Serializa a falha de um ticker no lote de resumos."""
    return {"erro": {"motivo": "falha_resumo", "detalhe": str(excecao)}}


def _inferencia_de(nucleo: object) -> object | None:
    """Retorna o caso de uso de inferência do núcleo, quando disponível."""
    renda_fixa = getattr(nucleo, "renda_fixa", None)
    return getattr(renda_fixa, "inferencia", None)


def _processar_ticker(
    nucleo: object, painel: PainelDocumentosHeadless, ticker: str
) -> tuple[dict, bool]:
    """Processa os pendentes do ticker e devolve ``(desfecho, falhou)``."""
    contexto = _ContextoHeadless()
    progresso_stderr(f"Resumos de {ticker}...")
    try:
        pendentes = _pendentes_documentos(nucleo, ticker)
        resultado = _executar_lote(
            nucleo, contexto, painel, pendentes, ticker
        )
    except Exception as exc:
        logger.warning("Falha ao resumir documentos de %s", ticker, exc_info=True)
        return _erro_resumo(exc), True
    if contexto.erros:
        return _erro_resumo(contexto.erros[0]), True
    return _resumo_json(resultado, len(pendentes)), _inferencia_falhou(resultado)


def _executar_lote(
    nucleo: object,
    contexto: object,
    painel: object,
    pendentes: list,
    ticker: str,
) -> object:
    """Executa o lote com a inferência quando o núcleo a disponibiliza."""
    inferencia = _inferencia_de(nucleo)
    if inferencia is None:
        return executar_resumos(contexto, painel, pendentes)
    return executar_resumos(
        contexto,
        painel,
        pendentes,
        inferencia=inferencia,
        ticker=ticker,
    )


def _inferencia_falhou(resultado: object) -> bool:
    """Indica se a fase de inferência registrou alguma falha."""
    inferencia = getattr(resultado, "inferencia", None)
    return bool(getattr(inferencia, "falhas", 0))


def _normalizar_tickers(tickers: list[str]) -> list[str]:
    """Normaliza e deduplica os tickers preservando a ordem."""
    return list(dict.fromkeys(t.strip().upper() for t in tickers if t.strip()))


def resumir_documentos(ticker: str | None = None) -> dict:
    """Processa os pendentes de um ticker ou de toda a watchlist.

    Com ``ticker``, valida contra ``last_tickers`` e preserva o formato
    agregado. Sem ``ticker``, percorre a watchlist uma única vez, captura a
    falha de cada ticker sem abortar o lote e devolve ``resultados`` e
    ``falha``.
    """
    watchlist = last_tickers()
    if ticker is not None:
        alvo = ticker.strip().upper()
        if alvo not in watchlist:
            raise AcaoError("ticker_fora_watchlist", alvo)
        alvos = [alvo]
    else:
        alvos = _normalizar_tickers(watchlist)
        if not alvos:
            raise AcaoError("watchlist_ausente", "last_tickers vazio ou ausente")
    from flowscope.presentation.composicao import (
        executar_migracao_automatica,
        montar_nucleo,
    )

    nucleo = montar_nucleo()
    executar_migracao_automatica(nucleo)
    _exigir_llm(nucleo.documentos.llm_available())
    painel = PainelDocumentosHeadless(
        nucleo.documentos.summary_service,
        nucleo.documentos.text_store,
        nucleo.documentos.guidance_service,
    )
    if ticker is not None:
        pendentes = _pendentes_documentos(nucleo, alvos[0])
        resultado = _executar_lote(
            nucleo, _ContextoHeadless(), painel, pendentes, alvos[0]
        )
        desfecho = _resumo_json(resultado, len(pendentes))
        if _inferencia_falhou(resultado):
            desfecho["falha"] = True
        return desfecho
    desfechos = {alvo: _processar_ticker(nucleo, painel, alvo) for alvo in alvos}
    return {
        "resultados": {alvo: desfecho for alvo, (desfecho, _) in desfechos.items()},
        "falha": any(falhou for _, falhou in desfechos.values()),
    }


def resumir_noticias() -> dict:
    """Processa as notícias pendentes de resumo em lote."""
    from flowscope.presentation.composicao import (
        executar_migracao_automatica,
        montar_nucleo,
    )

    nucleo = montar_nucleo()
    executar_migracao_automatica(nucleo)
    _exigir_llm(nucleo.noticias.llm_available())
    arquivos = list(nucleo.noticias.catalogo.arquivos())
    textos = _textos_noticias(nucleo)
    pendentes = pendentes_ordenados(
        arquivos,
        precisa=lambda arquivo: _precisa_noticia(nucleo, arquivo, textos),
    )
    painel = PainelDocumentosHeadless(
        nucleo.noticias.summary_service,
        nucleo.noticias.text_store,
        seletor=SELETOR_CONTEUDO_DETALHE,
        baixar_vinculo=nucleo.noticias.baixar_vinculo,
        resolver_vinculo=True,
    )
    resultado = executar_resumos(_ContextoHeadless(), painel, pendentes)
    return _resumo_json(resultado, len(pendentes))


def _textos_noticias(nucleo: object) -> dict:
    """Lê os textos de notícias em massa, quando suportado."""
    bulk = getattr(nucleo.noticias.text_store, "textos", None)
    if not callable(bulk):
        return {}
    try:
        return bulk("noticias") or {}
    except Exception:
        return {}


def _precisa_noticia(nucleo: object, arquivo: DocumentoArquivo, textos: dict) -> bool:
    """Indica se a notícia precisa de resumo e não tem ausência definitiva."""
    chave = nucleo.noticias.summary_service.chave(arquivo)
    texto = textos.get(chave)
    sem_texto = texto is not None and not tem_texto(texto)
    return nucleo.noticias.summary_service.precisa_resumo_ausente(
        arquivo, sem_texto=sem_texto
    )


def _resumo_json(resultado: object, total: int) -> dict:
    """Serializa o desfecho do lote, preservando as chaves existentes."""
    dados = {
        "pendentes": total,
        "sem_texto": resultado.sem_texto,
        "nao_conclusivos": len(resultado.nao_conclusivos),
        "apontadores": len(resultado.apontadores),
    }
    inferencia = getattr(resultado, "inferencia", None)
    if inferencia is not None and (
        getattr(inferencia, "executada", False)
        or getattr(inferencia, "falhas", 0)
        or getattr(inferencia, "cancelada", False)
    ):
        dados["inferencia"] = inferencia.para_dict()
    return dados
