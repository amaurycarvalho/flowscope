"""Testes do núcleo headless compartilhado de pendências e resumo."""

from pathlib import Path
from types import SimpleNamespace

from flowscope.application.resumo_documento import ResumoDocumento
from flowscope.domain.documents import DocumentoArquivo
from flowscope.presentation.documentos_lote import (
    PainelDocumentosHeadless,
    detectar_pendencias_documentos,
)


def _arquivo(nome: str, *, long_summary: str | None = None) -> DocumentoArquivo:
    return DocumentoArquivo(
        ticker="PETR4",
        ano=2026,
        mes=2,
        categoria="Fato Relevante",
        nome=nome,
        tipo="pdf",
        caminho=Path("/cache") / nome,
        long_summary=long_summary,
    )


class _CatalogoFake:
    def __init__(self, arquivos: list[DocumentoArquivo]) -> None:
        self._arquivos = arquivos
        self.chamadas: list[str] = []

    def executar(self, ticker: str) -> SimpleNamespace:
        self.chamadas.append(ticker)
        categoria = SimpleNamespace(arquivos=self._arquivos)
        mes = SimpleNamespace(categorias=[categoria])
        ano = SimpleNamespace(meses=[mes])
        return SimpleNamespace(anos=[ano])


class _SummaryFake:
    def __init__(self) -> None:
        self.persistidos: list[tuple[DocumentoArquivo, ResumoDocumento]] = []

    def chave(self, arquivo: DocumentoArquivo) -> str:
        return arquivo.nome

    def precisa_resumo_ausente(
        self, arquivo: DocumentoArquivo, *, sem_texto: bool
    ) -> bool:
        if sem_texto:
            return False
        resumo = arquivo.long_summary
        return resumo is None or not resumo.rstrip().endswith((".", "!", "?"))

    def gerar_estrito(
        self, arquivo: DocumentoArquivo, texto: str
    ) -> ResumoDocumento:
        return ResumoDocumento("curto", "longo")

    def persistir(
        self, arquivo: DocumentoArquivo, resumo: ResumoDocumento
    ) -> None:
        self.persistidos.append((arquivo, resumo))

    def gerar_e_persistir(
        self, arquivo: DocumentoArquivo, texto: str
    ) -> ResumoDocumento:
        resumo = self.gerar_estrito(arquivo, texto)
        self.persistir(arquivo, resumo)
        return resumo


class _TextStoreFake:
    def __init__(self, textos: dict[str, str]) -> None:
        self._textos = textos

    def textos(self, ticker: str) -> dict[str, str]:
        return self._textos

    def obter(self, ticker: str, chave: str) -> str | None:
        return self._textos.get(chave)

    def salvar(self, ticker: str, chave: str, texto: str) -> None:
        self._textos[chave] = texto


class _GuidanceFake:
    def __init__(self, pendentes: list[DocumentoArquivo]) -> None:
        self._pendentes = pendentes

    def estado_arvore(self, ticker: str, arquivos: list[DocumentoArquivo]):
        return self._pendentes, []


class _InferenciaFake:
    def __init__(self, pendentes: set[str]) -> None:
        self._pendentes = pendentes

    def precisa_inferencia(self, ticker: str) -> bool:
        return ticker in self._pendentes


class TestDetectarPendenciasDocumentos:
    def test_une_resumo_ausente_truncado_e_guidance_excluindo_sem_texto(self):
        sem_resumo = _arquivo("sem_resumo.pdf")
        truncado = _arquivo("truncado.pdf", long_summary="resumo cortado")
        sem_texto = _arquivo("sem_texto.pdf", long_summary="cortado")
        guidance = _arquivo("guidance.pdf", long_summary="resumo completo.")
        completo = _arquivo("completo.pdf", long_summary="resumo completo.")
        catalogo = _CatalogoFake([sem_resumo, truncado, sem_texto, guidance, completo])
        summary = _SummaryFake()
        store = _TextStoreFake({"sem_texto.pdf": "   "})

        pendencias = detectar_pendencias_documentos(
            catalogo_use_case=catalogo,
            summary_service=summary,
            text_store=store,
            guidance_service=_GuidanceFake([guidance]),
            inferencia=_InferenciaFake(set()),
            ticker="PETR4",
        )

        assert pendencias.documentos == (sem_resumo, truncado, guidance)
        assert pendencias.inferencia_pendente is False
        assert pendencias.vazia is False
        assert catalogo.chamadas == ["PETR4"]

    def test_somente_inferencia_pendente_nao_e_vazia(self):
        completo = _arquivo("completo.pdf", long_summary="resumo completo.")
        pendencias = detectar_pendencias_documentos(
            catalogo_use_case=_CatalogoFake([completo]),
            summary_service=_SummaryFake(),
            text_store=_TextStoreFake({}),
            inferencia=_InferenciaFake({"PETR4"}),
            ticker="PETR4",
        )

        assert pendencias.documentos == ()
        assert pendencias.inferencia_pendente is True
        assert pendencias.vazia is False

    def test_sem_catalogo_errors_de_guidance_e_inferencia_sao_tolerados(self):
        class _GuidanceQuebrada:
            def estado_arvore(self, ticker, arquivos):
                raise RuntimeError("ledger")

        class _InferenciaQuebrada:
            def precisa_inferencia(self, ticker):
                raise RuntimeError("cache")

        arquivo = _arquivo("completo.pdf", long_summary="resumo completo.")
        pendencias = detectar_pendencias_documentos(
            catalogo_use_case=_CatalogoFake([arquivo]),
            summary_service=_SummaryFake(),
            text_store=_TextStoreFake({}),
            guidance_service=_GuidanceQuebrada(),
            inferencia=_InferenciaQuebrada(),
            ticker="PETR4",
        )

        assert pendencias.vazia is True


class TestPainelDocumentosHeadless:
    def test_gerar_e_persistir_delega_para_servico_de_resumo(self):
        summary = _SummaryFake()
        painel = PainelDocumentosHeadless(
            summary, _TextStoreFake({})
        )
        arquivo = _arquivo("doc.pdf")

        resumo = painel.gerar_e_persistir(arquivo, "texto do documento")

        assert resumo == ResumoDocumento("curto", "longo")
        assert summary.persistidos == [(arquivo, resumo)]
        assert painel.persistir_no_lote() is True

    def test_texto_cacheado_usa_chave_do_resumo(self):
        summary = _SummaryFake()
        painel = PainelDocumentosHeadless(
            summary, _TextStoreFake({"doc.pdf": "texto salvo"})
        )

        assert painel.texto_cacheado(_arquivo("doc.pdf")) == "texto salvo"
