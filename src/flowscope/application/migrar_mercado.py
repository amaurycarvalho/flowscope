"""Caso de uso explícito de migração/cutover do domínio de mercado.

A operação é idempotente, fora do arranque, e só ativa SQLite após importação e
validação de equivalência aprovadas. O caso de uso depende apenas de uma porta
``MarketMigrationGateway``; a implementação concreta vive na infraestrutura.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable

from flowscope.domain.market import DOMINIO_MERCADO


@dataclass(frozen=True)
class ResultadoValidacao:
    """Resultado das verificações de equivalência do domínio."""

    passed: bool
    checks: tuple[dict[str, object], ...] = ()

    @property
    def falhas(self: ResultadoValidacao) -> tuple[dict[str, object], ...]:
        """Lista apenas as verificações reprovadas."""
        return tuple(check for check in self.checks if not check.get("passed"))


@dataclass(frozen=True)
class RelatorioMigracaoMercado:
    """Relatório estruturado da operação de migração de mercado."""

    sucesso: bool
    estado: str
    ativo: bool
    reexecucao: bool = False
    importacoes: tuple[dict[str, object], ...] = ()
    validacao: ResultadoValidacao | None = None
    backup_path: str | None = None
    erro: str | None = None
    mensagem: str = ""
    extras: dict[str, object] = field(default_factory=dict)

    def as_dict(self: RelatorioMigracaoMercado) -> dict[str, object]:
        """Serializa o relatório em dicionário JSON-friendly."""
        return {
            "sucesso": self.sucesso,
            "dominio": DOMINIO_MERCADO,
            "estado": self.estado,
            "ativo": self.ativo,
            "reexecucao": self.reexecucao,
            "importacoes": list(self.importacoes),
            "validacao": (
                {
                    "passed": self.validacao.passed,
                    "checks": list(self.validacao.checks),
                }
                if self.validacao is not None
                else None
            ),
            "backup_path": self.backup_path,
            "erro": self.erro,
            "mensagem": self.mensagem,
            **self.extras,
        }


@runtime_checkable
class MarketMigrationGateway(Protocol):
    """Porta de infraestrutura para importar, validar e trocar a fonte ativa."""

    def active_source(self: MarketMigrationGateway) -> str:
        """Retorna a fonte ativa atual (``legacy``/``sqlite``)."""
        ...

    def importar_legado(
        self: MarketMigrationGateway,
    ) -> tuple[dict[str, object], ...]:
        """Executa os importadores legados e devolve relatórios."""
        ...

    def validar_equivalencia(
        self: MarketMigrationGateway,
    ) -> ResultadoValidacao:
        """Compara legado e banco e registra a validação."""
        ...

    def executar_cutover(self: MarketMigrationGateway) -> dict[str, object]:
        """Gera backup obrigatório e ativa SQLite."""
        ...

    def executar_rollback(self: MarketMigrationGateway) -> None:
        """Restaura o backup do cutover e volta ao legado."""
        ...


class MigrarMercadoUseCase:
    """Orquestra importar → validar → backup/cutover de forma idempotente."""

    def __init__(self: MigrarMercadoUseCase, gateway: MarketMigrationGateway) -> None:
        """Recebe a porta de migração do domínio."""
        self._gateway = gateway

    def executar(self: MigrarMercadoUseCase, *, rollback: bool = False) -> RelatorioMigracaoMercado:
        """Executa a migração explícita, ou o rollback quando solicitado."""
        if rollback:
            return self._executar_rollback()
        fonte = self._gateway.active_source()
        if fonte == "sqlite":
            return RelatorioMigracaoMercado(
                sucesso=True,
                estado="sqlite",
                ativo=True,
                reexecucao=True,
                mensagem="Domínio de mercado já está em SQLite; nada a repetir.",
            )
        try:
            importacoes = self._gateway.importar_legado()
        except Exception as exc:  # falha de lote não ativa SQLite
            return RelatorioMigracaoMercado(
                sucesso=False,
                estado=self._gateway.active_source(),
                ativo=False,
                erro=str(exc),
                mensagem="Falha na importação do legado de mercado.",
            )
        validacao = self._gateway.validar_equivalencia()
        if not validacao.passed:
            return RelatorioMigracaoMercado(
                sucesso=False,
                estado=self._gateway.active_source(),
                ativo=False,
                importacoes=importacoes,
                validacao=validacao,
                erro="validação de equivalência reprovada",
                mensagem="Cutover bloqueado; fonte legada preservada.",
            )
        try:
            cutover = self._gateway.executar_cutover()
        except Exception as exc:
            return RelatorioMigracaoMercado(
                sucesso=False,
                estado=self._gateway.active_source(),
                ativo=False,
                importacoes=importacoes,
                validacao=validacao,
                erro=str(exc),
                mensagem="Falha ao executar cutover; fonte legada preservada.",
            )
        return RelatorioMigracaoMercado(
            sucesso=True,
            estado=str(cutover.get("active_source", "sqlite")),
            ativo=True,
            importacoes=importacoes,
            validacao=validacao,
            backup_path=(
                str(cutover["backup_path"])
                if cutover.get("backup_path") is not None
                else None
            ),
            mensagem="Migração e cutover concluídos.",
        )

    def _executar_rollback(self: MigrarMercadoUseCase) -> RelatorioMigracaoMercado:
        """Executa rollback explícito restaurando o backup do cutover."""
        fonte = self._gateway.active_source()
        try:
            self._gateway.executar_rollback()
        except Exception as exc:
            return RelatorioMigracaoMercado(
                sucesso=False,
                estado=fonte,
                ativo=fonte == "sqlite",
                erro=str(exc),
                mensagem="Falha no rollback do domínio de mercado.",
            )
        return RelatorioMigracaoMercado(
            sucesso=True,
            estado=self._gateway.active_source(),
            ativo=False,
            reexecucao=False,
            mensagem="Rollback concluído; fonte legada restaurada.",
        )


__all__ = [
    "MarketMigrationGateway",
    "MigrarMercadoUseCase",
    "RelatorioMigracaoMercado",
    "ResultadoValidacao",
]
