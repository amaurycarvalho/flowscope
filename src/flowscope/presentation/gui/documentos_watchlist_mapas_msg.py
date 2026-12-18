"""Mensagem agregada da fase de mapas mentais do lote da watchlist."""

from __future__ import annotations


def mensagem_mapas(resultado: object) -> tuple[str | None, str]:
    """Retorna texto e ícone da fase de mapas, ou ``(None, '')`` se ausente."""
    houve = bool(
        resultado.mapas
        or resultado.mapa_cota_esgotada
        or resultado.mapa_cancelado
    )
    if not houve:
        return None, ""
    atualizados = resultado.total_mapas_atualizados
    if resultado.mapa_cota_esgotada:
        return (
            (
                "Mapas mentais interrompidos: cota da I.A. esgotada "
                f"({atualizados} atualizado(s))"
            ),
            "⚠",
        )
    if resultado.mapa_cancelado:
        return (
            f"Mapas mentais interrompidos ({atualizados} atualizado(s))",
            "⚠",
        )
    falhas = resultado.total_falhas_mapa
    texto = (
        f"Mapas mentais: {atualizados} atualizado(s), "
        f"{resultado.total_mapas_ja_atualizados} sem novidade(s), "
        f"{resultado.total_mapas_sem_fontes} sem fonte(s), "
        f"{falhas} falha(s)"
    )
    return texto, "⚠" if falhas else ""
