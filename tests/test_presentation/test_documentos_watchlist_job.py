"""Testes do job de atualização em lote da watchlist e de seus desfechos."""

from datetime import date
from unittest.mock import MagicMock

from flowscope.application.cancellation import CancellationToken
from flowscope.application.documentos.aquisicao import ResultadoAquisicao
from flowscope.application.documentos.lote_execucao import ResultadoResumos
from flowscope.application.renda_fixa import ResultadoAquisicaoTitulos
from flowscope.domain.llm import LLMRateLimitError
from flowscope.presentation.documentos_lote import PendenciasDocumentos
from flowscope.presentation.gui import documentos_watchlist_job as job
from flowscope.presentation.gui.documentos_job import ResultadoAtualizacao
from flowscope.presentation.gui.documentos_watchlist_job import (
    RecursosResumoWatchlist,
    executar_atualizacao_watchlist,
)
from flowscope.presentation.gui.documentos_watchlist_resultado import (
    ResultadoLoteDocumentos,
    ResultadoNoticiasWatchlist,
    ResultadoResumoNoticias,
    ResultadoResumoTicker,
    mensagem_lote_documentos,
)
from flowscope.presentation.gui.documentos_watchlist_selecao import (
    SelecaoAtualizarTudo,
)
from flowscope.presentation.noticias_lote import RecursosNoticiasWatchlist

_REFERENCIA = date(2026, 12, 18)


class _CtxFake:
    def __init__(self) -> None:
        self.token = CancellationToken()
        self.progressos: list[dict] = []
        self.descricoes: list[str] = []

    def progress(
        self,
        detalhe: str = "",
        atual: int | None = None,
        total: int | None = None,
        dados: object = None,
    ) -> None:
        self.progressos.append(
            {"detalhe": detalhe, "atual": atual, "total": total, "dados": dados}
        )

    def descrever(self, texto: str) -> None:
        self.descricoes.append(texto)

    def raise_if_cancelled(self) -> None:
        self.token.raise_if_cancelled()


class _DocumentosFake:
    def __init__(self, resultados=None, erro_em: str | None = None) -> None:
        self.resultados = resultados or {}
        self.erro_em = erro_em
        self.chamadas: list[tuple[str, date]] = []

    def adquirir(self, ticker, reference_date, progress=None, cancel_token=None):
        self.chamadas.append((ticker, reference_date))
        if progress is not None:
            progress(1, 2, f"baixando {ticker}")
        if ticker == self.erro_em:
            raise RuntimeError("falha")
        return self.resultados.get(ticker, ResultadoAquisicao(novos=1))


class _TitulosFake:
    def __init__(self) -> None:
        self.chamadas: list[tuple[str, date]] = []

    def adquirir(self, ticker, reference_date, progress=None, cancel_token=None):
        self.chamadas.append((ticker, reference_date))
        if progress is not None:
            progress(1, 1, "títulos")
        return ResultadoAquisicaoTitulos(novos=1)


class _InferenciaFake:
    pass


def _resumo_disponivel(tickers_pendentes: dict[str, tuple[list, bool]]):
    def detectar(ticker):
        documentos, inferencia = tickers_pendentes.get(ticker, ([], False))
        return PendenciasDocumentos(
            documentos=tuple(documentos), inferencia_pendente=inferencia
        )

    return RecursosResumoWatchlist(
        disponivel=lambda: True,
        detectar_pendencias=detectar,
        painel=MagicMock(),
        inferencia=_InferenciaFake(),
    )


