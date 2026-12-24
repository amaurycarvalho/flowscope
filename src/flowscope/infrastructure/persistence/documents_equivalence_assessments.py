"""Verificações de guidance e inferências na equivalência de documentos."""
from __future__ import annotations

from collections import defaultdict
from typing import TYPE_CHECKING

from flowscope.domain.fii.guidance import AvaliacaoGuidance
from flowscope.domain.renda_fixa import CarteiraInferencias
from flowscope.infrastructure.persistence.cutover import EquivalenceCheck
from flowscope.infrastructure.persistence.documents_codecs import (
    avaliacao_de_registro_legado,
)
from flowscope.infrastructure.persistence.documents_equivalence_compare import (
    _comparar_guidance,
    _comparar_inferencias,
)
from flowscope.infrastructure.persistence.documents_importers import (
    _carregar_guidance,
    _carregar_inferencias,
)

if TYPE_CHECKING:
    from flowscope.infrastructure.persistence.documents_repository import (
        DocumentsRepository,
    )


class DocumentsEquivalenceAssessmentsMixin:
    """Compara ledgers de guidance e inferências legados com o banco."""

    def _check_guidance(self: DocumentsRepository) -> EquivalenceCheck:
        """Compara o ledger de guidance legado com o persistido."""
        pasta = self._root / "guidance"
        arquivos = sorted(pasta.glob("*.json")) if pasta.is_dir() else []
        legado: dict[str, dict[str, AvaliacaoGuidance]] = defaultdict(dict)
        tickers: set[str] = set()
        for registro in self._carregar_records(
            arquivos, lambda p: _carregar_guidance(self._root, p)
        ):
            if not registro.is_valid:
                continue
            payload = registro.payload
            ticker = str(payload["ticker"])
            avaliacao = avaliacao_de_registro_legado(payload["avaliacao"])
            if avaliacao is None:
                continue
            tickers.add(ticker)
            legado[ticker][str(payload["chave"])] = avaliacao
        banco: dict[str, dict[str, AvaliacaoGuidance]] = {}
        tickers |= set(self._repo.tickers_com_guidance())
        for ticker in sorted(tickers):
            banco[ticker] = self._repo.avaliacoes_guidance(ticker)
        legado_unido = {ticker: legado.get(ticker, {}) for ticker in tickers}
        ok = _comparar_guidance(legado_unido, banco)
        detalhe = "" if ok else "ledger de guidance divergente"
        return self._check("guidance", ok, detalhe)

    def _check_inferencias(
        self: DocumentsRepository,
    ) -> EquivalenceCheck:
        """Compara as inferências legadas com as persistidas."""
        legado = self._carregar_inferencias_legadas()
        tickers = set(legado) | set(self._repo.tickers_com_inferencias())
        banco = {
            ticker: self._repo.ler_inferencias(ticker)
            for ticker in sorted(tickers)
        }
        legado_unido = {
            ticker: legado[ticker] for ticker in tickers if ticker in legado
        }
        banco_unido = {
            ticker: banco[ticker] for ticker in tickers if ticker in legado
        }
        ok = _comparar_inferencias(legado_unido, banco_unido) and set(
            self._repo.tickers_com_inferencias()
        ) <= set(legado)
        detalhe = "" if ok else "inferências divergentes ou ausência/vazio"
        return self._check("inferencias", ok, detalhe)

    def _carregar_inferencias_legadas(
        self: DocumentsRepository,
    ) -> dict[str, CarteiraInferencias]:
        """Carrega as carteiras de inferência dos arquivos legados."""
        pasta = self._root / "direitos-obrigacoes" / "inferencias"
        arquivos = sorted(pasta.glob("*.json")) if pasta.is_dir() else []
        legado: dict[str, CarteiraInferencias] = {}
        for registro in self._carregar_records(
            arquivos, lambda p: _carregar_inferencias(self._root, p)
        ):
            if not registro.is_valid:
                continue
            payload = registro.payload
            carteira = self._carteira_de_payload(payload["carteira"])
            if carteira is not None:
                legado[str(payload["ticker"])] = carteira
        return legado

    def _carteira_de_payload(
        payload: object,
    ) -> CarteiraInferencias | None:
        """Reconstrói a carteira a partir do payload do record."""
        if not isinstance(payload, dict):
            return None
        from flowscope.application.renda_fixa.serializacao_inferencias import (
            carteira_inferencias_de_dict,
        )

        return carteira_inferencias_de_dict(payload)

