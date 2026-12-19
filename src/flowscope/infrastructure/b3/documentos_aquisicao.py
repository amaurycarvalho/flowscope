"""Aquisição sob demanda dos documentos de um ticker.

Escolhe a fonte pelo tipo do ativo: FIIs usam documentos relevantes e informe
mensal; ações e BDRs usam material facts (fatos relevantes e assembleias),
baixados do visualizador da CVM. Toda falha é tolerada, resultando em cache
vazio em vez de erro.
"""

import logging
from calendar import monthrange
from collections.abc import Callable
from datetime import date

from flowscope.application.cancellation import (
    CancellationToken,
    OperacaoCancelada,
)
from flowscope.application.documentos.aquisicao import ResultadoAquisicao
from flowscope.domain.structured import (
    CategoriaMaterialFact,
    DocumentoMaterialFact,
)
from flowscope.infrastructure.b3.bdr.documents import id_protocolo
from flowscope.infrastructure.b3.documentos_relevantes import (
    DocumentosRelevantesProvider,
)
from flowscope.infrastructure.b3.funds_client import B3FundosClient
from flowscope.infrastructure.b3.informe_mensal_cache import (
    InformeMensalArquivoProvider,
)
from flowscope.infrastructure.b3.reports_repository import _informes_aplicaveis
from flowscope.infrastructure.cache import CacheManager
from flowscope.infrastructure.cvm.pdf import baixar_pdf_cvm
from flowscope.infrastructure.download_resiliente import (
    CircuitoHosts,
    chamar_com_opcoes,
)
from flowscope.infrastructure.fii.fundamentus.normalizers import para_data

logger = logging.getLogger("flowscope")

#: Janela de meses consultada para documentos relevantes, material facts e informe.
_MESES_DOCUMENTOS = 12

#: Tipo de relatório estruturado de informe mensal.
_TIPO_INFORME_MENSAL = 40

#: Categorias de material facts adquiridas e o slug de pasta correspondente.
_CATEGORIAS_MATERIAL_FACT: tuple[tuple[CategoriaMaterialFact, str], ...] = (
    (CategoriaMaterialFact.FATOS_RELEVANTES, "fato-relevante"),
    (CategoriaMaterialFact.ASSEMBLEIAS, "assembleia"),
)