class TestAtualizacaoWatchlist:
    def test_processa_todos_os_tickers_em_ordem_com_titulos_e_dedup(self):
        ctx = _CtxFake()
        documentos = _DocumentosFake()
        titulos = _TitulosFake()
        dedup: list[str] = []

        resultado = executar_atualizacao_watchlist(
            ctx,
            ["PETR4", "VALE3", "ITUB4"],
            _REFERENCIA,
            aquisicao_documentos=documentos,
            aquisicao_titulos=titulos,
            deduplicar=lambda ticker, token: dedup.append(ticker),
        )

        assert [t for t, _ in documentos.chamadas] == ["PETR4", "VALE3", "ITUB4"]
        assert [d for _, d in documentos.chamadas] == [_REFERENCIA] * 3
        assert [t for t, _ in titulos.chamadas] == ["PETR4", "VALE3", "ITUB4"]
        assert dedup == ["PETR4", "VALE3", "ITUB4"]
        assert list(resultado.atualizacoes) == ["PETR4", "VALE3", "ITUB4"]

    def test_sem_titulos_usa_fluxo_exclusivo_de_documentos(self):
        ctx = _CtxFake()
        documentos = _DocumentosFake()

        resultado = executar_atualizacao_watchlist(
            ctx,
            ["PETR4"],
            _REFERENCIA,
            aquisicao_documentos=documentos,
        )

        atualizacao = resultado.atualizacoes["PETR4"]
        assert atualizacao.documentos.novos == 1
        assert atualizacao.titulos.novos == 0

    def test_falha_parcial_nao_interrompe_os_demais(self):
        ctx = _CtxFake()
        documentos = _DocumentosFake(erro_em="VALE3")

        resultado = executar_atualizacao_watchlist(
            ctx,
            ["PETR4", "VALE3", "ITUB4"],
            _REFERENCIA,
            aquisicao_documentos=documentos,
        )

        assert [t for t, _ in documentos.chamadas] == ["PETR4", "VALE3", "ITUB4"]
        assert resultado.atualizacoes["PETR4"].falhas == 0
        assert resultado.atualizacoes["VALE3"].falhas == 1
        assert resultado.atualizacoes["ITUB4"].falhas == 0
        assert resultado.tickers_com_falha == 1

    def test_progresso_inicial_avisa_antes_da_aquisicao(self):
        ctx = _CtxFake()
        progressos_no_inicio: list[str] = []

        class _DocumentosObservado(_DocumentosFake):
            def adquirir(
                self, ticker, reference_date, progress=None, cancel_token=None
            ):
                progressos_no_inicio.extend(
                    p["detalhe"] for p in ctx.progressos
                )
                return super().adquirir(
                    ticker, reference_date, progress, cancel_token
                )

        executar_atualizacao_watchlist(
            ctx,
            ["PETR4"],
            _REFERENCIA,
            aquisicao_documentos=_DocumentosObservado(),
            selecao=SelecaoAtualizarTudo(
                documentos=True, noticias=False
            ),
        )
        assert any(
            "Atualizando documentos (1/1): PETR4 — consultando fontes…" in d
            for d in progressos_no_inicio
        )

    def test_watchlist_vazia_nao_executa_nada(self):
        ctx = _CtxFake()
        documentos = _DocumentosFake()

        resultado = executar_atualizacao_watchlist(
            ctx,
            [],
            _REFERENCIA,
            aquisicao_documentos=documentos,
        )

        assert resultado.atualizacoes == {}
        assert documentos.chamadas == []
        assert ctx.progressos == []

    def test_cancelamento_durante_aquisicao_interrompe_lote_e_nao_resume(self):
        ctx = _CtxFake()
        documentos = _DocumentosFake()
        resumo = _resumo_disponivel({"PETR4": ([], False)})
        original = documentos.adquirir

        def adquirir(ticker, reference_date, progress=None, cancel_token=None):
            resultado = original(ticker, reference_date, progress, cancel_token)
            if ticker == "PETR4":
                ctx.token.request()
            return resultado

        documentos.adquirir = adquirir
        resultado = executar_atualizacao_watchlist(
            ctx,
            ["PETR4", "VALE3"],
            _REFERENCIA,
            aquisicao_documentos=documentos,
            resumo=resumo,
            selecao=SelecaoAtualizarTudo(
                documentos=True, noticias=False, resumos=True
            ),
        )

        assert [t for t, _ in documentos.chamadas] == ["PETR4"]
        assert list(resultado.atualizacoes) == ["PETR4"]
        assert resultado.resumos == {}

    def test_progresso_identifica_ticker_e_etapa(self):
        ctx = _CtxFake()
        documentos = _DocumentosFake()
        titulos = _TitulosFake()

        executar_atualizacao_watchlist(
            ctx,
            ["PETR4", "VALE3"],
            _REFERENCIA,
            aquisicao_documentos=documentos,
            aquisicao_titulos=titulos,
        )

        detalhes = [evento["detalhe"] for evento in ctx.progressos]
        assert any(
            "Atualizando documentos (1/2): PETR4" in detalhe
            and "Documentos: baixando PETR4" in detalhe
            for detalhe in detalhes
        )
        assert any(
            "Atualizando documentos (1/2): PETR4" in detalhe
            and "Títulos: títulos" in detalhe
            for detalhe in detalhes
        )
        assert ctx.progressos[-1]["atual"] == 2
        assert ctx.progressos[-1]["total"] == 2


