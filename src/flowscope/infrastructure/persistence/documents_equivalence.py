"""Validação de equivalência do domínio ``documentos_noticias``."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from flowscope.infrastructure.persistence.cutover import EquivalenceCheck
from flowscope.infrastructure.persistence.documents_equivalence_assessments import (
    DocumentsEquivalenceAssessmentsMixin,
)
from flowscope.infrastructure.persistence.documents_equivalence_candidates import (
    DocumentsEquivalenceCandidatesMixin,
)
from flowscope.infrastructure.persistence.documents_equivalence_checks import (
    DocumentsEquivalenceChecksMixin,
)
from flowscope.infrastructure.persistence.documents_importers import (
    _carregar_indice_noticias,
    _carregar_resumos,
    _carregar_textos,
)
from flowscope.infrastructure.persistence.paths import DataPaths

if TYPE_CHECKING:
    from flowscope.infrastructure.persistence.documents_repository import (
        DocumentsRepository,
    )


@dataclass(frozen=True)
class DocumentsEquivalenceReport:
    """Relatório consolidado das verificações de equivalência."""

    checks: tuple[EquivalenceCheck, ...]

    @property
    def passed(self: DocumentsEquivalenceReport) -> bool:
        """Indica se todas as verificações passaram."""
        return all(check.passed for check in self.checks)


class DocumentsEquivalenceValidator(
    DocumentsEquivalenceChecksMixin,
    DocumentsEquivalenceAssessmentsMixin,
    DocumentsEquivalenceCandidatesMixin,
):
    """Compara os stores legados com o repositório SQLite canônico."""

    def __init__(
        self: DocumentsEquivalenceValidator,
        repo: DocumentsRepository,
        paths: DataPaths,
        *,
        cache_root: Path | None = None,
    ) -> None:
        """Recebe o repositório, os caminhos e a raiz de cache legada."""
        self._repo = repo
        self._paths = paths
        self._root = Path(
            cache_root if cache_root is not None else paths.legacy_root
        )

    def validar(self: DocumentsEquivalenceValidator) -> DocumentsEquivalenceReport:
        """Executa todas as verificações do domínio."""
        checks = (
            self._check_resumos(),
            self._check_textos(),
            self._check_indice_noticias(),
            self._check_hashes(),
            self._check_urls(),
            self._check_guidance(),
            self._check_inferencias(),
            self._check_candidatos_noticias(),
        )
        return DocumentsEquivalenceReport(checks=checks)

    def _check(self: DocumentsEquivalenceValidator, name: str, passed: bool, details: str = "") -> EquivalenceCheck:
        """Monta um resultado de verificação."""
        return EquivalenceCheck(name=name, passed=passed, details=details)

    def _carregar_records(
        self: DocumentsEquivalenceValidator,
        arquivos: list[Path],
        carregar: object,
    ) -> list:
        """Carrega todos os records válidos de uma lista de arquivos."""
        registros: list = []
        for arquivo in arquivos:
            registros.extend(carregar(arquivo))  # type: ignore[operator]
        return registros

    def _check_resumos(self: DocumentsEquivalenceValidator) -> EquivalenceCheck:
        """Compara os resumos legados com os persistidos."""
        pasta = self._root / "document-summaries"
        arquivos = sorted(pasta.glob("*.json")) if pasta.is_dir() else []
        legado: dict[str, tuple[str, str]] = {}
        for registro in self._carregar_records(arquivos, lambda p: _carregar_resumos(self._root, p)):
            if not registro.is_valid:
                continue
            payload = registro.payload
            legado[registro.natural_key] = (
                str(payload.get("short_summary", "")),
                str(payload.get("long_summary", "")),
            )
        banco: dict[str, tuple[str, str]] = {}
        tickers = set(self._tickers_resumos(arquivos)) | set(
            self._repo.tickers_com_resumos()
        )
        for ticker in sorted(tickers):
            for chave, resumo in self._repo.resumos(ticker).items():
                banco[f"{ticker}|{chave}"] = resumo
        ok = legado == banco
        detalhe = "" if ok else f"legado={len(legado)} banco={len(banco)}"
        return self._check("document_summaries", ok, detalhe)

    @staticmethod
    def _tickers_resumos(arquivos: list[Path]) -> list[str]:
        """Lista os tickers dos arquivos de resumos, agrupando notícias."""
        tickers: set[str] = set()
        for arquivo in arquivos:
            stem = arquivo.stem
            tickers.add(
                "NOTICIAS"
                if stem == "NOTICIAS" or stem.startswith("NOTICIAS-")
                else stem.upper()
            )
        return sorted(tickers)

    def _check_textos(self: DocumentsEquivalenceValidator) -> EquivalenceCheck:
        """Compara os textos legados (shards e NOTICIAS.json) com os persistidos."""
        pasta = self._root / "document-texts"
        arquivos = sorted(pasta.glob("*.json")) if pasta.is_dir() else []
        legado: dict[str, str] = {}
        tickers: set[str] = set()
        for registro in self._carregar_records(arquivos, lambda p: _carregar_textos(self._root, p)):
            if not registro.is_valid:
                continue
            payload = registro.payload
            ticker = str(payload["ticker"])
            chave = str(payload["chave"])
            tickers.add(ticker)
            legado[f"{ticker}|{chave}"] = str(payload["texto"])
        banco: dict[str, str] = {}
        tickers |= set(self._repo.tickers_com_textos())
        for ticker in sorted(tickers):
            arg = "NOTICIAS" if ticker == "NOTICIAS" else ticker
            for chave, texto in self._repo.textos(arg).items():
                banco[f"{ticker}|{chave}"] = texto
        ok = legado == banco
        detalhe = "" if ok else f"legado={len(legado)} banco={len(banco)}"
        return self._check("document_texts", ok, detalhe)

    def _check_indice_noticias(
        self: DocumentsEquivalenceValidator
    ) -> EquivalenceCheck:
        """Compara o índice de notícias legado com o persistido."""
        arquivo = self._root / "noticias" / "index.json"
        arquivos = [arquivo] if arquivo.is_file() else []
        legado_itens: dict[str, tuple] = {}
        legado_marcadores: dict[str, str] = {}
        for registro in self._carregar_records(
            arquivos, lambda p: _carregar_indice_noticias(self._root, p)
        ):
            if not registro.is_valid:
                continue
            payload = registro.payload
            if payload.get("tipo_registro") == "marcador":
                legado_marcadores[str(payload["marcador"])] = str(
                    payload["valor"]
                )
            else:
                legado_itens[str(payload["relativo"])] = (
                    str(payload.get("secao", "")),
                    str(payload.get("titulo", "")),
                    str(payload.get("data_publicacao", "")),
                    str(payload.get("categoria", "")),
                    payload.get("url"),
                )
        banco_itens = {
            relativo: (
                str(dados.get("secao", "")),
                str(dados.get("titulo", "")),
                str(dados.get("data_publicacao", "")),
                str(dados.get("categoria", "")),
                dados.get("url"),
            )
            for relativo, dados in self._repo.itens_noticias().items()
        }
        banco_marcadores = {
            marcador: self._repo.marcador_noticias(marcador)
            for marcador in ("geral_mais_antiga", "geral_referencia")
            if self._repo.marcador_noticias(marcador) is not None
        }
        ok = legado_itens == banco_itens and legado_marcadores == banco_marcadores
        detalhe = (
            ""
            if ok
            else f"itens legado={len(legado_itens)} banco={len(banco_itens)}; "
            f"marcadores legado={legado_marcadores} banco={banco_marcadores}"
        )
        return self._check("noticias_index", ok, detalhe)


__all__ = [
    "DocumentsEquivalenceReport",
    "DocumentsEquivalenceValidator",
]
