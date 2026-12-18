"""Modelo puro da seleção de etapas do lote "Atualizar tudo"."""

from __future__ import annotations

from dataclasses import dataclass, replace

#: Opções exibidas no diálogo, na ordem de execução.
OPCOES_ATUALIZAR_TUDO = (
    ("documentos", "Documentos — custo leve", False),
    ("noticias", "Notícias — custo leve", False),
    ("resumos", "Resumos — custo médio (requer IA)", True),
    ("mapas_mentais", "Mapas mentais — custo alto (requer IA, demorado)", True),
)


@dataclass(frozen=True)
class SelecaoAtualizarTudo:
    """Etapas marcadas para o lote, na ordem Documentos → Notícias → Resumos → Mapas."""

    documentos: bool = True
    noticias: bool = True
    resumos: bool = False
    mapas_mentais: bool = False

    @property
    def vazia(self: SelecaoAtualizarTudo) -> bool:
        """Indica que nenhuma etapa foi selecionada."""
        return not any(self.etapas_ativas())

    def etapas_ativas(self: SelecaoAtualizarTudo) -> tuple[str, ...]:
        """Retorna as chaves das etapas marcadas, na ordem de exibição."""
        return tuple(
            chave
            for chave, _rotulo, _requer_ia in OPCOES_ATUALIZAR_TUDO
            if getattr(self, chave)
        )

    def limitar_por_ia(
        self: SelecaoAtualizarTudo, ia_disponivel: bool
    ) -> SelecaoAtualizarTudo:
        """Desmarca etapas que exigem IA quando ela não está disponível."""
        if ia_disponivel:
            return self
        return replace(self, resumos=False, mapas_mentais=False)