class TestResumoAutomaticoWatchlist:
    def test_processa_apenas_tickers_com_pendencias_e_conta_resumidos(self, monkeypatch):
        chamadas: list[tuple[str, list]] = []

        def executar(ctx, painel, documentos, inferencia=None, ticker=None):
            chamadas.append((ticker, list(documentos)))
            for documento in documentos:
                ctx.resultado(valor=(object(), None), dados=documento)
            return ResultadoResumos()

        monkeypatch.setattr(job, "executar_resumos", executar)
        ctx = _CtxFake()
        resumo = _resumo_disponivel(
            {
                "PETR4": ([object()], False),
                "VALE3": ([], False),
                "ITUB4": ([], True),
            }
        )

        resultado = executar_atualizacao_watchlist(
            ctx,
            ["PETR4", "VALE3", "ITUB4"],
            _REFERENCIA,
            aquisicao_documentos=_DocumentosFake(),
            resumo=resumo,
            selecao=SelecaoAtualizarTudo(
                documentos=True, noticias=False, resumos=True
            ),
        )

        assert [ticker for ticker, _ in chamadas] == ["PETR4", "ITUB4"]
        assert chamadas[0][1] != []
        assert chamadas[1][1] == []
        assert resultado.resumos["PETR4"].resumidos == 1
        assert resultado.resumos["ITUB4"].resumidos == 0
        assert resultado.total_resumidos == 1
        assert "Resumindo pendentes" in ctx.progressos[-1]["detalhe"]

    def test_sem_ia_configurada_nao_detecta_nem_resume(self, monkeypatch):
        detectou: list[str] = []

        def detectar(ticker):
            detectou.append(ticker)
            return PendenciasDocumentos()

        resumo = RecursosResumoWatchlist(
            disponivel=lambda: False,
            detectar_pendencias=detectar,
            painel=MagicMock(),
        )
        executar = MagicMock()
        monkeypatch.setattr(job, "executar_resumos", executar)

        resultado = executar_atualizacao_watchlist(
            _CtxFake(),
            ["PETR4"],
            _REFERENCIA,
            aquisicao_documentos=_DocumentosFake(),
            resumo=resumo,
            selecao=SelecaoAtualizarTudo(
                documentos=True, noticias=False, resumos=True
            ),
        )

        assert detectou == []
        assert resultado.resumos == {}
        executar.assert_not_called()

    def test_sem_pendencias_nao_executa_resumo(self, monkeypatch):
        executar = MagicMock()
        monkeypatch.setattr(job, "executar_resumos", executar)

        resultado = executar_atualizacao_watchlist(
            _CtxFake(),
            ["PETR4"],
            _REFERENCIA,
            aquisicao_documentos=_DocumentosFake(),
            resumo=_resumo_disponivel({}),
            selecao=SelecaoAtualizarTudo(
                documentos=True, noticias=False, resumos=True
            ),
        )

        assert resultado.resumos == {}
        executar.assert_not_called()

    def test_falha_isolada_conta_falha_e_processa_proximo_ticker(self, monkeypatch):
        chamadas: list[str] = []

        def executar(ctx, painel, documentos, inferencia=None, ticker=None):
            chamadas.append(ticker)
            if ticker == "PETR4":
                ctx.erro(RuntimeError("falha"))
            else:
                ctx.resultado(valor=(object(), None), dados=object())
            return ResultadoResumos()

        monkeypatch.setattr(job, "executar_resumos", executar)
        resumo = _resumo_disponivel(
            {"PETR4": ([object()], False), "VALE3": ([object()], False)}
        )

        resultado = executar_atualizacao_watchlist(
            _CtxFake(),
            ["PETR4", "VALE3"],
            _REFERENCIA,
            aquisicao_documentos=_DocumentosFake(),
            resumo=resumo,
            selecao=SelecaoAtualizarTudo(
                documentos=True, noticias=False, resumos=True
            ),
        )

        assert chamadas == ["PETR4", "VALE3"]
        assert resultado.resumos["PETR4"].falhas == 1
        assert resultado.resumos["VALE3"].falhas == 0
        assert resultado.total_falhas_resumo == 1

    def test_cota_esgotada_interrompe_resumo_e_preserva_gerados(self, monkeypatch):
        chamadas: list[str] = []

        def executar(ctx, painel, documentos, inferencia=None, ticker=None):
            chamadas.append(ticker)
            ctx.resultado(valor=(object(), None), dados=object())
            ctx.erro(LLMRateLimitError("cota"))
            return ResultadoResumos()

        monkeypatch.setattr(job, "executar_resumos", executar)
        resumo = _resumo_disponivel(
            {"PETR4": ([object()], False), "VALE3": ([object()], False)}
        )

        resultado = executar_atualizacao_watchlist(
            _CtxFake(),
            ["PETR4", "VALE3"],
            _REFERENCIA,
            aquisicao_documentos=_DocumentosFake(),
            resumo=resumo,
            selecao=SelecaoAtualizarTudo(
                documentos=True, noticias=False, resumos=True
            ),
        )

        assert chamadas == ["PETR4"]
        assert resultado.resumo_cota_esgotada is True
        assert resultado.total_resumidos == 1

    def test_cancelamento_durante_resumo_interrompe_e_mantem_parcial(self, monkeypatch):
        ctx = _CtxFake()
        chamadas: list[str] = []

        def executar(progresso, painel, documentos, inferencia=None, ticker=None):
            chamadas.append(ticker)
            progresso.resultado(valor=(object(), None), dados=object())
            ctx.token.request()
            return ResultadoResumos()

        monkeypatch.setattr(job, "executar_resumos", executar)
        resumo = _resumo_disponivel(
            {"PETR4": ([object()], False), "VALE3": ([object()], False)}
        )

        resultado = executar_atualizacao_watchlist(
            ctx,
            ["PETR4", "VALE3"],
            _REFERENCIA,
            aquisicao_documentos=_DocumentosFake(),
            resumo=resumo,
            selecao=SelecaoAtualizarTudo(
                documentos=True, noticias=False, resumos=True
            ),
        )

        assert chamadas == ["PETR4"]
        assert resultado.resumo_cancelado is True
        assert resultado.total_resumidos == 1

    def test_nao_conclusivos_sao_contabilizados_sem_dialogo(self, monkeypatch):
        def executar(ctx, painel, documentos, inferencia=None, ticker=None):
            ctx.resultado(valor=(object(), None), dados=object())
            return ResultadoResumos(parciais=[object(), object()])

        monkeypatch.setattr(job, "executar_resumos", executar)
        resumo = _resumo_disponivel({"PETR4": ([object()], False)})

        resultado = executar_atualizacao_watchlist(
            _CtxFake(),
            ["PETR4"],
            _REFERENCIA,
            aquisicao_documentos=_DocumentosFake(),
            resumo=resumo,
            selecao=SelecaoAtualizarTudo(
                documentos=True, noticias=False, resumos=True
            ),
        )

        assert resultado.total_nao_conclusivos == 2
        assert resultado.resumos["PETR4"].nao_conclusivos == 2


class TestMensagemResultadoLote:
    def test_distingue_atualizados_sem_novidades_e_falhas(self):
        lote = ResultadoLoteDocumentos(
            atualizacoes={
                "PETR4": ResultadoAtualizacao(
                    documentos=ResultadoAquisicao(novos=1)
                ),
                "VALE3": ResultadoAtualizacao(
                    documentos=ResultadoAquisicao(reutilizados=2)
                ),
                "ITUB4": ResultadoAtualizacao(
                    documentos=ResultadoAquisicao(falhas=1)
                ),
            }
        )

        mensagem, icone = mensagem_lote_documentos(lote)

        assert "1 atualizado(s)" in mensagem
        assert "1 sem novidades" in mensagem
        assert "1 com falha" in mensagem
        assert icone == "⚠"

    def test_agrega_resumo_nao_conclusivo_e_falhas(self):
        lote = ResultadoLoteDocumentos(
            atualizacoes={
                "PETR4": ResultadoAtualizacao(
                    documentos=ResultadoAquisicao(novos=1)
                )
            },
            resumos={
                "PETR4": ResultadoResumoTicker(
                    ticker="PETR4",
                    resultado=ResultadoResumos(parciais=[object()]),
                    resumidos=2,
                    falhas=1,
                )
            },
        )

        mensagem, icone = mensagem_lote_documentos(lote)

        assert "Resumos: 2 gerado(s), 1 não conclusivo(s), 1 falha(s)" in mensagem
        assert icone == "⚠"

    def test_cota_esgotada_e_reportada(self):
        lote = ResultadoLoteDocumentos(
            atualizacoes={"PETR4": ResultadoAtualizacao()},
            resumos={
                "PETR4": ResultadoResumoTicker(ticker="PETR4", resumidos=1)
            },
            resumo_cota_esgotada=True,
        )

        mensagem, icone = mensagem_lote_documentos(lote)

        assert "cota da I.A. esgotada" in mensagem
        assert icone == "⚠"

    def test_lote_vazio_tem_mensagem_neutra(self):
        assert mensagem_lote_documentos(ResultadoLoteDocumentos()) == (
            "Nenhuma atualização de documentos realizada.",
            "ℹ",
        )


