"""Provider de dividendos de BDR como fonte secundária.

Implementa a porta ``DividendHistoryProvider`` e a extensão ``obter_dados_bdr``
que também devolve o caminho do cache de PDFs e a identidade fiscal
(depositário, empresa e ISIN) extraída dos avisos aos acionistas.
"""

import logging
from collections.abc import Callable
from dataclasses import replace
from datetime import date
from pathlib import Path

from flowscope.application.deduplicacao import DeduplicacaoConteudo
from flowscope.application.market_ports import (
    MarketProventosPort,
    MarketSourceGate,
)
from flowscope.domain.bdr import AvisoBdr, DadosBdr, DividendoBdr
from flowscope.domain.fii.dividends import (
    DividendoConsolidado,
    consolidar_dividendos,
)
from flowscope.domain.market import DOMINIO_MERCADO
from flowscope.infrastructure.b3.bdr.cache import PdfCache
from flowscope.infrastructure.b3.bdr.client import BdrClient
from flowscope.infrastructure.b3.bdr.constants import MESES_JANELA, PASTA_CACHE
from flowscope.infrastructure.b3.bdr.news import listar_avisos
from flowscope.infrastructure.b3.bdr.parser import (
    parse_dividendos,
    parse_identidade,
)
from flowscope.infrastructure.b3.bdr.provider_sqlite import (
    dados_bdr_sqlite,
    data_aviso,
    persistir_evento_bdr,
)
from flowscope.infrastructure.b3.bdr.text import extrair_texto
from flowscope.infrastructure.b3.fund_repository import B3FundRepository
from flowscope.infrastructure.cache import CacheManager
from flowscope.infrastructure.content_hashes import (
    deduplicacao_documentos,
    raiz_cache,
)
from flowscope.infrastructure.cvm.companhias_estrangeiras import (
    CvmCompanhiaEstrangeiraSource,
)

logger = logging.getLogger("flowscope")

#: Assinatura do extrator de texto de PDF.
ExtratorTexto = Callable[[bytes], str]