class AquisicaoDocumentos:
    """Adquire e cacheia os documentos de um ticker conforme o tipo do ativo."""

    def __init__(
        self: "AquisicaoDocumentos",
        client: B3FundosClient | None = None,
        documentos: DocumentosRelevantesProvider | None = None,
        informes: InformeMensalArquivoProvider | None = None,
        cache: CacheManager | None = None,
        baixar_cvm: Callable[[str], bytes | None] | None = None,
    ) -> None:
        """Inicializa o orquestrador com cliente, provedores e download da CVM."""
        self._client = client or B3FundosClient(cache=cache)
        self._documentos = documentos or DocumentosRelevantesProvider(
            client=self._client, cache=cache
        )
        self._informes = informes or InformeMensalArquivoProvider(
            client=self._client, cache=cache
        )
        self._baixar_cvm = baixar_cvm or baixar_pdf_cvm

    def adquirir(
        self: "AquisicaoDocumentos",
        ticker: str,
        reference_date: date,
        progress: Callable[[int, int, str], None] | None = None,
        cancel_token: CancellationToken | None = None,
        *,
        circuito: CircuitoHosts | None = None,
    ) -> ResultadoAquisicao:
        """Adquire os documentos do ticker conforme o tipo, tolerando falhas.

        ``progress``, quando informado, recebe ``(atual, total, rótulo)`` a
        cada documento processado. ``cancel_token``, quando informado, é
        observado no topo de cada unidade de trabalho, interrompendo a
        aquisição pela via de :class:`OperacaoCancelada`. Retorna o desfecho
        com a contagem de itens novos, reutilizados do cache e falhos.
        """
        chave = (ticker or "").strip().upper()
        if not chave:
            return ResultadoAquisicao()
        circuito = circuito if circuito is not None else CircuitoHosts()
        id_fnet = self._client.resolver_ticker(chave)
        if id_fnet:
            return self._adquirir_fii(
                chave,
                id_fnet,
                reference_date,
                progress,
                cancel_token,
                circuito=circuito,
            )
        code_cvm = self._client.resolver_code_cvm(chave)
        if code_cvm:
            return self._adquirir_acao(
                chave,
                code_cvm,
                reference_date,
                progress,
                cancel_token,
                circuito=circuito,
            )
        return ResultadoAquisicao()

    def _adquirir_fii(
        self: "AquisicaoDocumentos",
        ticker: str,
        id_fnet: str,
        reference_date: date,
        progress: Callable[[int, int, str], None] | None = None,
        cancel_token: CancellationToken | None = None,
        *,
        circuito: CircuitoHosts | None = None,
    ) -> ResultadoAquisicao:
        """Adquire documentos relevantes e o informe mensal de um FII."""
        inicio = _subtrair_meses(reference_date, _MESES_DOCUMENTOS)
        itens = self._listar_documentos_relevantes(
            ticker, id_fnet, inicio, reference_date
        )
        informe = self._selecionar_informe(ticker, id_fnet, reference_date)
        unidades: list[tuple[str, dict]] = [
            ("relevante", item) for item in itens
        ]
        if informe is not None:
            unidades.append(("informe", informe))
        total = len(unidades)
        self._reportar(progress, 0, total, ticker)
        resultado = ResultadoAquisicao()
        falhos: list[tuple[str, dict]] = []
        for atual, (tipo, item) in enumerate(unidades, start=1):
            self._verificar_cancelamento(cancel_token)
            parcial = self._persistir_unidade_fii(
                ticker,
                id_fnet,
                tipo,
                item,
                cancel_token=cancel_token,
                circuito=circuito,
                sondagem=False,
            )
            resultado = resultado + parcial
            if parcial.falhas:
                falhos.append((tipo, item))
            self._reportar(progress, atual, total, ticker)
        return self._retentar_unidades_fii(
            ticker,
            id_fnet,
            falhos,
            resultado,
            cancel_token,
            circuito,
        )

    def _persistir_unidade_fii(
        self: "AquisicaoDocumentos",
        ticker: str,
        id_fnet: str,
        tipo: str,
        item: dict,
        *,
        cancel_token: CancellationToken | None,
        circuito: CircuitoHosts | None,
        sondagem: bool,
    ) -> ResultadoAquisicao:
        """Persista uma unidade de FII (documento relevante ou informe)."""
        if tipo == "informe":
            return self._persistir_informe(
                ticker,
                item,
                cancel_token=cancel_token,
                circuito=circuito,
                sondagem=sondagem,
            )
        return self._persistir_documento_relevante(
            ticker,
            id_fnet,
            item,
            cancel_token=cancel_token,
            circuito=circuito,
            sondagem=sondagem,
        )

    def _retentar_unidades_fii(
        self: "AquisicaoDocumentos",
        ticker: str,
        id_fnet: str,
        falhos: list[tuple[str, dict]],
        resultado: ResultadoAquisicao,
        cancel_token: CancellationToken | None,
        circuito: CircuitoHosts | None,
    ) -> ResultadoAquisicao:
        """Faz uma única passada final pelos documentos de FII que falharam."""
        for tipo, item in falhos:
            self._verificar_cancelamento(cancel_token)
            novo = self._persistir_unidade_fii(
                ticker,
                id_fnet,
                tipo,
                item,
                cancel_token=cancel_token,
                circuito=circuito,
                sondagem=True,
            )
            resultado = _ajustar_falha(resultado, novo)
        return resultado

    def _listar_documentos_relevantes(
        self: "AquisicaoDocumentos",
        ticker: str,
        id_fnet: str,
        inicio: date,
        reference_date: date,
    ) -> list[dict]:
        """Lista os documentos relevantes do FII, tolerando falha."""
        try:
            return self._client.listar_todos_documentos_relevantes(
                id_fnet, inicio, reference_date
            )
        except Exception:  # falha de listagem isolada por fonte
            logger.warning(
                "Falha ao listar documentos relevantes de %s",
                ticker,
                exc_info=True,
            )
            return []

    def _persistir_documento_relevante(
        self: "AquisicaoDocumentos",
        ticker: str,
        id_fnet: str,
        item: dict,
        *,
        cancel_token: CancellationToken | None = None,
        circuito: CircuitoHosts | None = None,
        sondagem: bool = False,
    ) -> ResultadoAquisicao:
        """Baixa e grava um documento relevante, contabilizando o desfecho."""
        url = str(item.get("urlViewerFundosNet") or "")
        reutilizado = (
            bool(url)
            and self._documentos.caminho_registrado(ticker, url) is not None
        )
        try:
            persistido = (
                chamar_com_opcoes(
                    self._documentos.persistir,
                    ticker,
                    id_fnet,
                    item,
                    circuito=circuito,
                    cancelar=self._cancelador(cancel_token),
                    sondagem=sondagem,
                )
                is not None
            )
        except OperacaoCancelada:
            raise
        except Exception:  # falha isolada por documento
            logger.warning(
                "Falha ao adquirir documento relevante de %s",
                ticker,
                exc_info=True,
            )
            return ResultadoAquisicao(falhas=1)
        if not persistido:
            return ResultadoAquisicao(falhas=1)
        if reutilizado:
            return ResultadoAquisicao(reutilizados=1)
        return ResultadoAquisicao(novos=1)

    def _selecionar_informe(
        self: "AquisicaoDocumentos",
        ticker: str,
        id_fnet: str,
        reference_date: date,
    ) -> dict | None:
        """Seleciona o informe mensal mais recente aplicável do FII."""
        inicio = _subtrair_meses(reference_date, _MESES_DOCUMENTOS)
        try:
            documentos = self._client.listar_documentos(
                id_fnet,
                inicio,
                reference_date,
                _TIPO_INFORME_MENSAL,
                tolerante=False,
            )
        except Exception:  # indisponibilidade distinta de ausência
            logger.warning(
                "Falha ao listar informes mensais de %s", ticker, exc_info=True
            )
            return None
        candidatos = _informes_aplicaveis(documentos, reference_date)
        if not candidatos:
            return None
        return max(candidatos, key=lambda item: item[0])[1]

    def _persistir_informe(
        self: "AquisicaoDocumentos",
        ticker: str,
        documento: dict,
        *,
        cancel_token: CancellationToken | None = None,
        circuito: CircuitoHosts | None = None,
        sondagem: bool = False,
    ) -> ResultadoAquisicao:
        """Grava o informe mensal selecionado, contabilizando o desfecho."""
        url = str(documento.get("urlViewerFundosNet") or "")
        reutilizado = (
            bool(url)
            and self._informes.caminho_registrado(ticker, url) is not None
        )
        try:
            persistido = (
                chamar_com_opcoes(
                    self._informes.persistir,
                    ticker,
                    documento,
                    circuito=circuito,
                    cancelar=self._cancelador(cancel_token),
                    sondagem=sondagem,
                )
                is not None
            )
        except OperacaoCancelada:
            raise
        except Exception:  # falha isolada de gravação
            logger.warning(
                "Falha ao persistir informe mensal de %s",
                ticker,
                exc_info=True,
            )
            return ResultadoAquisicao(falhas=1)
        if not persistido:
            return ResultadoAquisicao(falhas=1)
        if reutilizado:
            return ResultadoAquisicao(reutilizados=1)
        return ResultadoAquisicao(novos=1)

    def _adquirir_acao(
        self: "AquisicaoDocumentos",
        ticker: str,
        code_cvm: str,
        reference_date: date,
        progress: Callable[[int, int, str], None] | None = None,
        cancel_token: CancellationToken | None = None,
        *,
        circuito: CircuitoHosts | None = None,
    ) -> ResultadoAquisicao:
        """Adquire os material facts de uma ação ou BDR."""
        inicio = _subtrair_meses(reference_date, _MESES_DOCUMENTOS)
        documentos: list[tuple[DocumentoMaterialFact, str]] = []
        for categoria, slug in _CATEGORIAS_MATERIAL_FACT:
            for documento in self._listar_material_facts(
                ticker, code_cvm, categoria, inicio, reference_date
            ):
                documentos.append((documento, slug))
        total = len(documentos)
        self._reportar(progress, 0, total, ticker)
        resultado = ResultadoAquisicao()
        falhos: list[tuple[DocumentoMaterialFact, str]] = []
        for atual, (documento, slug) in enumerate(documentos, start=1):
            self._verificar_cancelamento(cancel_token)
            parcial = self._persistir_material_fact(
                ticker,
                documento,
                slug,
                reference_date,
                cancel_token=cancel_token,
                circuito=circuito,
                sondagem=False,
            )
            resultado = resultado + parcial
            if parcial.falhas:
                falhos.append((documento, slug))
            self._reportar(progress, atual, total, ticker)
        return self._retentar_material_facts(
            ticker,
            falhos,
            resultado,
            reference_date,
            cancel_token,
            circuito,
        )

    def _retentar_material_facts(
        self: "AquisicaoDocumentos",
        ticker: str,
        falhos: list[tuple[DocumentoMaterialFact, str]],
        resultado: ResultadoAquisicao,
        reference_date: date,
        cancel_token: CancellationToken | None,
        circuito: CircuitoHosts | None,
    ) -> ResultadoAquisicao:
        """Faz uma única passada final pelos material facts que falharam."""
        for documento, slug in falhos:
            self._verificar_cancelamento(cancel_token)
            novo = self._persistir_material_fact(
                ticker,
                documento,
                slug,
                reference_date,
                cancel_token=cancel_token,
                circuito=circuito,
                sondagem=True,
            )
            resultado = _ajustar_falha(resultado, novo)
        return resultado

    @staticmethod
    def _verificar_cancelamento(
        cancel_token: CancellationToken | None,
    ) -> None:
        """Propaga o cancelamento solicitado, quando há token."""
        if cancel_token is not None:
            cancel_token.raise_if_cancelled()

    @staticmethod
    def _cancelador(
        cancel_token: CancellationToken | None,
    ) -> Callable[[], None] | None:
        """Deriva o callback de cancelamento entregue ao download."""
        if cancel_token is None:
            return None
        return cancel_token.raise_if_cancelled

    @staticmethod
    def _reportar(
        progress: Callable[[int, int, str], None] | None,
        current: int,
        total: int,
        ticker: str,
    ) -> None:
        """Notifica o progresso da aquisição, quando há callback."""
        if progress is None:
            return
        if total > 0:
            label = f"⏳ Documentos de {ticker} ({current}/{total})"
        else:
            label = f"⏳ Documentos de {ticker}..."
        progress(current, total, label)

    def _listar_material_facts(
        self: "AquisicaoDocumentos",
        ticker: str,
        code_cvm: str,
        categoria: CategoriaMaterialFact,
        inicio: date,
        reference_date: date,
    ) -> list[DocumentoMaterialFact]:
        """Lista os material facts de uma categoria, tolerando falha."""
        try:
            return self._client.listar_fatos_relevantes(
                code_cvm, categoria, inicio, reference_date, ticker=ticker
            )
        except Exception:  # falha de listagem isolada por categoria
            logger.warning(
                "Falha ao listar material facts de %s", ticker, exc_info=True
            )
            return []

    def _persistir_material_fact(
        self: "AquisicaoDocumentos",
        ticker: str,
        documento: DocumentoMaterialFact,
        slug: str,
        reference_date: date,
        *,
        cancel_token: CancellationToken | None = None,
        circuito: CircuitoHosts | None = None,
        sondagem: bool = False,
    ) -> ResultadoAquisicao:
        """Baixa e grava o PDF de um material fact, contabilizando o desfecho."""
        url = documento.url_documento or ""
        protocolo = id_protocolo(url)
        if protocolo is None:
            return ResultadoAquisicao(falhas=1)
        if self._documentos.caminho_registrado(ticker, url) is not None:
            return ResultadoAquisicao(reutilizados=1)
        referencia = _data_documento(documento.data_referencia, reference_date)
        cache = self._documentos.cache
        caminho = cache.caminho(ticker, referencia, slug, protocolo)
        # Reaproveita o arquivo em cache antes de qualquer download.
        if cache.existe(ticker, referencia, slug, protocolo):
            self._documentos.registrar_url(ticker, url, caminho)
            return ResultadoAquisicao(reutilizados=1)
        # A falha de um documento é isolada: o download devolve None e a
        # passada final de retentativa tenta esse documento uma única vez.
        conteudo = self._baixar_material_fact(
            ticker,
            protocolo,
            cancel_token=cancel_token,
            circuito=circuito,
            sondagem=sondagem,
        )
        if conteudo is None:
            return ResultadoAquisicao(falhas=1)
        return self._gravar_material_fact(
            ticker,
            url,
            referencia,
            slug,
            protocolo,
            conteudo,
        )

    def _baixar_material_fact(
        self: "AquisicaoDocumentos",
        ticker: str,
        protocolo: str,
        *,
        cancel_token: CancellationToken | None,
        circuito: CircuitoHosts | None,
        sondagem: bool,
    ) -> bytes | None:
        """Baixa o PDF do material fact, tolerando falha isolada."""
        try:
            conteudo = chamar_com_opcoes(
                self._baixar_cvm,
                protocolo,
                cancelar=self._cancelador(cancel_token),
                circuito=circuito,
                sondagem=sondagem,
            )
        except OperacaoCancelada:
            raise
        except Exception:  # falha de rede isolada por documento
            logger.warning(
                "Falha ao baixar material fact %s de %s",
                protocolo,
                ticker,
                exc_info=True,
            )
            return None
        if not isinstance(conteudo, (bytes, bytearray)) or not conteudo:
            return None
        return bytes(conteudo)

    def _gravar_material_fact(
        self: "AquisicaoDocumentos",
        ticker: str,
        url: str,
        referencia: date,
        slug: str,
        protocolo: str,
        conteudo: bytes,
    ) -> ResultadoAquisicao:
        """Deduplica, grava e registra a URL de um material fact baixado."""
        cache = self._documentos.cache
        caminho = cache.caminho(ticker, referencia, slug, protocolo)
        dedup = self._documentos.deduplicacao(ticker)
        gravado, canonico = dedup.processar_e_resolver(
            conteudo,
            caminho,
            lambda dados: cache.gravar(
                ticker, referencia, slug, protocolo, dados
            ),
        )
        if canonico is None:
            return ResultadoAquisicao(falhas=1)
        caminho_canonico = self._documentos.cache_root / canonico
        if not caminho_canonico.is_file():
            return ResultadoAquisicao(falhas=1)
        # Registra a URL mesmo quando o conteúdo foi descartado por duplicidade,
        # apontando para o arquivo canônico já existente. Assim, uma nova
        # aquisição reutiliza o documento sem baixá-lo novamente.
        self._documentos.registrar_url(ticker, url, caminho_canonico)
        if gravado:
            return ResultadoAquisicao(novos=1)
        return ResultadoAquisicao(reutilizados=1)


