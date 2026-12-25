"""Adaptador SQLite/FTS5 da porta de busca textual lexical."""

from __future__ import annotations

import logging

from flowscope.application.busca_textual_port import (
    BuscaTextualError,
)
from flowscope.domain.persistence import DOMINIO_DOCUMENTOS_NOTICIAS
from flowscope.infrastructure.persistence.cutover import CutoverService
from flowscope.infrastructure.persistence.documents_busca_texto import (
    _resolver_hit,
)
from flowscope.infrastructure.persistence.documents_repository import (
    ESCOPO_NOTICIAS,
    PREFIXO_ESCOPO_DOCUMENTOS,
    DocumentsRepository,
)

logger = logging.getLogger("flowscope")

class BuscaTextualSQLite:
    """Implementa a busca lexical sobre o índice FTS5 convertido da árvore."""

    def __init__(
        self: BuscaTextualSQLite,
        repo: DocumentsRepository,
        *,
        gate: CutoverService | None = None,
        disponivel_provider: object | None = None,
    ) -> None:
        """Recebe o repositório, o gate de cutover e um provedor opcional."""
        self._repo = repo
        self._gate = gate
        self._disponivel_provider = disponivel_provider

    def disponivel(self: BuscaTextualSQLite) -> bool:
        """Indica se a fonte SQLite/FTS está ativa para consulta."""
        if self._disponivel_provider is not None:
            proveedor = self._disponivel_provider
            if callable(proveedor):
                return bool(proveedor())
            return bool(proveedor.disponivel())  # type: ignore[attr-defined]
        if self._gate is None:
            return True
        try:
            return (
                self._gate.active_source(DOMINIO_DOCUMENTOS_NOTICIAS)
                == "sqlite"
            )
        except Exception:
            logger.warning(
                "Falha ao consultar a fonte ativa de documentos/notícias",
                exc_info=True,
            )
            return False

    def buscar(
        self: BuscaTextualSQLite,
        caminho: str,
        consulta: str,
        *,
        limite: int = 20,
        deslocamento: int = 0,
        arvore: object | None = None,
    ) -> dict:
        """Consulta o FTS e resolve hits para caminhos da árvore corrente."""
        if not self.disponivel():
            raise _Indisponivel()
        filtro, predicado = _filtro_de_escopo(caminho)
        try:
            linhas = self._repo.buscar_lexical(consulta=consulta, filtro=filtro)
        except BuscaTextualError:
            raise
        except Exception as exc:
            logger.warning(
                "Falha na consulta lexical FTS5: %s", exc, exc_info=True
            )
            raise BuscaTextualError(
                "indice_indisponivel",
                "falha ao consultar o índice textual",
                "use buscar(caminho, regex, em=[...]) ou obter(caminho)",
            ) from exc
        hits: list[dict[str, object]] = []
        for linha in linhas:
            if predicado is not None and not predicado(linha):
                continue
            hit = _resolver_hit(linha, arvore)
            if hit is not None:
                hits.append(hit)
        total = len(hits)
        pagina = hits[deslocamento : deslocamento + limite]
        return {"resultados": pagina, "total": total}


class _Indisponivel(BuscaTextualError):
    """Sinaliza indisponibilidade do índice lexical."""

    def __init__(self: _Indisponivel) -> None:
        """Monta o erro estruturado com dica de fallback."""
        super().__init__(
            "indice_indisponivel",
            "índice textual indisponível para a fonte ativa",
            "use buscar(caminho, regex, em=[...]) ou obter(caminho)",
        )


def _filtro_de_escopo(caminho: str) -> tuple[dict[str, str], object]:
    """Traduz o caminho de escopo em filtro do índice e predicado extra."""
    texto = (caminho or "").strip()
    filtros_fixos = {
        "/": ({}, None),
        "/documentos": (
            {},
            lambda linha: str(linha.get("escopo", "")).startswith(
                PREFIXO_ESCOPO_DOCUMENTOS
            ),
        ),
        "/noticias": ({"escopo": ESCOPO_NOTICIAS}, None),
    }
    if texto in filtros_fixos:
        return filtros_fixos[texto]
    partes = [parte for parte in texto.strip("/").split("/") if parte]
    return _filtro_por_partes(partes, texto)


def _filtro_por_partes(
    partes: list[str], texto: str
) -> tuple[dict[str, str], object]:
    """Traduz escopos com ticker ou grupo em filtro do índice."""
    if len(partes) == 2 and partes[0] == "documentos":
        return {"escopo": f"{PREFIXO_ESCOPO_DOCUMENTOS}{partes[1].upper()}"}, None
    if len(partes) == 2 and partes[0] == "noticias":
        return {"escopo": ESCOPO_NOTICIAS, "secao": partes[1]}, None
    raise BuscaTextualError(
        "caminho_invalido",
        texto,
        "use um dos escopos: /, /documentos, /documentos/<ticker>, "
        "/noticias ou /noticias/<grupo>",
    )


__all__ = ["BuscaTextualSQLite"]
