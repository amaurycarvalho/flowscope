"""Constantes de domínio das etapas de persistência local."""

from __future__ import annotations

#: Domínio de cutover das observações fundamentalistas.
DOMINIO_FUNDAMENTOS = "fundamentos"

#: Domínio de cutover dos snapshots de direitos e obrigações.
DOMINIO_DIREITOS_OBRIGACOES = "direitos_obrigacoes"

#: Fontes de alias de identidade criadas pelos importadores de fundamentos.
FONTE_ALIAS_FUNDAMENTOS = "FUNDAMENTOS"

#: Fontes de alias de identidade criadas pelos importadores de direitos.
FONTE_ALIAS_DIREITOS_OBRIGACOES = "DIREITOS_OBRIGACOES"


__all__ = [
    "DOMINIO_DIREITOS_OBRIGACOES",
    "DOMINIO_FUNDAMENTOS",
    "FONTE_ALIAS_DIREITOS_OBRIGACOES",
    "FONTE_ALIAS_FUNDAMENTOS",
]