class BdrDividendProvider:
    """Fornece dividendos e identidade fiscal de BDRs a partir do Plantão B3."""

    def __init__(
        self: "BdrDividendProvider",
        client: BdrClient | None = None,
        cache_dir: Path | None = None,
        cache: CacheManager | None = None,
        extractor: ExtratorTexto | None = None,
        meses: int = MESES_JANELA,
        dedup_factory: Callable[[str], DeduplicacaoConteudo] | None = None,
        fund_repository: B3FundRepository | None = None,
        b3_repository: B3FundRepository | None = None,
        cvm_source: CvmCompanhiaEstrangeiraSource | None = None,
        companhias_estrangeiras: CvmCompanhiaEstrangeiraSource | None = None,
        cnpj_resolver: Callable[[str], str | None] | None = None,
        *,
        proventos_port: MarketProventosPort | None = None,
        gate: MarketSourceGate | None = None,
    ) -> None:
        """Inicializa o provider com o cliente, o cache e o extrator de texto."""
        self._client = client or BdrClient()
        base = (
            Path(cache_dir)
            if cache_dir is not None
            else (cache or CacheManager()).get_cache_dir() / PASTA_CACHE
        )
        self._pdf_cache = PdfCache(base)
        self._cache = cache
        self._extractor = extractor or extrair_texto
        self._meses = meses
        self._cache_root = raiz_cache(base)
        self._dedup_factory = dedup_factory or (
            lambda ticker: deduplicacao_documentos(self._cache_root, ticker)
        )
        self._fund_repository = fund_repository or b3_repository
        self._cvm_source = cvm_source or companhias_estrangeiras
        self._cnpj_resolver = cnpj_resolver
        self._proventos_port = proventos_port
        self._gate = gate

    def _sqlite_ativo(self: "BdrDividendProvider") -> bool:
        """Indica se o domínio de mercado está em SQLite."""
        return (
            self._proventos_port is not None
            and self._gate is not None
            and self._gate.active_source(DOMINIO_MERCADO) == "sqlite"
        )

    def deduplicacao(
        self: "BdrDividendProvider", ticker: str
    ) -> DeduplicacaoConteudo:
        """Retorna o serviço de deduplicação do ticker."""
        return self._dedup_factory(ticker)

    def obter_dividendos(
        self: "BdrDividendProvider",
        ticker: str,
        reference_date: date,
    ) -> list[DividendoConsolidado]:
        """Retorna os dividendos extraídos dos avisos do BDR."""
        dados = self.obter_dados_bdr(ticker, reference_date)
        return list(dados.dividendos) if dados is not None else []

    def obter_dados_bdr(
        self: "BdrDividendProvider",
        ticker: str,
        reference_date: date,
    ) -> DadosBdr | None:
        """Extrai dividendos e identidade fiscal dos avisos do BDR.

        Falhas de listagem ou de um aviso isolado são toleradas; o resultado
        pode ser vazio, mas nunca lança exceção para não interromper a análise
        do ticker.
        """
        if self._sqlite_ativo():
            persistido = dados_bdr_sqlite(
                self._proventos_port, ticker, reference_date
            )
            if persistido is not None:
                return persistido
        try:
            avisos = listar_avisos(
                self._client.coletar_noticias,
                ticker,
                reference_date,
                cache=self._cache,
                meses=self._meses,
            )
        except Exception:  # falha de aquisição isolada por ticker
            logger.warning(
                "Falha ao listar avisos de BDR de %s", ticker, exc_info=True
            )
            return None
        return self._consolidar_avisos(ticker, avisos, reference_date)

    def _consolidar_avisos(
        self: "BdrDividendProvider",
        ticker: str,
        avisos: list[AvisoBdr],
        reference_date: date,
    ) -> DadosBdr:
        """Consolida os avisos em dividendos e identidade fiscal do BDR.

        Os avisos são processados do mais recente para o mais antigo; a
        identidade prefere o campo válido mais recente e preserva o de avisos
        anteriores quando o mais novo não o informa. A identidade é extraída
        de todo aviso legível, mesmo sem evento de dividendo reconhecível.
        """
        identidade = _IdentidadeConsolidada()
        dividendos: list[DividendoConsolidado] = []
        for aviso in _ordenar_avisos(avisos, reference_date):
            extraido = self._extrair_aviso(ticker, aviso, reference_date)
            if extraido is None:
                continue
            ident, eventos = extraido
            identidade.absorver(ident)
            for evento in eventos:
                identidade.absorver(evento)
                consolidado = evento.para_consolidado()
                if consolidado is not None:
                    dividendos.append(consolidado)
                if self._sqlite_ativo():
                    persistir_evento_bdr(
                        self._proventos_port,
                        self._pdf_cache,
                        self._cache_root,
                        ticker,
                        evento,
                        aviso,
                        reference_date,
                        data_aviso=data_aviso,
                    )
        dados = DadosBdr(
            dividendos=tuple(consolidar_dividendos(dividendos)),
            nome_depositario=identidade.depositario,
            nome_empresa=identidade.empresa,
            isin=identidade.isin,
            nivel_programa=identidade.nivel,
            observacao=identidade.observacao,
            avisos=tuple(aviso.titulo for aviso in avisos),
        )
        return self._enriquecer_cvm(ticker, dados, reference_date)

    def _enriquecer_cvm(
        self: "BdrDividendProvider",
        ticker: str,
        dados: DadosBdr,
        reference_date: date,
    ) -> DadosBdr:
        """Enriquece o BDR com CNPJ/identidade CVM sem remover os avisos."""
        try:
            cnpj = self._resolver_cnpj(ticker)
        except Exception:  # resolução tolerante por ticker
            logger.warning(
                "Falha ao resolver CNPJ de BDR de %s", ticker, exc_info=True
            )
            return dados
        if not cnpj:
            return dados
        enriquecido = replace(dados, cnpj=cnpj)
        if self._cvm_source is None:
            return enriquecido
        try:
            companhia = self._cvm_source.get(cnpj, reference_date)
        except Exception:  # CVM indisponível não remove identidade dos avisos
            logger.warning(
                "Falha ao consultar cadastro CVM de BDR de %s",
                ticker,
                exc_info=True,
            )
            return enriquecido
        if companhia is None:
            return enriquecido
        return _aplicar_companhia(companhia, enriquecido)

    def _resolver_cnpj(
        self: "BdrDividendProvider", ticker: str
    ) -> str | None:
        """Resolve o CNPJ do BDR por resolver injetado ou pela B3."""
        if self._cnpj_resolver is not None:
            return self._cnpj_resolver(ticker)
        if self._fund_repository is None:
            return None
        for nome in ("obter_cnpj_listada", "obter_cnpj_bdr", "obter_cnpj"):
            obter = getattr(self._fund_repository, nome, None)
            if callable(obter):
                valor = obter(ticker)
                if valor:
                    return str(valor)
        obter_empresa = getattr(
            self._fund_repository, "obter_empresa_listada", None
        )
        if callable(obter_empresa):
            registro = obter_empresa(ticker)
            if isinstance(registro, dict) and registro.get("cnpj"):
                return str(registro["cnpj"])
        return None

    def _extrair_aviso(
        self: "BdrDividendProvider",
        ticker: str,
        aviso: AvisoBdr,
        reference_date: date,
    ) -> tuple[DividendoBdr | None, list[DividendoBdr]] | None:
        """Baixa o PDF do aviso e extrai identidade e todos os eventos."""
        dados_pdf = self._obter_pdf(ticker, aviso, reference_date)
        if dados_pdf is None:
            return None
        try:
            texto = self._extractor(dados_pdf)
        except Exception:  # falha de extração isolada por aviso
            logger.warning(
                "Falha ao extrair texto do aviso %s",
                aviso.id_noticia,
                exc_info=True,
            )
            return None
        if not texto or not texto.strip():
            return None
        return parse_identidade(texto), parse_dividendos(texto)

    def _extrair_dividendo(
        self: "BdrDividendProvider",
        ticker: str,
        aviso: AvisoBdr,
        reference_date: date,
    ) -> DividendoBdr | None:
        """Extrai o primeiro dividendo do aviso, ou ``None`` sem evento."""
        extraido = self._extrair_aviso(ticker, aviso, reference_date)
        if extraido is None:
            return None
        _identidade, eventos = extraido
        return eventos[0] if eventos else None

    def _obter_pdf(
        self: "BdrDividendProvider",
        ticker: str,
        aviso: AvisoBdr,
        reference_date: date,
    ) -> bytes | None:
        """Obtém o PDF do aviso, reutilizando o cache e tolerando falha de rede."""
        referencia = data_aviso(aviso, reference_date)
        if self._pdf_cache.existe(ticker, referencia, aviso.id_noticia):
            return self._pdf_cache.ler(ticker, referencia, aviso.id_noticia)
        try:
            dados = self._client.obter_pdf_de_aviso(
                aviso.id_noticia, referencia
            )
        except Exception:  # falha de rede isolada por aviso
            logger.warning(
                "Falha ao baixar PDF do aviso %s", aviso.id_noticia, exc_info=True
            )
            dados = None
        if dados is None:
            return self._pdf_cache.ler(ticker, referencia, aviso.id_noticia)
        caminho = self._pdf_cache.caminho(
            ticker, referencia, aviso.id_noticia
        )
        dedup = self.deduplicacao(ticker)
        dedup.processar(
            dados,
            caminho,
            lambda conteudo: self._pdf_cache.gravar(
                ticker, referencia, aviso.id_noticia, conteudo
            ),
        )
        return dados


