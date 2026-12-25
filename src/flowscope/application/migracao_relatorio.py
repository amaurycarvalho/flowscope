"""Resultados e relatórios da migração automática por domínio."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class ResultadoDominioAutomacao:
    """Desfecho da automação de um domínio."""

    dominio: str
    status: str
    ativo: bool
    importacoes: tuple[dict[str, object], ...] = ()
    validacao: object | None = None
    backup_path: str | None = None
    erro: str | None = None
    reexecucao: bool = False

    def as_dict(self: ResultadoDominioAutomacao) -> dict[str, object]:
        """Serializa o desfecho em dicionário JSON-friendly."""
        validacao = self.validacao
        return {
            "dominio": self.dominio,
            "status": self.status,
            "ativo": self.ativo,
            "reexecucao": self.reexecucao,
            "importacoes": list(self.importacoes),
            "validacao": (
                {
                    "passed": bool(getattr(validacao, "passed", False)),
                    "checks": list(getattr(validacao, "checks", ()) or ()),
                }
                if validacao is not None
                else None
            ),
            "backup_path": self.backup_path,
            "erro": self.erro,
        }


@dataclass(frozen=True)
class RelatorioMigracaoAutomatica:
    """Relatório consolidado de uma execução da automação."""

    resultados: tuple[ResultadoDominioAutomacao, ...] = ()
    bloqueado: bool = False
    erro: str | None = None
    mensagem: str = ""

    @property
    def sucesso(self: RelatorioMigracaoAutomatica) -> bool:
        """Indica que a execução não ficou bloqueada nem teve falhas."""
        return not self.bloqueado and all(
            item.status != "falha" for item in self.resultados
        )

    @property
    def falhas(self: RelatorioMigracaoAutomatica) -> tuple[
        ResultadoDominioAutomacao, ...
    ]:
        """Lista os domínios cuja automação falhou."""
        return tuple(
            item for item in self.resultados if item.status == "falha"
        )

    def as_dict(self: RelatorioMigracaoAutomatica) -> dict[str, object]:
        """Serializa o relatório em dicionário JSON-friendly."""
        return {
            "sucesso": self.sucesso,
            "bloqueado": self.bloqueado,
            "erro": self.erro,
            "mensagem": self.mensagem,
            "resultados": [item.as_dict() for item in self.resultados],
        }


def sem_dados(importacoes: tuple[dict[str, object], ...]) -> bool:
    """Indica se a importação não encontrou dados legados elegíveis."""
    if not importacoes:
        return True
    return all(
        int(item.get("records_read", 0) or 0) == 0
        and int(item.get("records_inconsistent", 0) or 0) == 0
        for item in importacoes
    )


def sem_registros_validos(
    importacoes: tuple[dict[str, object], ...],
) -> bool:
    """Indica que a importação só produziu inconsistências, sem dados válidos."""
    if not importacoes:
        return False
    return all(
        int(item.get("records_inserted", 0) or 0)
        + int(item.get("records_updated", 0) or 0)
        + int(item.get("records_ignored", 0) or 0)
        == 0
        for item in importacoes
    )


def backup_path(cutover: object) -> str | None:
    """Extrai o caminho de backup do resultado do cutover, se presente."""
    if isinstance(cutover, Mapping) and cutover.get("backup_path") is not None:
        return str(cutover.get("backup_path"))
    return None


__all__ = [
    "RelatorioMigracaoAutomatica",
    "ResultadoDominioAutomacao",
    "backup_path",
    "sem_dados",
    "sem_registros_validos",
]
