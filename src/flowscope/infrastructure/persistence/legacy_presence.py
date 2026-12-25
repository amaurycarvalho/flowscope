"""Detecção leve de arquivos legados elegíveis por domínio."""

from __future__ import annotations

from pathlib import Path

from flowscope.infrastructure.persistence.cache_metadata_importers import (
    arquivo_metadata_legado,
)
from flowscope.infrastructure.persistence.paths import DataPaths

_PADROES_POR_DOMINIO: dict[str, tuple[str, ...]] = {
    "mercado": (
        "fund_identity/*.json",
        "fund_resolution_*.json",
        "fund_classes_*.json",
        "codecvm_*.json",
        "portfolio_*.json",
        "fundos_listados_*.json",
        "index_history_*.json",
        "b3_emprestimos_*.json",
    ),
    "fundamentos": ("fundamentos/*.json",),
    "direitos_obrigacoes": ("direitos-obrigacoes/*.json",),
    "motores_analiticos": (
        "fundamental-ratings/*.jsonl",
        "fundamental-ratings-simple/*.jsonl",
    ),
    "documentos_noticias": (
        "document-summaries/*.json",
        "document-texts/*.json",
        "noticias/index.json",
        "document-hashes/*.json",
        "noticias/hashes.json",
        "url-downloads/*.json",
        "noticias/url-downloads.json",
        "guidance/*.json",
        "direitos-obrigacoes/inferencias/*.json",
    ),
    "mapa_mental": ("mind-maps/*.json",),
    "avaliacoes_qualitativas": ("fundamental-qualitative/*.json",),
    "performance": ("performance/latest.json", "performance/*.json"),
    "calendario": ("calendar/holidays/*.json",),
}


def dominio_tem_legado(dominio: str, paths: DataPaths) -> bool:
    """Indica se há arquivo legado elegível do domínio na raiz lógica."""
    raiz = Path(paths.legacy_root)
    if not raiz.is_dir():
        return False
    if dominio == "cache_metadados":
        return any(
            arquivo_metadata_legado(path)
            for path in raiz.glob("*.json")
        )
    padroes = _PADROES_POR_DOMINIO.get(dominio, ())
    if dominio == "mercado" and any(
        path.suffix.lower() == ".csv" for path in raiz.glob("*.csv")
    ):
        return True
    return any(
        any(raiz.glob(padrao))
        for padrao in padroes
    )


__all__ = ["dominio_tem_legado"]