def _ajustar_falha(
    resultado: ResultadoAquisicao, novo: ResultadoAquisicao
) -> ResultadoAquisicao:
    """Substitui a falha da primeira passada pelo sucesso da retentativa.

    Quando a retentativa também falha, o item mantém a única falha já
    contabilizada.
    """
    if novo.falhas:
        return resultado
    return resultado + ResultadoAquisicao(
        novos=novo.novos,
        reutilizados=novo.reutilizados,
        falhas=-1,
    )


def _data_documento(texto: object, fallback: date) -> date:
    """Interpreta a data de referência do documento, ou usa o fallback."""
    if texto:
        iso = _data_iso(texto)
        if iso is not None:
            return iso
        convertida = para_data(str(texto))
        if convertida is not None:
            return convertida
    return fallback


def _data_iso(valor: object) -> date | None:
    """Interpreta uma data ISO (com ou sem horário) como ``date``."""
    if not valor:
        return None
    try:
        return date.fromisoformat(str(valor)[:10])
    except ValueError:
        return None


def _subtrair_meses(data: date, meses: int) -> date:
    """Subtrai um número de meses de uma data, ajustando o dia ao mês."""
    total = data.year * 12 + (data.month - 1) - meses
    ano, mes = divmod(total, 12)
    dia = min(data.day, monthrange(ano, mes + 1)[1])
    return date(ano, mes + 1, dia)
