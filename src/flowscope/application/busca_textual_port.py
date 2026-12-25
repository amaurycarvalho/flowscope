"""Portas e contrato da busca textual lexical do domínio de conhecimento.

A busca textual é desacoplada da infraestrutura por uma porta injetada na
árvore de conhecimento. O adaptador SQLite/FTS5 implementa o contrato; a
camada de aplicação apenas valida, formata e pagina os resultados.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

#: Motivo devolvido quando o índice lexical não está disponível.
MOTIVO_INDICE_INDISPONIVEL = "indice_indisponivel"

#: Motivo de consulta vazia, longa ou sem termo válido.
MOTIVO_CONSULTA_INVALIDA = "consulta_invalida"


class BuscaTextualError(ValueError):
    """Erro estruturado recuperável da busca textual."""

    def __init__(
        self: BuscaTextualError, motivo: str, detalhe: str = "", dica: str = ""
    ) -> None:
        """Guarda motivo canônico, detalhe e dica de recuperação."""
        self.motivo = motivo
        self.detalhe = detalhe
        self.dica = dica
        super().__init__(motivo, detalhe, dica)


@runtime_checkable
class BuscaTextualPort(Protocol):
    """Contrato do backend lexical consultado pela árvore de conhecimento."""

    def disponivel(self: BuscaTextualPort) -> bool:
        """Indica se o índice lexical está disponível para consulta."""
        ...

    def buscar(
        self: BuscaTextualPort,
        caminho: str,
        consulta: str,
        *,
        limite: int,
        deslocamento: int,
        arvore: object | None = None,
    ) -> dict:
        """Retorna resultados ordenados por relevância e o total visível."""
        ...


@runtime_checkable
class DocumentosSourceGate(Protocol):
    """Gate de fonte ativa do domínio ``documentos_noticias``."""

    def active_source(self: DocumentosSourceGate, domain: str) -> str:
        """Retorna ``legacy`` ou ``sqlite`` para o domínio."""
        ...


__all__ = [
    "MOTIVO_CONSULTA_INVALIDA",
    "MOTIVO_INDICE_INDISPONIVEL",
    "BuscaTextualError",
    "BuscaTextualPort",
    "DocumentosSourceGate",
]
