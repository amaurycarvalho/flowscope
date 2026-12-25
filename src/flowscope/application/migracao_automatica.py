"""Orquestrador da migração e cutover automáticos por domínio.

Executa, na ordem de dependência, importar → validar → backup/cutover para cada
domínio ainda em ``legacy``, sob exclusividade de escrita. Falhas são isoladas
por domínio, registradas e recuperáveis na execução seguinte.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping
from pathlib import Path

from flowscope.application.migracao_eventos import (
    ROTULOS_DOMINIOS,
    EmissorProgresso,
    EventoProgressoMigracao,
    detalhes_validacao,
    emitir_evento,
    evento_final_migracao,
    resumo_importacao,
)
from flowscope.application.migracao_relatorio import (
    RelatorioMigracaoAutomatica,
    ResultadoDominioAutomacao,
    backup_path,
    sem_dados,
    sem_registros_validos,
)

#: Ordem determinística de dependência entre os domínios de persistência.
DOMINIOS_MIGRACAO: tuple[str, ...] = (
    "mercado",
    "fundamentos",
    "direitos_obrigacoes",
    "motores_analiticos",
    "documentos_noticias",
    "mapa_mental",
    "avaliacoes_qualitativas",
    "performance",
    "calendario",
    "cache_metadados",
)


class OrquestradorMigracaoAutomatica:
    """Executa a automação dos domínios sob lock exclusivo."""

    def __init__(
        self: OrquestradorMigracaoAutomatica,
        dominios: Mapping[str, object],
        *,
        lock: object | None = None,
        espera_lock: float = 0.0,
        logger: logging.Logger | None = None,
        ordem: tuple[str, ...] = DOMINIOS_MIGRACAO,
    ) -> None:
        """Recebe gateways por domínio, o lock e a ordem de dependência."""
        self._dominios = dict(dominios)
        self._lock = lock
        self._espera_lock = espera_lock
        self._logger = logger or logging.getLogger("flowscope")
        self._ordem = tuple(ordem) + tuple(
            nome for nome in sorted(self._dominios) if nome not in ordem
        )

    def dominios_pendentes(self: OrquestradorMigracaoAutomatica) -> tuple[str, ...]:
        """Lista os domínios ainda fora de SQLite, preservando a ordem."""
        pendentes: list[str] = []
        for nome in self._ordem:
            gateway = self._dominios.get(nome)
            if gateway is None:
                continue
            try:
                fonte = str(gateway.active_source())  # type: ignore[attr-defined]
            except Exception:
                pendentes.append(nome)
                continue
            if fonte == "sqlite":
                continue
            if not self._gateway_tem_legado(gateway):
                continue
            pendentes.append(nome)
        return tuple(pendentes)

    @staticmethod
    def _gateway_tem_legado(gateway: object) -> bool:
        """Consulta o gateway sobre legado elegível; ausência mantém pendente."""
        verificar = getattr(gateway, "possui_legado", None)
        if not callable(verificar):
            return True
        try:
            return bool(verificar())
        except Exception:
            return True

    def executar(
        self: OrquestradorMigracaoAutomatica,
        *,
        ao_progresso: Callable[[EventoProgressoMigracao], None] | None = None,
    ) -> RelatorioMigracaoAutomatica:
        """Executa importar/validar/cutover para cada domínio em ``legacy``."""
        bloqueio = self._relatorio_bloqueio(ao_progresso)
        if bloqueio is not None:
            return bloqueio
        try:
            pendentes = set(self.dominios_pendentes())
            total = max(len(pendentes) * 3, 1)
            resultados = self._executar_dominios(
                pendentes, total, ao_progresso
            )
        finally:
            self._liberar_lock()
        relatorio = RelatorioMigracaoAutomatica(
            resultados=resultados,
            mensagem="Migração automática concluída.",
        )
        self._registrar_resultados(relatorio)
        emitir_evento(
            ao_progresso,
            evento_final_migracao(
                total,
                tuple(item.dominio for item in relatorio.falhas),
            ),
        )
        return relatorio

    def _relatorio_bloqueio(
        self: OrquestradorMigracaoAutomatica,
        ao_progresso: Callable[[EventoProgressoMigracao], None] | None,
    ) -> RelatorioMigracaoAutomatica | None:
        """Retorna relatório de bloqueio quando o lock não pôde ser obtido."""
        if self._adquirir_lock():
            return None
        self._logger.warning(
            "Migração automática bloqueada: lock global em uso"
        )
        mensagem = (
            "Outra operação de escrita está em andamento; a migração "
            "automática será retomada na próxima execução."
        )
        emitir_evento(
            ao_progresso,
            EventoProgressoMigracao(
                None,
                "bloqueado",
                f"Migração bloqueada: {mensagem}",
                0,
                1,
                "warning",
            ),
        )
        return RelatorioMigracaoAutomatica(
            bloqueado=True,
            erro="operacao_em_andamento",
            mensagem=mensagem,
        )

    def _executar_dominios(
        self: OrquestradorMigracaoAutomatica,
        pendentes: set[str],
        total: int,
        ao_progresso: Callable[[EventoProgressoMigracao], None] | None,
    ) -> tuple[ResultadoDominioAutomacao, ...]:
        """Percorre os domínios emitindo progresso apenas para pendentes."""
        resultados: list[ResultadoDominioAutomacao] = []
        base = 0
        for nome in self._ordem:
            if nome not in self._dominios:
                continue
            emissor = (
                EmissorProgresso(ao_progresso, nome, base, total)
                if ao_progresso is not None and nome in pendentes
                else None
            )
            resultados.append(self._processar_dominio(nome, emissor))
            if nome in pendentes:
                base += 3
        return tuple(resultados)

    def _registrar_resultados(
        self: OrquestradorMigracaoAutomatica,
        relatorio: RelatorioMigracaoAutomatica,
    ) -> None:
        """Registra no log do aplicativo os desfechos dos domínios."""
        for item in relatorio.resultados:
            if item.status == "migrado":
                self._logger.info(
                    "Migração automática: %s ativado em SQLite",
                    item.dominio,
                )
            elif item.status == "falha":
                self._logger.warning(
                    "Migração automática: falha em %s (%s); legado preservado",
                    item.dominio,
                    item.erro,
                )

    def _adquirir_lock(self: OrquestradorMigracaoAutomatica) -> bool:
        """Adquire o lock global quando configurado."""
        if self._lock is None:
            return True
        try:
            self._lock.adquirir(esperar=self._espera_lock)  # type: ignore[attr-defined]
        except Exception:
            return False
        return True

    def _liberar_lock(self: OrquestradorMigracaoAutomatica) -> None:
        """Libera o lock global quando adquirido."""
        if self._lock is not None:
            self._lock.liberar()  # type: ignore[attr-defined]

    def _processar_dominio(
        self: OrquestradorMigracaoAutomatica,
        dominio: str,
        emissor: EmissorProgresso | None = None,
    ) -> ResultadoDominioAutomacao:
        """Executa um domínio isolando falhas e preservando o legado."""
        gateway = self._dominios[dominio]
        try:
            fonte = str(gateway.active_source())  # type: ignore[attr-defined]
        except Exception as exc:
            if emissor is not None:
                emissor.emitir(
                    "erro",
                    f"não foi possível ler o estado atual: {exc}",
                    3,
                    "error",
                )
            return self._falha(dominio, f"falha ao ler fonte ativa: {exc}")
        if fonte == "sqlite":
            if emissor is not None:
                emissor.emitir("estado", "já está ativo em SQLite.", 3)
            return ResultadoDominioAutomacao(
                dominio=dominio,
                status="sqlite_ja_ativo",
                ativo=True,
                reexecucao=True,
            )
        if not self._gateway_tem_legado(gateway):
            if emissor is not None:
                emissor.emitir(
                    "concluido",
                    "nenhum dado legado elegível encontrado.",
                    3,
                )
            return ResultadoDominioAutomacao(
                dominio=dominio,
                status="sem_legado",
                ativo=False,
            )
        return self._migrar_dominio(dominio, gateway, emissor)

    def _migrar_dominio(
        self: OrquestradorMigracaoAutomatica,
        dominio: str,
        gateway: object,
        emissor: EmissorProgresso | None = None,
    ) -> ResultadoDominioAutomacao:
        """Executa importar → validar → cutover de um domínio em ``legacy``."""
        if emissor is not None:
            emissor.emitir("importacao", "importando dados legados...", 0)
        try:
            importacoes = tuple(gateway.importar_legado())  # type: ignore[attr-defined]
        except Exception as exc:
            if emissor is not None:
                emissor.emitir(
                    "importacao",
                    f"falha na importação: {exc}",
                    3,
                    "error",
                )
            return self._falha(dominio, f"falha na importação: {exc}")
        if emissor is not None:
            emissor.emitir(
                "importacao",
                f"importação concluída ({resumo_importacao(importacoes)}).",
                1,
                "success",
            )
        if sem_dados(importacoes):
            if emissor is not None:
                emissor.emitir(
                    "concluido",
                    "nenhum dado legado elegível encontrado.",
                    3,
                )
            return ResultadoDominioAutomacao(
                dominio=dominio,
                status="sem_legado",
                ativo=False,
                importacoes=importacoes,
            )
        if sem_registros_validos(importacoes):
            if emissor is not None:
                emissor.emitir(
                    "importacao",
                    "a importação não produziu registros válidos.",
                    3,
                    "error",
                )
            return self._falha(
                dominio,
                "importação não produziu registros válidos",
                importacoes=importacoes,
            )
        return self._validar_e_cutover(dominio, gateway, importacoes, emissor)

    def _validar_e_cutover(
        self: OrquestradorMigracaoAutomatica,
        dominio: str,
        gateway: object,
        importacoes: tuple[dict[str, object], ...],
        emissor: EmissorProgresso | None = None,
    ) -> ResultadoDominioAutomacao:
        """Valida equivalência e ativa SQLite após backup verificado."""
        if emissor is not None:
            emissor.emitir(
                "validacao",
                "validando equivalência entre legado e SQLite...",
                1,
            )
        validacao = self._validar_dominio(
            dominio, gateway, importacoes, emissor
        )
        if isinstance(validacao, ResultadoDominioAutomacao):
            return validacao
        return self._executar_cutover_dominio(
            dominio, gateway, importacoes, validacao, emissor
        )

    def _validar_dominio(
        self: OrquestradorMigracaoAutomatica,
        dominio: str,
        gateway: object,
        importacoes: tuple[dict[str, object], ...],
        emissor: EmissorProgresso | None,
    ) -> object:
        """Executa a equivalência e devolve a validação ou a falha."""
        try:
            validacao = gateway.validar_equivalencia()  # type: ignore[attr-defined]
        except Exception as exc:
            return self._falha_com_emissao(
                dominio,
                f"falha na validação de equivalência: {exc}",
                importacoes,
                None,
                emissor,
                "validacao",
                f"falha na validação de equivalência: {exc}",
            )
        if bool(getattr(validacao, "passed", False)):
            if emissor is not None:
                emissor.emitir(
                    "validacao",
                    "equivalência aprovada.",
                    2,
                    "success",
                )
            return validacao
        detalhe = detalhes_validacao(validacao)
        mensagem = "validação de equivalência reprovada"
        if detalhe:
            mensagem = f"{mensagem}: {detalhe}"
        return self._falha_com_emissao(
            dominio,
            "validação de equivalência reprovada",
            importacoes,
            validacao,
            emissor,
            "validacao",
            mensagem,
        )

    def _executar_cutover_dominio(
        self: OrquestradorMigracaoAutomatica,
        dominio: str,
        gateway: object,
        importacoes: tuple[dict[str, object], ...],
        validacao: object,
        emissor: EmissorProgresso | None,
    ) -> ResultadoDominioAutomacao:
        """Executa o cutover com backup, ativa SQLite e monta o resultado."""
        if emissor is not None:
            emissor.emitir(
                "cutover",
                "gerando backup e ativando SQLite...",
                2,
            )
        try:
            cutover = gateway.executar_cutover()  # type: ignore[attr-defined]
        except Exception as exc:
            return self._falha_com_emissao(
                dominio,
                f"falha no cutover: {exc}",
                importacoes,
                validacao,
                emissor,
                "cutover",
                f"falha no cutover: {exc}",
            )
        backup = backup_path(cutover)
        if emissor is not None:
            mensagem = "ativado em SQLite."
            if backup:
                mensagem = f"{mensagem} Backup: {Path(backup).name}."
            emissor.emitir("cutover", mensagem, 3, "success")
        return ResultadoDominioAutomacao(
            dominio=dominio,
            status="migrado",
            ativo=True,
            importacoes=importacoes,
            validacao=validacao,
            backup_path=backup,
        )

    def _falha_com_emissao(
        self: OrquestradorMigracaoAutomatica,
        dominio: str,
        erro: str,
        importacoes: tuple[dict[str, object], ...],
        validacao: object | None,
        emissor: EmissorProgresso | None,
        etapa: str,
        mensagem: str,
    ) -> ResultadoDominioAutomacao:
        """Publica a falha no progresso e devolve o resultado do domínio."""
        if emissor is not None:
            emissor.emitir(etapa, mensagem, 3, "error")
        return self._falha(
            dominio,
            erro,
            importacoes=importacoes,
            validacao=validacao,
        )

    def _falha(
        self: OrquestradorMigracaoAutomatica,
        dominio: str,
        erro: str,
        *,
        importacoes: tuple[dict[str, object], ...] = (),
        validacao: object | None = None,
    ) -> ResultadoDominioAutomacao:
        """Monta o desfecho de falha de um domínio."""
        return ResultadoDominioAutomacao(
            dominio=dominio,
            status="falha",
            ativo=False,
            importacoes=importacoes,
            validacao=validacao,
            erro=erro,
        )


__all__ = [
    "DOMINIOS_MIGRACAO",
    "ROTULOS_DOMINIOS",
    "EventoProgressoMigracao",
    "OrquestradorMigracaoAutomatica",
    "RelatorioMigracaoAutomatica",
    "ResultadoDominioAutomacao",
]
