"""Relatório de importação legada com contagens adicionais de identidade."""

from __future__ import annotations

from dataclasses import dataclass

from flowscope.infrastructure.persistence.import_control import ImportRunReport


@dataclass(frozen=True)
class ImportacaoComIdentidade:
    """Relatório do framework acrescido das contagens de resolução I1."""

    run: ImportRunReport
    identidade: dict[str, int]

    def __getattr__(self: ImportacaoComIdentidade, nome: str) -> object:
        """Encaminha atributos do relatório-base do framework."""
        return getattr(self.run, nome)

    def as_dict(self: ImportacaoComIdentidade) -> dict[str, object]:
        """Serializa o relatório-base com o bloco de identidade."""
        dados = self.run.as_dict()
        dados["identidade"] = dict(self.identidade)
        return dados


__all__ = ["ImportacaoComIdentidade"]
