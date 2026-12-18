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
    ResultadoResumoTicker,
    mensagem_lote_documentos,
)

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
        )
        assert mapa.chamadas == ["PETR4"]
        assert resultado.mapa_cota_esgotada is True

    def test_mensagem_agregada_inclui_mapas(self):
        from flowscope.application.mapa_mental.modelos import ResultadoMapa, StatusMapa

        resultado = ResultadoLoteDocumentos(
            mapas={"PETR4": ResultadoMapa("PETR4", StatusMapa.ATUALIZADO)}
        )
        mensagem, icone = mensagem_lote_documentos(resultado)
        assert "Mapas mentais: 1 atualizado(s)" in mensagem
        assert icone == "✓"