class _MapaFake:
    def __init__(self, resultados=None, erro_em: str | None = None) -> None:
        from flowscope.application.mapa_mental.modelos import ResultadoMapa, StatusMapa

        self.resultados = resultados or {}
        self.erro_em = erro_em
        self.chamadas: list[str] = []
        self._Resultado = ResultadoMapa
        self._Status = StatusMapa

    def atualizar(self, ticker, cancel_token=None, progress=None):
        self.chamadas.append(ticker)
        if progress is not None:
            progress("Investigando fontes")
        if ticker == self.erro_em:
            raise RuntimeError("falha")
        return self.resultados.get(
            ticker,
            self._Resultado(ticker, self._Status.ATUALIZADO),
        )


def _recursos_com_mapa(mapa, disponivel=True):
    return RecursosResumoWatchlist(
        disponivel=lambda: disponivel,
        detectar_pendencias=lambda ticker: PendenciasDocumentos(),
        painel=MagicMock(),
        mapa=mapa,
    )


class TestMapasMentaisNoLoteWatchlist:
    def test_ia_ativa_atualiza_mapas_dos_tickers_do_lote(self):
        from flowscope.application.mapa_mental.modelos import StatusMapa

        ctx = _CtxFake()
        mapa = _MapaFake(
            {
                "PETR4": __import__(
                    "flowscope.application.mapa_mental.modelos",
                    fromlist=["ResultadoMapa"],
                ).ResultadoMapa("PETR4", StatusMapa.ATUALIZADO),
                "VALE3": __import__(
                    "flowscope.application.mapa_mental.modelos",
                    fromlist=["ResultadoMapa"],
                ).ResultadoMapa("VALE3", StatusMapa.JA_ATUALIZADO),
            }
        )
        resultado = executar_atualizacao_watchlist(
            ctx,
            ["PETR4", "VALE3"],
            _REFERENCIA,
            aquisicao_documentos=_DocumentosFake(),
            resumo=_recursos_com_mapa(mapa),
            selecao=SelecaoAtualizarTudo(
                documentos=True, noticias=False, mapas_mentais=True
            ),
        )
        assert mapa.chamadas == ["PETR4", "VALE3"]
        assert resultado.total_mapas_atualizados == 1
        assert resultado.total_mapas_ja_atualizados == 1
        assert any("Atualizando mapas mentais" in p["detalhe"] for p in ctx.progressos)

    def test_ia_inativa_pula_fase_de_mapas(self):
        mapa = _MapaFake()
        resultado = executar_atualizacao_watchlist(
            _CtxFake(),
            ["PETR4"],
            _REFERENCIA,
            aquisicao_documentos=_DocumentosFake(),
            resumo=_recursos_com_mapa(mapa, disponivel=False),
            selecao=SelecaoAtualizarTudo(
                documentos=True, noticias=False, mapas_mentais=True
            ),
        )
        assert mapa.chamadas == []
        assert resultado.mapas == {}

    def test_falha_isolada_nao_interrompe_demais_tickers(self):
        mapa = _MapaFake(erro_em="VALE3")
        resultado = executar_atualizacao_watchlist(
            _CtxFake(),
            ["PETR4", "VALE3", "ITUB4"],
            _REFERENCIA,
            aquisicao_documentos=_DocumentosFake(),
            resumo=_recursos_com_mapa(mapa),
            selecao=SelecaoAtualizarTudo(
                documentos=True, noticias=False, mapas_mentais=True
            ),
        )
        assert mapa.chamadas == ["PETR4", "VALE3", "ITUB4"]
        assert resultado.total_falhas_mapa == 1

    def test_cota_esgotada_interrompe_fase_sem_sobrescrever(self):
        from flowscope.application.mapa_mental.modelos import ResultadoMapa, StatusMapa

        mapa = _MapaFake(
            {"PETR4": ResultadoMapa("PETR4", StatusMapa.FALHA, detalhe="Cota da IA esgotada")}
        )
        resultado = executar_atualizacao_watchlist(
            _CtxFake(),
            ["PETR4", "VALE3"],
            _REFERENCIA,
            aquisicao_documentos=_DocumentosFake(),
            resumo=_recursos_com_mapa(mapa),
            selecao=SelecaoAtualizarTudo(
                documentos=True, noticias=False, mapas_mentais=True
            ),
        )
        assert mapa.chamadas == ["PETR4"]
        assert resultado.mapa_cota_esgotada is True

    def test_progresso_interno_do_mapa_avanca_por_ticker(self):
        from flowscope.application.mapa_mental.modelos import ResultadoMapa, StatusMapa

        class _MapaProgresso(_MapaFake):
            def atualizar(self, ticker, cancel_token=None, progress=None):
                self.chamadas.append(ticker)
                if progress is not None:
                    progress("Investigando fontes", 50, 100)
                return ResultadoMapa(ticker, StatusMapa.ATUALIZADO)

        ctx = _CtxFake()
        mapa = _MapaProgresso()
        executar_atualizacao_watchlist(
            ctx,
            ["PETR4", "VALE3"],
            _REFERENCIA,
            aquisicao_documentos=_DocumentosFake(),
            resumo=_recursos_com_mapa(mapa),
            selecao=SelecaoAtualizarTudo(
                documentos=False, noticias=False, mapas_mentais=True
            ),
        )
        mapas = [
            p for p in ctx.progressos
            if "Atualizando mapas mentais" in p["detalhe"]
        ]
        assert [(p["atual"], p["total"]) for p in mapas] == [
            (50, 200),
            (150, 200),
        ]

    def test_mensagem_agregada_inclui_mapas(self):
        from flowscope.application.mapa_mental.modelos import ResultadoMapa, StatusMapa

        resultado = ResultadoLoteDocumentos(
            mapas={"PETR4": ResultadoMapa("PETR4", StatusMapa.ATUALIZADO)}
        )
        mensagem, icone = mensagem_lote_documentos(resultado)
        assert "Mapas mentais: 1 atualizado(s)" in mensagem
        assert icone == "✓"


