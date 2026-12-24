"""Mixin de consultas de cobertura do repositório de documentos."""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from flowscope.infrastructure.persistence.documents_repository import (
        DocumentsRepository,
    )

from flowscope.infrastructure.persistence.documents_repository_utils import (
    _ticker_de_escopo,
)
from flowscope.infrastructure.persistence.errors import PersistenceValidationError


class DocumentsQueriesMixin:
    """Consultas auxiliares de tickers e escopos persistentes."""

    def tickers_com_textos(self: DocumentsRepository) -> list[str]:
        """Lista os argumentos de ticker com textos persistidos."""
        return self._tickers_de_tabela("documento_texto")

    def tickers_com_resumos(self: DocumentsRepository) -> list[str]:
        """Lista os argumentos de ticker com resumos persistidos."""
        return self._tickers_de_tabela("documento_resumo")

    def _tickers_de_tabela(
        self: DocumentsRepository, tabela: str
    ) -> list[str]:
        """Lista escopos com linhas na tabela derivada e os traduz."""
        if tabela not in ("documento_texto", "documento_resumo"):
            raise PersistenceValidationError(f"Tabela inválida: {tabela}")
        with self._manager.connection() as conn:
            linhas = conn.execute(
                f"SELECT DISTINCT d.escopo FROM {tabela} t "
                "JOIN documento d ON d.id = t.documento_id ORDER BY d.escopo"
            ).fetchall()
        return sorted({_ticker_de_escopo(str(linha[0])) for linha in linhas})

    def escopos_com_hash(self: DocumentsRepository) -> list[str]:
        """Lista os escopos com registros de hash persistidos."""
        with self._manager.connection() as conn:
            linhas = conn.execute(
                "SELECT DISTINCT escopo FROM documento_hash_registro "
                "ORDER BY escopo"
            ).fetchall()
        return [str(linha[0]) for linha in linhas]

    def escopos_com_url(self: DocumentsRepository) -> list[str]:
        """Lista os escopos com registros de URL persistidos."""
        with self._manager.connection() as conn:
            linhas = conn.execute(
                "SELECT DISTINCT escopo FROM documento_url_registro "
                "ORDER BY escopo"
            ).fetchall()
        return [str(linha[0]) for linha in linhas]

    def tickers_com_guidance(self: DocumentsRepository) -> list[str]:
        """Lista os tickers com ledger de guidance persistido."""
        with self._manager.connection() as conn:
            linhas = conn.execute(
                "SELECT DISTINCT ticker FROM guidance_avaliacao "
                "ORDER BY ticker"
            ).fetchall()
        return [str(linha[0]) for linha in linhas]

    def tickers_com_inferencias(self: DocumentsRepository) -> list[str]:
        """Lista os tickers com cabeçalho de inferências persistido."""
        with self._manager.connection() as conn:
            linhas = conn.execute(
                "SELECT DISTINCT ticker FROM "
                "direitos_obrigacoes_inferencia_cabecalho ORDER BY ticker"
            ).fetchall()
        return [str(linha[0]) for linha in linhas]


