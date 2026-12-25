"""Eventos e formatação do progresso da migração automática."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass

#: Rótulos legíveis dos domínios para log e diálogo de acompanhamento.
ROTULOS_DOMINIOS: dict[str, str] = {
    "mercado": "Mercado",
    "fundamentos": "Fundamentos",
    "direitos_obrigacoes": "Direitos e obrigações",
    "motores_analiticos": "Motores analíticos",
    "documentos_noticias": "Documentos e notícias",
    "mapa_mental": "Mapa mental",
    "avaliacoes_qualitativas": "Avaliações qualitativas",
    "performance": "Performance",
    "calendario": "Calendário",
    "cache_metadados": "Metadados de cache",
}


@dataclass(frozen=True)
class EventoProgressoMigracao:
    """Evento de progresso e log estruturado da migração automática."""

    dominio: str | None
    etapa: str
    mensagem: str
    atual: int
    total: int
    nivel: str = "info"


def emitir_evento(
    callback: Callable[[EventoProgressoMigracao], None] | None,
    evento: EventoProgressoMigracao,
) -> None:
    """Entrega um evento ao ouvinte de progresso, se houver."""
    if callback is not None:
        callback(evento)


def resumo_importacao(importacoes: tuple[dict[str, object], ...]) -> str:
    """Resume as contagens de importação em texto legível."""
    if not importacoes:
        return "nenhum arquivo legado lido"
    read = inserted = updated = ignored = inconsistent = 0
    for item in importacoes:
        read += int(item.get("records_read", 0) or 0)
        inserted += int(item.get("records_inserted", 0) or 0)
        updated += int(item.get("records_updated", 0) or 0)
        ignored += int(item.get("records_ignored", 0) or 0)
        inconsistent += int(item.get("records_inconsistent", 0) or 0)
    return (
        f"{read} lidos, {inserted} inseridos, {updated} atualizados, "
        f"{ignored} inalterados, {inconsistent} inconsistentes ignorados"
    )


def detalhes_validacao(validacao: object) -> str:
    """Resume os checks reprovados para o log de acompanhamento."""
    checks = getattr(validacao, "checks", ()) or ()
    falhas: list[str] = []
    for check in checks:
        if isinstance(check, Mapping):
            passou = bool(check.get("passed", False))
            nome = str(check.get("name") or "check")
            detalhe = str(check.get("details") or "")
        else:
            passou = bool(getattr(check, "passed", False))
            nome = str(getattr(check, "name", "check"))
            detalhe = str(getattr(check, "details", "") or "")
        if passou:
            continue
        detalhe_curto = detalhe[:180] + ("…" if len(detalhe) > 180 else "")
        falhas.append(f"{nome} ({detalhe_curto})" if detalhe_curto else nome)
    return "; ".join(falhas[:4])


class EmissorProgresso:
    """Cria eventos de progresso de um domínio com avanço por etapa."""

    def __init__(
        self: EmissorProgresso,
        callback: Callable[[EventoProgressoMigracao], None],
        dominio: str,
        base: int,
        total: int,
    ) -> None:
        """Recebe callback, domínio, progresso inicial e total de etapas."""
        self._callback = callback
        self._dominio = dominio
        self._base = base
        self._total = max(int(total), 1)
        self._rotulo = ROTULOS_DOMINIOS.get(
            dominio, dominio.replace("_", " ").title()
        )

    def emitir(
        self: EmissorProgresso,
        etapa: str,
        mensagem: str,
        offset: int,
        nivel: str = "info",
    ) -> None:
        """Publica uma etapa do domínio com o avanço correspondente."""
        self._callback(
            EventoProgressoMigracao(
                dominio=self._dominio,
                etapa=etapa,
                mensagem=f"{self._rotulo}: {mensagem}",
                atual=min(self._base + offset, self._total),
                total=self._total,
                nivel=nivel,
            )
        )


def evento_final_migracao(
    total: int,
    dominios_falhos: tuple[str, ...],
) -> EventoProgressoMigracao:
    """Monta o evento final de sucesso ou de falhas parciais."""
    if dominios_falhos:
        nomes = ", ".join(
            ROTULOS_DOMINIOS.get(dominio, dominio)
            for dominio in dominios_falhos
        )
        return EventoProgressoMigracao(
            None,
            "concluido",
            f"Migração concluída com falhas em: {nomes}. "
            "Os domínios pendentes permanecem em legado.",
            total,
            total,
            "error",
        )
    return EventoProgressoMigracao(
        None,
        "concluido",
        "Migração automática concluída.",
        total,
        total,
        "success",
    )


__all__ = [
    "ROTULOS_DOMINIOS",
    "EmissorProgresso",
    "EventoProgressoMigracao",
    "detalhes_validacao",
    "emitir_evento",
    "evento_final_migracao",
    "resumo_importacao",
]