class _NoticiasAquisicaoFake:
    def __init__(self, adquiridos=2, erro=False, cancela=False, ordem=None):
        self.adquiridos = adquiridos
        self.erro = erro
        self.cancela = cancela
        self.ordem = ordem
        self.chamadas: list[tuple[date, object]] = []

    def adquirir(self, reference_date, progress=None, cancel_token=None):
        self.chamadas.append((reference_date, cancel_token))
        if self.ordem is not None:
            self.ordem.append("noticias")
        if self.erro:
            raise RuntimeError("falha noticias")
        if self.cancela and cancel_token is not None:
            cancel_token.request()
        if progress is not None:
            progress(1, 1, "Notícias (1/1)")
        return self.adquiridos


class TestEtapasSeletivasWatchlist:
    def test_somente_etapas_marcadas_sao_executadas(self, monkeypatch):
        ordem: list[str] = []
        documentos = _DocumentosFake()
        original = documentos.adquirir

        def adquirir(ticker, reference_date, progress=None, cancel_token=None):
            ordem.append("documentos")
            return original(ticker, reference_date, progress, cancel_token)

        documentos.adquirir = adquirir
        noticias = _NoticiasAquisicaoFake(ordem=ordem)
        detectou_resumo = []
        resumo = RecursosResumoWatchlist(
            disponivel=lambda: True,
            detectar_pendencias=lambda ticker: (
                detectou_resumo.append(ticker) or PendenciasDocumentos()
            ),
            painel=MagicMock(),
        )
        executar = MagicMock()
        monkeypatch.setattr(job, "executar_resumos", executar)

        resultado = executar_atualizacao_watchlist(
            _CtxFake(),
            ["PETR4"],
            _REFERENCIA,
            aquisicao_documentos=documentos,
            aquisicao_noticias=noticias,
            resumo=resumo,
            selecao=SelecaoAtualizarTudo(
                documentos=True, noticias=True, resumos=False
            ),
        )

        assert ordem == ["documentos", "noticias"]
        assert detectou_resumo == []
        executar.assert_not_called()
        assert resultado.noticias == ResultadoNoticiasWatchlist(adquiridos=2)
        assert resultado.resumos == {}
        assert resultado.mapas == {}

    def test_ordem_documentos_noticias_resumos_mapas(self, monkeypatch):
        ordem: list[str] = []
        documentos = _DocumentosFake()
        original = documentos.adquirir

        def adquirir(ticker, reference_date, progress=None, cancel_token=None):
            ordem.append("documentos")
            return original(ticker, reference_date, progress, cancel_token)

        documentos.adquirir = adquirir
        noticias = _NoticiasAquisicaoFake(ordem=ordem)

        def detectar(ticker):
            ordem.append("resumos")
            return PendenciasDocumentos(documentos=(object(),))

        def executar_resumos(ctx, painel, arquivos, **kwargs):
            for arquivo in arquivos:
                ctx.resultado(valor=(object(), None), dados=arquivo)
            return ResultadoResumos()

        monkeypatch.setattr(job, "executar_resumos", executar_resumos)
        mapa = _MapaFake()
        mapa.atualizar_original = mapa.atualizar
        mapa.atualizar = lambda *a, **k: (ordem.append("mapas"), mapa.atualizar_original(*a, **k))[1]
        resumo = RecursosResumoWatchlist(
            disponivel=lambda: True,
            detectar_pendencias=detectar,
            painel=MagicMock(),
            mapa=mapa,
        )
        noticias_res = RecursosNoticiasWatchlist(
            disponivel=lambda: True,
            painel=MagicMock(),
            detectar_pendencias=lambda: (
                ordem.append("resumos"),
                [object()],
            )[1],
        )

        executar_atualizacao_watchlist(
            _CtxFake(),
            ["PETR4"],
            _REFERENCIA,
            aquisicao_documentos=documentos,
            aquisicao_noticias=noticias,
            resumo=resumo,
            noticias=noticias_res,
            selecao=SelecaoAtualizarTudo(
                documentos=True,
                noticias=True,
                resumos=True,
                mapas_mentais=True,
            ),
        )

        assert ordem[0] == "documentos"
        assert ordem[1] == "noticias"
        assert ordem[2].startswith("resumos")
        assert ordem[3].startswith("resumos")
        assert ordem[-1] == "mapas"

    def test_resumos_sem_aquisicao_usa_cache_existente(self, monkeypatch):
        detectou: list[str] = []
        chamadas: list = []

        def executar_resumos(ctx, painel, arquivos, **kwargs):
            chamadas.append((painel, list(arquivos)))
            return ResultadoResumos()

        monkeypatch.setattr(job, "executar_resumos", executar_resumos)
        documentos = MagicMock()
        noticias = MagicMock()
        resumo = RecursosResumoWatchlist(
            disponivel=lambda: True,
            detectar_pendencias=lambda ticker: (
                detectou.append(f"doc:{ticker}") or PendenciasDocumentos(documentos=(object(),))
            ),
            painel="painel-docs",
        )
        noticias_res = RecursosNoticiasWatchlist(
            disponivel=lambda: True,
            painel="painel-noticias",
            detectar_pendencias=lambda: (
                detectou.append("noticias") or [object()]
            ),
        )

        resultado = executar_atualizacao_watchlist(
            _CtxFake(),
            ["PETR4"],
            _REFERENCIA,
            aquisicao_documentos=documentos,
            aquisicao_noticias=noticias,
            resumo=resumo,
            noticias=noticias_res,
            selecao=SelecaoAtualizarTudo(
                documentos=False, noticias=False, resumos=True
            ),
        )

        assert detectou == ["doc:PETR4", "noticias"]
        assert [c[0] for c in chamadas] == ["painel-docs", "painel-noticias"]
        documentos.adquirir.assert_not_called()
        noticias.adquirir.assert_not_called()
        assert resultado.atualizacoes == {}
        assert resultado.noticias is None
        assert resultado.resumo_noticias is not None

    def test_noticias_e_mapas_sem_documentos_nem_resumos(self, monkeypatch):
        ordem: list[str] = []
        noticias = _NoticiasAquisicaoFake(ordem=ordem)
        mapa = _MapaFake()
        mapa.atualizar_original = mapa.atualizar
        mapa.atualizar = lambda *a, **k: (ordem.append("mapas"), mapa.atualizar_original(*a, **k))[1]
        resumo = RecursosResumoWatchlist(
            disponivel=lambda: True,
            detectar_pendencias=lambda ticker: PendenciasDocumentos(),
            painel=MagicMock(),
            mapa=mapa,
        )
        executar = MagicMock()
        monkeypatch.setattr(job, "executar_resumos", executar)

        resultado = executar_atualizacao_watchlist(
            _CtxFake(),
            ["PETR4"],
            _REFERENCIA,
            aquisicao_documentos=_DocumentosFake(),
            aquisicao_noticias=noticias,
            resumo=resumo,
            selecao=SelecaoAtualizarTudo(
                documentos=False, noticias=True, mapas_mentais=True
            ),
        )

        assert ordem == ["noticias", "mapas"]
        executar.assert_not_called()
        assert resultado.atualizacoes == {}
        assert resultado.noticias == ResultadoNoticiasWatchlist(adquiridos=2)
        assert resultado.total_mapas_atualizados == 1

    def test_falha_noticias_isola_e_continua_mapas(self):
        noticias = _NoticiasAquisicaoFake(erro=True)
        mapa = _MapaFake()
        resumo = RecursosResumoWatchlist(
            disponivel=lambda: True,
            detectar_pendencias=lambda ticker: PendenciasDocumentos(),
            painel=MagicMock(),
            mapa=mapa,
        )

        resultado = executar_atualizacao_watchlist(
            _CtxFake(),
            ["PETR4"],
            _REFERENCIA,
            aquisicao_documentos=_DocumentosFake(),
            aquisicao_noticias=noticias,
            resumo=resumo,
            selecao=SelecaoAtualizarTudo(
                documentos=False, noticias=True, mapas_mentais=True
            ),
        )

        assert resultado.noticias == ResultadoNoticiasWatchlist(
            adquiridos=0, falha=True
        )
        assert mapa.chamadas == ["PETR4"]

    def test_cancelamento_entre_etapas_nao_inicia_seguintes(self, monkeypatch):
        ctx = _CtxFake()
        documentos = _DocumentosFake()
        original = documentos.adquirir

        def adquirir(ticker, reference_date, progress=None, cancel_token=None):
            resultado = original(ticker, reference_date, progress, cancel_token)
            ctx.token.request()
            return resultado

        documentos.adquirir = adquirir
        noticias = _NoticiasAquisicaoFake()
        mapa = _MapaFake()
        resumo = RecursosResumoWatchlist(
            disponivel=lambda: True,
            detectar_pendencias=lambda ticker: PendenciasDocumentos(
                documentos=(object(),)
            ),
            painel=MagicMock(),
            mapa=mapa,
        )
        executar = MagicMock()
        monkeypatch.setattr(job, "executar_resumos", executar)

        resultado = executar_atualizacao_watchlist(
            ctx,
            ["PETR4"],
            _REFERENCIA,
            aquisicao_documentos=documentos,
            aquisicao_noticias=noticias,
            resumo=resumo,
            selecao=SelecaoAtualizarTudo(
                documentos=True, noticias=True, resumos=True, mapas_mentais=True
            ),
        )

        assert noticias.chamadas == []
        assert mapa.chamadas == []
        executar.assert_not_called()
        assert resultado.noticias is None
        assert resultado.resumos == {}
        assert resultado.mapas == {}

    def test_cancelamento_durante_noticias_interrompe_etapas_seguintes(self):
        ctx = _CtxFake()
        noticias = _NoticiasAquisicaoFake(cancela=True)
        mapa = _MapaFake()
        resumo = RecursosResumoWatchlist(
            disponivel=lambda: True,
            detectar_pendencias=lambda ticker: PendenciasDocumentos(),
            painel=MagicMock(),
            mapa=mapa,
        )

        resultado = executar_atualizacao_watchlist(
            ctx,
            ["PETR4"],
            _REFERENCIA,
            aquisicao_documentos=_DocumentosFake(),
            aquisicao_noticias=noticias,
            resumo=resumo,
            selecao=SelecaoAtualizarTudo(
                documentos=False, noticias=True, mapas_mentais=True
            ),
        )

        assert resultado.noticias is not None
        assert resultado.noticias.cancelado is True
        assert resultado.mapas == {}


