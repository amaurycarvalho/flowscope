"""Provedor de perfis de avaliação fundamentalista, separados por histórico."""

from __future__ import annotations

from datetime import date

from flowscope.application.analytics_read_model import (
    ler_historico_persistido,
    ler_resultado_persistido,
)
from flowscope.application.fundamental_simplificado.apresentacao import (
    detalhar_avaliacao_completa,
    detalhar_avaliacao_simplificada,
)
from flowscope.domain.fundamental_simplificado.models import (
    PERFIL_SIMPLIFICADO,
    AvaliacaoSimplificada,
)

PERFIL_COMPLETO = "gb_complete_v1"
PERFIL_AVANCADO = PERFIL_COMPLETO
PERFIS_DISPONIVEIS = (PERFIL_SIMPLIFICADO, PERFIL_COMPLETO)


def normalizar_perfil(valor: object) -> str:
    """Normaliza o perfil configurado, com default simplificado."""
    texto = str(valor or "").strip().lower()
    if texto in PERFIS_DISPONIVEIS:
        return texto
    return PERFIL_SIMPLIFICADO


class ProvedorPerfisFundamental:
    """Expõe storages separados dos perfis interno e alternativo."""

    def __init__(
        self: ProvedorPerfisFundamental,
        *,
        simplificado_store: object | None = None,
        completo_store: object | None = None,
        perfil_padrao: str = PERFIL_SIMPLIFICADO,
    ) -> None:
        """Guarda stores separados e o perfil configurado na aplicação."""
        self._simplificado = simplificado_store
        self._completo = completo_store
        self._perfil_padrao = normalizar_perfil(perfil_padrao)

    @property
    def perfis(self: ProvedorPerfisFundamental) -> tuple[str, ...]:
        """Lista os perfis internos disponíveis."""
        return PERFIS_DISPONIVEIS

    @property
    def perfil_padrao(self: ProvedorPerfisFundamental) -> str:
        """Retorna o perfil configurado para a aplicação."""
        return self._perfil_padrao

    def obter(
        self: ProvedorPerfisFundamental,
        ticker: str,
        data_referencia: date | None = None,
    ) -> AvaliacaoSimplificada | None:
        """Retorna o resultado do perfil configurado, sem fallback."""
        return self.obter_perfil(
            ticker, self._perfil_padrao, data_referencia
        )  # type: ignore[return-value]

    def historico(
        self: ProvedorPerfisFundamental, ticker: str
    ) -> list[object]:
        """Retorna o histórico do perfil configurado, sem misturar perfis."""
        return self.historico_perfil(ticker, self._perfil_padrao)

    def obter_perfil(
        self: ProvedorPerfisFundamental,
        ticker: str,
        perfil: str = PERFIL_SIMPLIFICADO,
        data_referencia: date | None = None,
    ) -> object | None:
        """Retorna o resultado do perfil selecionado, sem fallback."""
        store = self._store_do_perfil(normalizar_perfil(perfil))
        if store is None:
            return None
        try:
            return ler_resultado_persistido(store, ticker, data_referencia)
        except Exception:
            return None

    def historico_perfil(
        self: ProvedorPerfisFundamental,
        ticker: str,
        perfil: str = PERFIL_SIMPLIFICADO,
    ) -> list[object]:
        """Retorna o histórico exclusivo do perfil selecionado."""
        store = self._store_do_perfil(normalizar_perfil(perfil))
        if store is None:
            return []
        try:
            return ler_historico_persistido(store, ticker)
        except Exception:
            return []

    def _store_do_perfil(
        self: ProvedorPerfisFundamental, perfil: str
    ) -> object | None:
        """Resolve o store correspondente ao perfil normalizado."""
        if perfil == PERFIL_SIMPLIFICADO:
            return self._simplificado
        if perfil == PERFIL_COMPLETO:
            return self._completo
        raise ValueError(f"Perfil de avaliação desconhecido: {perfil}")

    def detalhar(
        self: ProvedorPerfisFundamental,
        ticker: str,
        perfil: str | None = None,
    ) -> str:
        """Detalha o perfil configurado/escolhido sem recalcular regras."""
        perfil_efetivo = normalizar_perfil(perfil or self._perfil_padrao)
        resultado = self.obter_perfil(ticker, perfil_efetivo)
        if resultado is None:
            return ""
        if isinstance(resultado, AvaliacaoSimplificada):
            return detalhar_avaliacao_simplificada(resultado)
        return detalhar_avaliacao_completa(resultado)


ProvedorAvaliacoesFundamental = ProvedorPerfisFundamental

__all__ = [
    "PERFIL_AVANCADO",
    "PERFIL_COMPLETO",
    "PERFIS_DISPONIVEIS",
    "ProvedorAvaliacoesFundamental",
    "ProvedorPerfisFundamental",
    "normalizar_perfil",
]