class _IdentidadeConsolidada:
    """Acumula identidade por campo, preferindo o primeiro valor válido."""

    def __init__(self: "_IdentidadeConsolidada") -> None:
        """Inicializa todos os campos de identidade vazios."""
        self.depositario: str | None = None
        self.empresa: str | None = None
        self.isin: str | None = None
        self.nivel: str | None = None
        self.observacao: str | None = None

    def absorver(self: "_IdentidadeConsolidada", item: DividendoBdr | None) -> None:
        """Preenche apenas os campos ainda ausentes com os do item."""
        if item is None:
            return
        self.depositario = self.depositario or item.depositario
        self.empresa = self.empresa or item.empresa
        self.isin = self.isin or item.isin
        self.nivel = self.nivel or item.nivel_programa
        self.observacao = self.observacao or item.observacao


def _ordenar_avisos(
    avisos: list[AvisoBdr], reference_date: date
) -> list[AvisoBdr]:
    """Ordena os avisos do mais recente para o mais antigo."""
    return sorted(
        avisos,
        key=lambda aviso: data_aviso(aviso, reference_date),
        reverse=True,
    )


def _aplicar_companhia(companhia: object, dados: DadosBdr) -> DadosBdr:
    """Aplica os dados do cadastro CVM preservando a identidade dos avisos."""
    nome_cvm = getattr(companhia, "nome", None) or getattr(
        companhia, "razao_social", None
    )
    return replace(
        dados,
        razao_social=nome_cvm or dados.razao_social,
        nome_empresa=dados.nome_empresa or nome_cvm,
        pais_origem=getattr(companhia, "pais_origem", None)
        or dados.pais_origem,
        setor=getattr(companhia, "setor", None) or dados.setor,
        situacao_cadastral=getattr(companhia, "situacao_cadastral", None)
        or dados.situacao_cadastral,
        auditor=getattr(companhia, "auditor", None) or dados.auditor,
    )