class _PainelResumoNoticiasFake:
    def __init__(self, ordem=None, persistir=True):
        self.ordem = ordem if ordem is not None else []
        self.persistir = persistir
        self.persistidos: list = []

    def preparar_texto(self, arquivo, senha=None):
        from flowscope.application.document_preview import (
            ExtracaoTexto,
            StatusExtracao,
        )

        return ExtracaoTexto(f"texto {arquivo.nome}", StatusExtracao.OK)

    def texto_utilizavel(self, arquivo, texto):
        return True

    def persistir_no_lote(self):
        return self.persistir

    def gerar_resumo_estrito(self, arquivo, texto):
        return object()

    def gerar_e_persistir(self, arquivo, texto):
        self.persistidos.append(arquivo.nome)
        self.ordem.append(arquivo.nome)
        return object()

    def avaliar_guidance(self, arquivo, texto, resumo=None):
        return None


class _ArquivoNoticiaFake:
    def __init__(self, nome):
        self.nome = nome
        self.ticker = "NOTICIAS"
        self.caminho = nome


class TestResumoNoticiasWatchlist:
    def test_processa_pendentes_em_ordem_e_persiste(self, monkeypatch):
        ordem: list[str] = []
        painel = _PainelResumoNoticiasFake(ordem=ordem)
        pendentes = [
            _ArquivoNoticiaFake("primeira"),
            _ArquivoNoticiaFake("segunda"),
        ]
        noticias_res = RecursosNoticiasWatchlist(
            disponivel=lambda: True,
            painel=painel,
            detectar_pendencias=lambda: list(pendentes),
        )
        confirmacao = MagicMock(
            side_effect=AssertionError("não deve confirmar")
        )
        monkeypatch.setattr(
            "flowscope.presentation.gui.app_resumos_actions.messagebox.askyesno",
            confirmacao,
        )

        resultado = executar_atualizacao_watchlist(
            _CtxFake(),
            ["PETR4"],
            _REFERENCIA,
            aquisicao_documentos=_DocumentosFake(),
            noticias=noticias_res,
            selecao=SelecaoAtualizarTudo(
                documentos=False, noticias=False, resumos=True
            ),
        )

        confirmacao.assert_not_called()
        assert ordem == ["primeira", "segunda"]
        assert resultado.resumo_noticias is not None
        assert resultado.resumo_noticias.resumidos == 2
        assert resultado.total_resumidos_noticias == 2
        assert "Resumos de notícias: 2 gerado(s)" in mensagem_lote_documentos(resultado)[0]

    def test_resumo_noticias_ocorre_apos_resumos_de_documentos(self, monkeypatch):
        ordem: list[str] = []

        def executar_resumos(ctx, painel, arquivos, **kwargs):
            ordem.append("noticias" if ticker_is_none(kwargs) else "documentos")
            return ResultadoResumos()

        def ticker_is_none(kwargs):
            return kwargs.get("ticker") is None

        monkeypatch.setattr(job, "executar_resumos", executar_resumos)
        painel_noticias = _PainelResumoNoticiasFake()
        noticias_res = RecursosNoticiasWatchlist(
            disponivel=lambda: True,
            painel=painel_noticias,
            detectar_pendencias=lambda: [_ArquivoNoticiaFake("n")],
        )
        resumo = RecursosResumoWatchlist(
            disponivel=lambda: True,
            detectar_pendencias=lambda ticker: PendenciasDocumentos(
                documentos=(_ArquivoNoticiaFake("d"),)
            ),
            painel=MagicMock(),
        )

        executar_atualizacao_watchlist(
            _CtxFake(),
            ["PETR4"],
            _REFERENCIA,
            aquisicao_documentos=_DocumentosFake(),
            resumo=resumo,
            noticias=noticias_res,
            selecao=SelecaoAtualizarTudo(
                documentos=False, noticias=False, resumos=True
            ),
        )

        assert ordem == ["documentos", "noticias"]

    def test_anuncia_noticias_antes_da_aquisicao(self):
        ctx = _CtxFake()
        progressos_no_inicio: list[str] = []

        class _NoticiasObservado(_NoticiasAquisicaoFake):
            def adquirir(
                self, reference_date, progress=None, cancel_token=None
            ):
                progressos_no_inicio.extend(
                    p["detalhe"] for p in ctx.progressos
                )
                return super().adquirir(
                    reference_date, progress, cancel_token
                )

        executar_atualizacao_watchlist(
            ctx,
            ["PETR4"],
            _REFERENCIA,
            aquisicao_documentos=_DocumentosFake(),
            aquisicao_noticias=_NoticiasObservado(),
            selecao=SelecaoAtualizarTudo(
                documentos=False, noticias=True
            ),
        )
        assert any(
            "Atualizando notícias — consultando fontes…" in d
            for d in progressos_no_inicio
        )

    def test_cota_no_resumo_noticias_interrompe_e_preserva(self, monkeypatch):
        def executar_resumos(ctx, painel, arquivos, **kwargs):
            ctx.resultado(valor=(object(), None), dados=arquivos[0])
            ctx.erro(LLMRateLimitError("cota"))
            return ResultadoResumos()

        monkeypatch.setattr(job, "executar_resumos", executar_resumos)
        noticias_res = RecursosNoticiasWatchlist(
            disponivel=lambda: True,
            painel=MagicMock(),
            detectar_pendencias=lambda: [
                _ArquivoNoticiaFake("a"),
                _ArquivoNoticiaFake("b"),
            ],
        )

        resultado = executar_atualizacao_watchlist(
            _CtxFake(),
            ["PETR4"],
            _REFERENCIA,
            aquisicao_documentos=_DocumentosFake(),
            noticias=noticias_res,
            selecao=SelecaoAtualizarTudo(
                documentos=False, noticias=False, resumos=True
            ),
        )

        assert resultado.resumo_noticias is not None
        assert resultado.resumo_noticias.cota_esgotada is True
        assert resultado.resumo_noticias.resumidos == 1
        assert "cota da I.A. esgotada" in mensagem_lote_documentos(resultado)[0]

    def test_cancelamento_no_resumo_noticias_interrompe_e_preserva(self, monkeypatch):
        ctx = _CtxFake()

        def executar_resumos(progresso, painel, arquivos, **kwargs):
            progresso.resultado(valor=(object(), None), dados=arquivos[0])
            ctx.token.request()
            return ResultadoResumos()

        monkeypatch.setattr(job, "executar_resumos", executar_resumos)
        noticias_res = RecursosNoticiasWatchlist(
            disponivel=lambda: True,
            painel=MagicMock(),
            detectar_pendencias=lambda: [_ArquivoNoticiaFake("a")],
        )

        resultado = executar_atualizacao_watchlist(
            ctx,
            ["PETR4"],
            _REFERENCIA,
            aquisicao_documentos=_DocumentosFake(),
            noticias=noticias_res,
            selecao=SelecaoAtualizarTudo(
                documentos=False, noticias=False, resumos=True
            ),
        )

        assert resultado.resumo_noticias is not None
        assert resultado.resumo_noticias.cancelado is True
        assert resultado.resumo_noticias.resumidos == 1

    def test_nao_conclusivos_noticias_sao_contabilizados_sem_dialogo(self, monkeypatch):
        def executar_resumos(ctx, painel, arquivos, **kwargs):
            ctx.resultado(valor=(object(), None), dados=arquivos[0])
            return ResultadoResumos(parciais=[object(), object()])

        monkeypatch.setattr(job, "executar_resumos", executar_resumos)
        noticias_res = RecursosNoticiasWatchlist(
            disponivel=lambda: True,
            painel=MagicMock(),
            detectar_pendencias=lambda: [_ArquivoNoticiaFake("a")],
        )

        resultado = executar_atualizacao_watchlist(
            _CtxFake(),
            ["PETR4"],
            _REFERENCIA,
            aquisicao_documentos=_DocumentosFake(),
            noticias=noticias_res,
            selecao=SelecaoAtualizarTudo(
                documentos=False, noticias=False, resumos=True
            ),
        )

        assert resultado.total_nao_conclusivos_noticias == 2
        assert "2 não conclusivo(s)" in mensagem_lote_documentos(resultado)[0]


