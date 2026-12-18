"""Mensagens de status da atualização manual do mapa mental."""

from __future__ import annotations

from flowscope.application.mapa_mental.modelos import ResultadoMapa, StatusMapa


def mensagem_resultado_mapa(
    resultado: ResultadoMapa | None, sucesso_job: bool = True
) -> tuple[str, str]:
    """Retorna texto e ícone do status para o desfecho do mapa."""
    if resultado is None and not sucesso_job:
        return "Mapa mental não atualizado.", "⚠"
    status = getattr(resultado, "status", StatusMapa.FALHA)
    detalhe = getattr(resultado, "detalhe", "") or ""
    if status is StatusMapa.ATUALIZADO:
        return "Mapa mental atualizado!", "✓"
    if status is StatusMapa.JA_ATUALIZADO:
        return "Mapa mental já está atualizado.", "ℹ"
    if status is StatusMapa.SEM_FONTES:
        return (
            "Sem documentos ou notícias relevantes em cache para o mapa mental.",
            "ℹ",
        )
    if status is StatusMapa.CANCELADO:
        return "Atualização do mapa mental interrompida.", "⚠"
    if status is StatusMapa.SEM_IA:
        return "Configure a I.A. para atualizar o mapa mental.", "⚠"
    if "cota" in detalhe.lower():
        return "Cota da I.A. esgotada ao atualizar o mapa mental.", "⚠"
    return "Falha ao atualizar o mapa mental.", "⚠"
