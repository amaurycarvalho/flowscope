"""Desfecho neutro da aquisição de dados fundamentalistas.

A aplicação não conhece exceções de infraestrutura: os adaptadores traduzem
falhas de rede, ticker ausente e layout em categorias neutras que o composto
agrega por fonte e a política de cache usa para decidir sugestão ou aviso.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum


class CategoriaFalha(Enum):
    """Categoria neutra de falha de uma fonte fundamentalista."""

    CONEXAO = "conexao"
    TICKER_INEXISTENTE = "ticker_inexistente"
    LAYOUT = "layout"
    OUTRA = "outra"


@dataclass(frozen=True)
class FalhaFonte:
    """Falha observada em uma fonte, identificada por nome e categoria."""

    fonte: str
    categoria: CategoriaFalha


@dataclass(frozen=True)
class DesfechoAquisicao:
    """Resumo da tentativa de aquisição em uma ou mais fontes."""

    fontes_tentadas: tuple[str, ...] = ()
    falhas: tuple[FalhaFonte, ...] = ()
    contribuicao_utilizavel: bool = False

    @property
    def indisponibilidade_total_conexao(
        self: DesfechoAquisicao,
    ) -> bool:
        """Indica indisponibilidade total por conexão sem contribuição útil."""
        return (
            not self.contribuicao_utilizavel
            and bool(self.fontes_tentadas)
            and len(self.falhas) == len(self.fontes_tentadas)
            and all(
                falha.categoria is CategoriaFalha.CONEXAO
                for falha in self.falhas
            )
        )

    @classmethod
    def falha(
        cls: DesfechoAquisicao,
        fonte: str,
        categoria: CategoriaFalha,
    ) -> DesfechoAquisicao:
        """Cria o desfecho de uma fonte única que falhou."""
        return cls(
            fontes_tentadas=(fonte,),
            falhas=(FalhaFonte(fonte, categoria),),
            contribuicao_utilizavel=False,
        )


def ha_contribuicao_utilizavel(
    campos: Mapping[str, object],
) -> bool:
    """Indica se algum campo possui valor não nulo, independente da fonte."""
    for campo in campos.values():
        valor = getattr(campo, "valor", campo)
        if valor is not None:
            return True
    return False


def desfecho_de_campos(
    campos: Mapping[str, object],
    fonte: str,
    *,
    tentada: bool = True,
) -> DesfechoAquisicao:
    """Monta um desfecho bem-sucedido a partir dos campos obtidos."""
    return DesfechoAquisicao(
        fontes_tentadas=(fonte,) if tentada else (),
        falhas=(),
        contribuicao_utilizavel=ha_contribuicao_utilizavel(campos),
    )


__all__ = [
    "CategoriaFalha",
    "DesfechoAquisicao",
    "FalhaFonte",
    "desfecho_de_campos",
    "ha_contribuicao_utilizavel",
]
