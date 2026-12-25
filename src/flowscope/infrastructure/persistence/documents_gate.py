"""Adaptadores SQLite e gate de fonte ativa do domínio documentos/notícias."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from flowscope.application.resumo_documento import ResumoDocumento
from flowscope.domain.fii.guidance import AvaliacaoGuidance, Guidance
from flowscope.domain.persistence import DOMINIO_DOCUMENTOS_NOTICIAS
from flowscope.infrastructure.b3.noticias_index import (
    CHAVE_GERAL_MAIS_ANTIGA,
    CHAVE_GERAL_REFERENCIA,
    NoticiaMeta,
)
from flowscope.infrastructure.persistence.documents_repository import (
    DocumentsRepository,
)


class SQLiteDocumentTextStore:
    """Adaptador SQLite da porta ``DocumentTextStore``."""

    def __init__(self: SQLiteDocumentTextStore, repo: DocumentsRepository) -> None:
        """Recebe o repositório canônico."""
        self._repo = repo

    def obter(self: SQLiteDocumentTextStore, ticker: str, chave: str) -> str | None:
        """Retorna o texto persistido do documento."""
        return self._repo.obter_texto(ticker, chave)

    def salvar(
        self: SQLiteDocumentTextStore, ticker: str, chave: str, texto: str
    ) -> None:
        """Grava o texto persistido do documento."""
        self._repo.salvar_texto(ticker, chave, texto)

    def remover(self: SQLiteDocumentTextStore, ticker: str, chave: str) -> None:
        """Remove o texto persistido do documento."""
        self._repo.remover_texto(ticker, chave)

    def textos(self: SQLiteDocumentTextStore, ticker: str) -> dict[str, str]:
        """Retorna o mapa de textos do escopo."""
        return self._repo.textos(ticker)


class SQLiteDocumentSummaryStore:
    """Adaptador SQLite da porta ``DocumentSummaryStore``."""

    def __init__(
        self: SQLiteDocumentSummaryStore, repo: DocumentsRepository
    ) -> None:
        """Recebe o repositório canônico."""
        self._repo = repo

    def resumos(
        self: SQLiteDocumentSummaryStore, ticker: str
    ) -> dict[str, ResumoDocumento]:
        """Retorna o mapa de resumos do escopo."""
        return {
            chave: ResumoDocumento(short_summary=curto, long_summary=longo)
            for chave, (curto, longo) in self._repo.resumos(ticker).items()
        }

    def obter(
        self: SQLiteDocumentSummaryStore, ticker: str, chave: str
    ) -> ResumoDocumento | None:
        """Retorna o resumo persistido do documento."""
        valor = self._repo.obter_resumo(ticker, chave)
        if valor is None:
            return None
        return ResumoDocumento(short_summary=valor[0], long_summary=valor[1])

    def salvar(
        self: SQLiteDocumentSummaryStore,
        ticker: str,
        chave: str,
        short_summary: str,
        long_summary: str,
    ) -> None:
        """Grava o resumo persistido do documento."""
        self._repo.salvar_resumo(ticker, chave, short_summary, long_summary)

    def remover(
        self: SQLiteDocumentSummaryStore, ticker: str, chave: str
    ) -> None:
        """Remove o resumo persistido do documento."""
        self._repo.remover_resumo(ticker, chave)


class SQLiteNoticiasIndexStore:
    """Adaptador SQLite do índice de metadados das notícias."""

    def __init__(
        self: SQLiteNoticiasIndexStore,
        repo: DocumentsRepository,
        base_dir: Path,
    ) -> None:
        """Recebe o repositório e a raiz lógica de cache."""
        self._repo = repo
        self._base = Path(base_dir)

    @property
    def path(self: SQLiteNoticiasIndexStore) -> Path:
        """Retorna o caminho lógico do store persistido."""
        return self._repo.caminho("NOTICIAS")

    def registrar(
        self: SQLiteNoticiasIndexStore, caminho: Path, meta: NoticiaMeta
    ) -> None:
        """Registra os metadados de uma notícia cacheada."""
        self._repo.registrar_noticia(
            self._relativo(caminho),
            secao=meta.secao,
            titulo=meta.titulo,
            data_publicacao=meta.data_publicacao,
            categoria=meta.categoria,
            url=meta.url,
        )

    def registrar_muitos(
        self: SQLiteNoticiasIndexStore,
        registros: list[tuple[Path, NoticiaMeta]],
    ) -> None:
        """Registra em lote os metadados das notícias."""
        self.registrar_lote(registros)

    def registrar_lote(
        self: SQLiteNoticiasIndexStore,
        registros: list[tuple[Path, NoticiaMeta]],
        *,
        geral_mais_antiga: date | None = None,
        geral_referencia: date | None = None,
    ) -> None:
        """Registra metadados e marcadores da carga em uma transação."""
        itens = [
            {
                "relativo": self._relativo(caminho),
                "secao": meta.secao,
                "titulo": meta.titulo,
                "data_publicacao": meta.data_publicacao,
                "categoria": meta.categoria,
                "url": meta.url,
            }
            for caminho, meta in registros
        ]
        self._repo.registrar_noticias_lote(
            itens,
            geral_mais_antiga=(
                geral_mais_antiga.isoformat()
                if geral_mais_antiga is not None
                else None
            ),
            geral_referencia=(
                geral_referencia.isoformat()
                if geral_referencia is not None
                else None
            ),
        )

    def itens(self: SQLiteNoticiasIndexStore) -> dict[str, NoticiaMeta]:
        """Retorna os metadados persistidos por caminho relativo."""
        return {
            relativo: NoticiaMeta(
                secao=str(dados.get("secao", "")),
                titulo=str(dados.get("titulo", "")),
                data_publicacao=str(dados.get("data_publicacao", "")),
                categoria=str(dados.get("categoria", "")),
                url=(
                    dados.get("url")
                    if isinstance(dados.get("url"), str)
                    else None
                ),
            )
            for relativo, dados in self._repo.itens_noticias().items()
        }

    def remover(self: SQLiteNoticiasIndexStore, relativo: str) -> None:
        """Remove os metadados persistidos da notícia."""
        self._repo.remover_noticia(relativo)

    def geral_processada(
        self: SQLiteNoticiasIndexStore,
    ) -> tuple[date | None, date | None]:
        """Retorna os marcadores da carga incremental da 'Geral'."""
        mais_antiga = _data_iso(
            self._repo.marcador_noticias(CHAVE_GERAL_MAIS_ANTIGA)
        )
        referencia = _data_iso(
            self._repo.marcador_noticias(CHAVE_GERAL_REFERENCIA)
        )
        return mais_antiga, referencia

    def registrar_geral_mais_antiga(
        self: SQLiteNoticiasIndexStore, data_ref: date
    ) -> None:
        """Registra a data mais antiga processada, mantendo a menor."""
        atual = _data_iso(
            self._repo.marcador_noticias(CHAVE_GERAL_MAIS_ANTIGA)
        )
        if atual is not None and atual <= data_ref:
            return
        self._repo.definir_marcador_noticias(
            CHAVE_GERAL_MAIS_ANTIGA, data_ref.isoformat()
        )

    def registrar_geral_referencia(
        self: SQLiteNoticiasIndexStore, data_ref: date
    ) -> None:
        """Registra a data de referência da última carga da 'Geral'."""
        self._repo.definir_marcador_noticias(
            CHAVE_GERAL_REFERENCIA, data_ref.isoformat()
        )

    def _relativo(self: SQLiteNoticiasIndexStore, caminho: Path) -> str:
        """Deriva a chave relativa do HTML em relação à raiz de cache."""
        try:
            return Path(caminho).relative_to(self._base).as_posix()
        except ValueError:
            return Path(caminho).name


class SQLiteHashStore:
    """Adaptador SQLite do registro hash -> caminho canônico."""

    def __init__(
        self: SQLiteHashStore, repo: DocumentsRepository, escopo: str
    ) -> None:
        """Recebe o repositório e o escopo canônico."""
        self._repo = repo
        self._escopo = escopo

    @property
    def path(self: SQLiteHashStore) -> Path:
        """Retorna o caminho lógico do store persistido."""
        return self._repo.caminho(self._escopo)

    def canonico(self: SQLiteHashStore, digest: str) -> str | None:
        """Retorna o caminho canônico do hash."""
        return self._repo.canonico_hash(self._escopo, digest)

    def registrados(self: SQLiteHashStore) -> dict[str, str]:
        """Retorna o mapa de hashes do escopo."""
        return self._repo.hashes(self._escopo)

    def hash_de_relativo(self: SQLiteHashStore, relativo: str) -> str | None:
        """Retorna o hash registrado para o caminho relativo."""
        return self._repo.hash_de_relativo(self._escopo, relativo)

    def registrar(self: SQLiteHashStore, digest: str, relativo: str) -> None:
        """Registra o hash apontando para o caminho relativo."""
        self._repo.registrar_hash(self._escopo, digest, relativo)

    def remover(self: SQLiteHashStore, digest: str) -> None:
        """Remove a entrada do hash."""
        self._repo.remover_hash(self._escopo, digest)

    def remover_relativo(self: SQLiteHashStore, relativo: str) -> None:
        """Remove hashes apontando para o caminho relativo."""
        self._repo.remover_hash_relativo(self._escopo, relativo)


class SQLiteUrlStore:
    """Adaptador SQLite do registro URL -> caminho canônico."""

    def __init__(
        self: SQLiteUrlStore, repo: DocumentsRepository, escopo: str
    ) -> None:
        """Recebe o repositório e o escopo canônico."""
        self._repo = repo
        self._escopo = escopo

    @property
    def path(self: SQLiteUrlStore) -> Path:
        """Retorna o caminho lógico do store persistido."""
        return self._repo.caminho(self._escopo)

    def canonico(self: SQLiteUrlStore, url: str) -> str | None:
        """Retorna o caminho canônico da URL."""
        return self._repo.canonico_url(self._escopo, url)

    def registrados(self: SQLiteUrlStore) -> dict[str, str]:
        """Retorna o mapa de URLs do escopo."""
        return self._repo.urls(self._escopo)

    def registrar(self: SQLiteUrlStore, url: str, relativo: str) -> None:
        """Registra a URL apontando para o caminho relativo."""
        self._repo.registrar_url(self._escopo, url, relativo)

    def remover(self: SQLiteUrlStore, url: str) -> None:
        """Remove a entrada da URL."""
        self._repo.remover_url(self._escopo, url)

    def remover_relativo(self: SQLiteUrlStore, relativo: str) -> None:
        """Remove URLs apontando para o caminho relativo."""
        self._repo.remover_url_relativo(self._escopo, relativo)


class SQLiteGuidanceStore:
    """Adaptador SQLite do ledger de guidance por FII."""

    def __init__(
        self: SQLiteGuidanceStore, repo: DocumentsRepository
    ) -> None:
        """Recebe o repositório canônico."""
        self._repo = repo

    def obter(self: SQLiteGuidanceStore, ticker: str) -> Guidance | None:
        """Retorna o guidance corrente derivado."""
        return self._repo.guidance_corrente(ticker)

    def obter_avaliacao(
        self: SQLiteGuidanceStore, ticker: str, chave: str
    ) -> AvaliacaoGuidance | None:
        """Retorna a avaliação do RG pela chave."""
        return self._repo.avaliacoes_guidance(ticker).get(chave)

    def avaliacoes(
        self: SQLiteGuidanceStore, ticker: str
    ) -> dict[str, AvaliacaoGuidance]:
        """Retorna o mapa de avaliações do ticker."""
        return self._repo.avaliacoes_guidance(ticker)

    def caminho(self: SQLiteGuidanceStore, ticker: str) -> Path:
        """Retorna o caminho lógico do ledger do ticker."""
        return self._repo.caminho(ticker)

    def salvar_avaliacao(
        self: SQLiteGuidanceStore,
        ticker: str,
        chave: str,
        avaliacao: AvaliacaoGuidance,
    ) -> None:
        """Grava a avaliação do RG no ledger persistido."""
        self._repo.salvar_guidance_avaliacao(ticker, chave, avaliacao)


class SQLiteInferenciasRepository:
    """Adaptador SQLite do cache de inferências de direitos/obrigações."""

    def __init__(
        self: SQLiteInferenciasRepository, repo: DocumentsRepository
    ) -> None:
        """Recebe o repositório canônico."""
        self._repo = repo

    def caminho(self: SQLiteInferenciasRepository, ticker: str) -> Path:
        """Retorna o caminho lógico do store persistido do ticker."""
        chave = (ticker or "").strip().upper()
        if not chave:
            raise ValueError("ticker inválido para inferências")
        return self._repo.caminho(chave)

    def ler(self: SQLiteInferenciasRepository, ticker: str) -> object | None:
        """Lê as inferências persistidas do ticker."""
        return self._repo.ler_inferencias(ticker)

    def gravar(self: SQLiteInferenciasRepository, carteira: object) -> None:
        """Grava atomicamente as inferências do ticker."""
        self._repo.gravar_inferencias(carteira)  # type: ignore[arg-type]


class _GateBase:
    """Base de delegação gateada entre legacy e SQLite."""

    def __init__(
        self: _GateBase,
        *,
        gate: object,
        legacy: object,
        sqlite: object,
    ) -> None:
        """Recebe o gate de cutover e as duas fontes."""
        self._gate = gate
        self._legacy = legacy
        self._sqlite = sqlite

    def _ativo(self: _GateBase) -> object:
        """Seleciona legacy antes do cutover e SQLite depois."""
        if (
            self._gate.active_source(DOMINIO_DOCUMENTOS_NOTICIAS)  # type: ignore[attr-defined]
            == "sqlite"
        ):
            return self._sqlite
        return self._legacy


class GatedDocumentTextStore(_GateBase):
    """Store de textos gateado pela fonte ativa do domínio."""

    def obter(self: GatedDocumentTextStore, ticker: str, chave: str) -> str | None:
        """Consulta o texto na fonte ativa."""
        return self._ativo().obter(ticker, chave)  # type: ignore[attr-defined]

    def salvar(
        self: GatedDocumentTextStore, ticker: str, chave: str, texto: str
    ) -> None:
        """Grava o texto somente na fonte ativa."""
        self._ativo().salvar(ticker, chave, texto)  # type: ignore[attr-defined]

    def remover(
        self: GatedDocumentTextStore, ticker: str, chave: str
    ) -> None:
        """Remove o texto somente na fonte ativa."""
        self._ativo().remover(ticker, chave)  # type: ignore[attr-defined]

    def textos(self: GatedDocumentTextStore, ticker: str) -> dict[str, str]:
        """Consulta os textos do escopo na fonte ativa."""
        return self._ativo().textos(ticker)  # type: ignore[attr-defined]


class GatedDocumentSummaryStore(_GateBase):
    """Store de resumos gateado pela fonte ativa do domínio."""

    def obter(self: GatedDocumentSummaryStore, ticker: str, chave: str) -> object | None:
        """Consulta o resumo na fonte ativa."""
        return self._ativo().obter(ticker, chave)  # type: ignore[attr-defined]

    def salvar(
        self: GatedDocumentSummaryStore,
        ticker: str,
        chave: str,
        short_summary: str,
        long_summary: str,
    ) -> None:
        """Grava o resumo somente na fonte ativa."""
        self._ativo().salvar(  # type: ignore[attr-defined]
            ticker, chave, short_summary, long_summary
        )

    def remover(
        self: GatedDocumentSummaryStore, ticker: str, chave: str
    ) -> None:
        """Remove o resumo somente na fonte ativa."""
        self._ativo().remover(ticker, chave)  # type: ignore[attr-defined]

    def resumos(self: GatedDocumentSummaryStore, ticker: str) -> dict:
        """Consulta os resumos do escopo na fonte ativa."""
        return self._ativo().resumos(ticker)  # type: ignore[attr-defined]


class GatedNoticiasIndexStore(_GateBase):
    """Índice de notícias gateado pela fonte ativa do domínio."""

    @property
    def path(self: GatedNoticiasIndexStore) -> Path:
        """Retorna o caminho da fonte ativa."""
        return self._ativo().path  # type: ignore[attr-defined]

    def registrar(self: GatedNoticiasIndexStore, caminho: Path, meta: NoticiaMeta) -> None:
        """Registra os metadados somente na fonte ativa."""
        self._ativo().registrar(caminho, meta)  # type: ignore[attr-defined]

    def registrar_muitos(
        self: GatedNoticiasIndexStore, registros: list[tuple[Path, NoticiaMeta]]
    ) -> None:
        """Registra em lote somente na fonte ativa."""
        self._ativo().registrar_muitos(registros)  # type: ignore[attr-defined]

    def registrar_lote(
        self: GatedNoticiasIndexStore,
        registros: list[tuple[Path, NoticiaMeta]],
        *,
        geral_mais_antiga: date | None = None,
        geral_referencia: date | None = None,
    ) -> None:
        """Registra lote e marcadores somente na fonte ativa."""
        self._ativo().registrar_lote(  # type: ignore[attr-defined]
            registros,
            geral_mais_antiga=geral_mais_antiga,
            geral_referencia=geral_referencia,
        )

    def itens(self: GatedNoticiasIndexStore) -> dict[str, NoticiaMeta]:
        """Consulta os metadados na fonte ativa."""
        return self._ativo().itens()  # type: ignore[attr-defined]

    def remover(self: GatedNoticiasIndexStore, relativo: str) -> None:
        """Remove os metadados somente na fonte ativa."""
        self._ativo().remover(relativo)  # type: ignore[attr-defined]

    def geral_processada(
        self: GatedNoticiasIndexStore,
    ) -> tuple[date | None, date | None]:
        """Consulta os marcadores na fonte ativa."""
        return self._ativo().geral_processada()  # type: ignore[attr-defined]

    def registrar_geral_mais_antiga(
        self: GatedNoticiasIndexStore, data_ref: date
    ) -> None:
        """Registra marcador somente na fonte ativa."""
        self._ativo().registrar_geral_mais_antiga(data_ref)  # type: ignore[attr-defined]

    def registrar_geral_referencia(
        self: GatedNoticiasIndexStore, data_ref: date
    ) -> None:
        """Registra marcador somente na fonte ativa."""
        self._ativo().registrar_geral_referencia(data_ref)  # type: ignore[attr-defined]


class GatedHashStore(_GateBase):
    """Registro de hashes gateado pela fonte ativa do domínio."""

    @property
    def path(self: GatedHashStore) -> Path:
        """Retorna o caminho da fonte ativa."""
        return self._ativo().path  # type: ignore[attr-defined]

    def canonico(self: GatedHashStore, digest: str) -> str | None:
        """Consulta o canônico do hash na fonte ativa."""
        return self._ativo().canonico(digest)  # type: ignore[attr-defined]

    def registrados(self: GatedHashStore) -> dict[str, str]:
        """Consulta o mapa de hashes na fonte ativa."""
        return self._ativo().registrados()  # type: ignore[attr-defined]

    def hash_de_relativo(self: GatedHashStore, relativo: str) -> str | None:
        """Consulta o hash do caminho na fonte ativa."""
        return self._ativo().hash_de_relativo(relativo)  # type: ignore[attr-defined]

    def registrar(self: GatedHashStore, digest: str, relativo: str) -> None:
        """Registra o hash somente na fonte ativa."""
        self._ativo().registrar(digest, relativo)  # type: ignore[attr-defined]

    def remover(self: GatedHashStore, digest: str) -> None:
        """Remove o hash somente na fonte ativa."""
        self._ativo().remover(digest)  # type: ignore[attr-defined]

    def remover_relativo(self: GatedHashStore, relativo: str) -> None:
        """Remove hashes do caminho somente na fonte ativa."""
        self._ativo().remover_relativo(relativo)  # type: ignore[attr-defined]


class GatedUrlStore(_GateBase):
    """Registro de URLs gateado pela fonte ativa do domínio."""

    @property
    def path(self: GatedUrlStore) -> Path:
        """Retorna o caminho da fonte ativa."""
        return self._ativo().path  # type: ignore[attr-defined]

    def canonico(self: GatedUrlStore, url: str) -> str | None:
        """Consulta o canônico da URL na fonte ativa."""
        return self._ativo().canonico(url)  # type: ignore[attr-defined]

    def registrados(self: GatedUrlStore) -> dict[str, str]:
        """Consulta o mapa de URLs na fonte ativa."""
        return self._ativo().registrados()  # type: ignore[attr-defined]

    def registrar(self: GatedUrlStore, url: str, relativo: str) -> None:
        """Registra a URL somente na fonte ativa."""
        self._ativo().registrar(url, relativo)  # type: ignore[attr-defined]

    def remover(self: GatedUrlStore, url: str) -> None:
        """Remove a URL somente na fonte ativa."""
        self._ativo().remover(url)  # type: ignore[attr-defined]

    def remover_relativo(self: GatedUrlStore, relativo: str) -> None:
        """Remove URLs do caminho somente na fonte ativa."""
        self._ativo().remover_relativo(relativo)  # type: ignore[attr-defined]


class GatedGuidanceStore(_GateBase):
    """Ledger de guidance gateado pela fonte ativa do domínio."""

    def obter(self: GatedGuidanceStore, ticker: str) -> Guidance | None:
        """Consulta o guidance corrente na fonte ativa."""
        return self._ativo().obter(ticker)  # type: ignore[attr-defined]

    def obter_avaliacao(
        self: GatedGuidanceStore, ticker: str, chave: str
    ) -> AvaliacaoGuidance | None:
        """Consulta a avaliação do RG na fonte ativa."""
        return self._ativo().obter_avaliacao(ticker, chave)  # type: ignore[attr-defined]

    def avaliacoes(
        self: GatedGuidanceStore, ticker: str
    ) -> dict[str, AvaliacaoGuidance]:
        """Consulta as avaliações do ticker na fonte ativa."""
        return self._ativo().avaliacoes(ticker)  # type: ignore[attr-defined]

    def caminho(self: GatedGuidanceStore, ticker: str) -> Path:
        """Retorna o caminho da fonte ativa."""
        return self._ativo().caminho(ticker)  # type: ignore[attr-defined]

    def salvar_avaliacao(
        self: GatedGuidanceStore,
        ticker: str,
        chave: str,
        avaliacao: AvaliacaoGuidance,
    ) -> None:
        """Grava a avaliação somente na fonte ativa."""
        self._ativo().salvar_avaliacao(  # type: ignore[attr-defined]
            ticker, chave, avaliacao
        )


class GatedInferenciasRepository(_GateBase):
    """Repositório de inferências gateado pela fonte ativa do domínio."""

    def caminho(self: GatedInferenciasRepository, ticker: str) -> Path:
        """Retorna o caminho da fonte ativa."""
        return self._ativo().caminho(ticker)  # type: ignore[attr-defined]

    def ler(self: GatedInferenciasRepository, ticker: str) -> object | None:
        """Lê as inferências na fonte ativa."""
        return self._ativo().ler(ticker)  # type: ignore[attr-defined]

    def gravar(self: GatedInferenciasRepository, carteira: object) -> None:
        """Grava as inferências somente na fonte ativa."""
        self._ativo().gravar(carteira)  # type: ignore[attr-defined]


def _data_iso(valor: str | None) -> date | None:
    """Interpreta uma data ISO persistida, tolerando ausência."""
    if not valor:
        return None
    try:
        return date.fromisoformat(valor[:10])
    except ValueError:
        return None


__all__ = [
    "GatedDocumentSummaryStore",
    "GatedDocumentTextStore",
    "GatedGuidanceStore",
    "GatedHashStore",
    "GatedInferenciasRepository",
    "GatedNoticiasIndexStore",
    "GatedUrlStore",
    "SQLiteDocumentSummaryStore",
    "SQLiteDocumentTextStore",
    "SQLiteGuidanceStore",
    "SQLiteHashStore",
    "SQLiteInferenciasRepository",
    "SQLiteNoticiasIndexStore",
    "SQLiteUrlStore",
]