class TestMensagemNoticias:
    def test_noticias_adquiridas_e_sem_novidades(self):
        lote = ResultadoLoteDocumentos(
            noticias=ResultadoNoticiasWatchlist(adquiridos=3)
        )
        mensagem, _ = mensagem_lote_documentos(lote)
        assert "Notícias: 3 adquirida(s)" in mensagem
        vazio = ResultadoLoteDocumentos(
            noticias=ResultadoNoticiasWatchlist(adquiridos=0)
        )
        assert "Notícias: sem novidades" in mensagem_lote_documentos(vazio)[0]

    def test_noticias_falha_e_cancelamento(self):
        falha = ResultadoLoteDocumentos(
            noticias=ResultadoNoticiasWatchlist(adquiridos=1, falha=True)
        )
        texto, icone = mensagem_lote_documentos(falha)
        assert "falha" in texto and icone == "⚠"
        cancelado = ResultadoLoteDocumentos(
            noticias=ResultadoNoticiasWatchlist(adquiridos=1, cancelado=True)
        )
        texto, icone = mensagem_lote_documentos(cancelado)
        assert "Notícias interrompidas" in texto and icone == "⚠"

    def test_resumo_noticias_interrompido_e_falhas(self):
        cota = ResultadoLoteDocumentos(
            resumo_noticias=ResultadoResumoNoticias(
                resumidos=1, cota_esgotada=True
            )
        )
        texto, icone = mensagem_lote_documentos(cota)
        assert "Resumos de notícias interrompidos: cota da I.A. esgotada" in texto
        assert icone == "⚠"
        falhas = ResultadoLoteDocumentos(
            resumo_noticias=ResultadoResumoNoticias(resumidos=1, falhas=2)
        )
        texto, icone = mensagem_lote_documentos(falhas)
        assert "2 falha(s)" in texto and icone == "⚠"


class TestPendenciasNoticiasHeadless:
    def test_ordena_por_categoria_e_data_e_exclui_sem_texto(self, tmp_path):
        from flowscope.application.noticias.catalogo import (
            ConsultarCatalogoNoticiasUseCase,
        )
        from flowscope.domain.documents.entities import (
            AnoDocumentos,
            CatalogoTicker,
            CategoriaDocumentos,
            MesDocumentos,
        )
        from flowscope.domain.noticias import (
            SECAO_CENSURAS,
            SECAO_CONDICOES,
            SECAO_PROGRAMAS,
            CatalogoNoticias,
            NoticiaArquivo,
            SecaoNoticias,
        )
        from flowscope.presentation.noticias_lote import PainelNoticiasHeadless

        def _arquivo(nome, secao, ordinal, categoria="c"):
            caminho = tmp_path / f"{nome}.html"
            caminho.write_text("<html><body>texto</body></html>", encoding="utf-8")
            return NoticiaArquivo(
                ticker="NOTICIAS",
                ano=2026,
                mes=9,
                categoria=categoria,
                nome=nome,
                tipo="html",
                caminho=caminho,
                secao=secao,
                data_ordinal=ordinal,
            )

        arquivos = [
            _arquivo("cond_antiga", SECAO_CONDICOES, 10),
            _arquivo("cond_nova", SECAO_CONDICOES, 20),
            _arquivo("censura", SECAO_CENSURAS, 5),
            _arquivo("programa", SECAO_PROGRAMAS, 30),
        ]

        class _CatalogoFake:
            def secoes(self):
                catalogo = CatalogoTicker(
                    "Notícias",
                    (
                        AnoDocumentos(
                            2026,
                            (
                                MesDocumentos(
                                    9,
                                    (
                                        CategoriaDocumentos(
                                            "c", tuple(arquivos)
                                        ),
                                    ),
                                ),
                            ),
                        ),
                    ),
                )
                return CatalogoNoticias(
                    "Notícias",
                    (SecaoNoticias("Geral", catalogo),),
                )

        class _SummaryFake:
            def chave(self, arquivo):
                return arquivo.nome

            def precisa_resumo_ausente(self, arquivo, *, sem_texto):
                return not sem_texto and arquivo.long_summary is None

        class _TextStoreFake:
            def textos(self, ticker):
                return {"cond_antiga": "   "}

        painel = PainelNoticiasHeadless(
            _CatalogoFake(), _SummaryFake(), _TextStoreFake()
        )
        nomes = [a.nome for a in painel.pendentes_ordenados()]
        assert nomes == ["censura", "cond_nova", "programa"]
