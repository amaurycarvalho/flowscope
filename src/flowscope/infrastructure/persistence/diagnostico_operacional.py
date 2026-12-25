"""Relatório operacional read-only da persistência local."""

from __future__ import annotations

import logging
import sqlite3
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from flowscope.infrastructure.persistence.database import DatabaseManager
from flowscope.infrastructure.persistence.diagnostics import (
    PersistenceDiagnostics,
    detect_compiled_capabilities,
)
from flowscope.infrastructure.persistence.errors import (
    PersistenceError,
    PersistenceValidationError,
)
from flowscope.infrastructure.persistence.housekeeping_references import REFERENCIAS
from flowscope.infrastructure.persistence.maintenance_journal import (
    JournalManutencao,
)
from flowscope.infrastructure.persistence.paths import DataPaths
from flowscope.infrastructure.persistence.sql import execute as execute_sql

_LOGGER = logging.getLogger("flowscope")

#: Limite de amostra por classe de ausência.
LIMITE_AMOSTRA = 20

#: Tabelas operacionais com contagem barata no relatório.
_TABELAS_OPERACIONAIS = (
    "import_runs",
    "import_items",
    "cutover_state",
    "housekeeping_runs",
    "maintenance_runs",
    "cache_estado",
)


class DiagnosticoOperacional:
    """Compõe o relatório operacional sem executar ``integrity_check``."""

    def __init__(
        self: DiagnosticoOperacional,
        manager: DatabaseManager,
        paths: DataPaths,
        diagnostics: PersistenceDiagnostics | None = None,
    ) -> None:
        """Recebe o gerenciador, os caminhos e o diagnóstico de runtime."""
        self._manager = manager
        self._paths = paths
        self._diagnostics = diagnostics or PersistenceDiagnostics(manager)
        self._journal = JournalManutencao(manager)

    def relatorio(self: DiagnosticoOperacional) -> dict[str, object]:
        """Monta o relatório operacional completo, somente leitura."""
        snapshot = self._diagnostics.snapshot()
        return {
            "sucesso": True,
            "runtime": asdict(snapshot),
            "arquivos": self._arquivos(),
            "backup": self._estado_backups(),
            "dominios": self._dominios(),
            "integridade": self._journal.ultimo_resultado("integrity"),
            "manutencoes": self._journal.ultimos_resultados(),
            "referencias_ausentes": self._ausencias(),
            "estatisticas_tabelas": self._estatisticas_tabelas(),
        }

    def _arquivos(self: DiagnosticoOperacional) -> dict[str, object]:
        """Descreve caminho e tamanhos do banco e arquivos auxiliares."""
        db_path = self._manager.db_path
        return {
            "banco": str(db_path),
            "banco_bytes": _tamanho(db_path),
            "wal": str(Path(f"{db_path}-wal")),
            "wal_bytes": _tamanho(Path(f"{db_path}-wal")),
            "shm": str(Path(f"{db_path}-shm")),
            "shm_bytes": _tamanho(Path(f"{db_path}-shm")),
            "backups_dir": str(self._paths.backups_dir),
            "backups_bytes": self._estado_backups()["tamanho_total_bytes"],
        }

    def _estado_backups(self: DiagnosticoOperacional) -> dict[str, object]:
        """Resume quantidade, tamanho total e último backup promovido."""
        arquivos = _backups_ordenados(self._paths.backups_dir)
        infos = [_info_backup(caminho) for caminho in arquivos]
        ultimo = infos[-1] if infos else None
        return {
            "quantidade": len(infos),
            "tamanho_total_bytes": sum(
                int(info["size_bytes"]) for info in infos
            ),
            "ultimo": ultimo,
        }

    def _dominios(self: DiagnosticoOperacional) -> list[dict[str, object]]:
        """Lista o estado de cutover por domínio."""
        linhas = _consultar(
            self._manager,
            "SELECT domain, active_source, equivalence_validated, "
            "backup_path, updated_at FROM cutover_state ORDER BY domain",
        )
        return [
            {
                "domain": str(linha[0]),
                "active_source": str(linha[1]),
                "equivalence_validated": bool(linha[2]),
                "backup_path": str(linha[3]) if linha[3] is not None else None,
                "updated_at": str(linha[4]),
            }
            for linha in linhas
        ]

    def _ausencias(self: DiagnosticoOperacional) -> dict[str, object]:
        """Consulta referências ausentes, URLs, caminhos inválidos e órfãos."""
        acumulador = _AcumuladorAusencias()
        self._varrer_referencias(acumulador)
        self._varrer_backups_cutover(acumulador)
        self._varrer_payloads_cache(acumulador)
        return acumulador.como_dict()

    def _varrer_referencias(
        self: DiagnosticoOperacional, acumulador: _AcumuladorAusencias
    ) -> None:
        """Avalia as colunas de referência compartilhadas com o housekeeping."""
        for tabela, coluna in REFERENCIAS:
            sql = (
                f"SELECT DISTINCT {coluna} FROM {tabela} "
                f"WHERE {coluna} IS NOT NULL AND {coluna} <> ''"
            )
            for linha in _consultar(self._manager, sql):
                valor = str(linha[0])
                self._classificar_valor(acumulador, tabela, coluna, valor)

    def _classificar_valor(
        self: DiagnosticoOperacional,
        acumulador: _AcumuladorAusencias,
        tabela: str,
        coluna: str,
        valor: str,
    ) -> None:
        """Classifica um valor de referência como URL, inválido ou ausente."""
        item = {"tabela": tabela, "coluna": coluna, "valor": valor}
        if _e_url(valor):
            acumulador.adicionar("urls_ignoradas", item)
            return
        try:
            caminho = self._paths.resolve_legacy_path(valor)
        except PersistenceValidationError as exc:
            acumulador.adicionar(
                "caminhos_invalidos", {**item, "motivo": str(exc)}
            )
            return
        if not caminho.exists():
            acumulador.adicionar("referencias_ausentes", item)

    def _varrer_backups_cutover(
        self: DiagnosticoOperacional, acumulador: _AcumuladorAusencias
    ) -> None:
        """Verifica ausência dos backups registrados em ``cutover_state``."""
        linhas = _consultar(
            self._manager,
            "SELECT domain, backup_path FROM cutover_state "
            "WHERE backup_path IS NOT NULL AND backup_path <> ''",
        )
        for linha in linhas:
            caminho = Path(str(linha[1]))
            if not caminho.exists():
                acumulador.adicionar(
                    "backups_cutover_ausentes",
                    {"dominio": str(linha[0]), "caminho": str(caminho)},
                )

    def _varrer_payloads_cache(
        self: DiagnosticoOperacional, acumulador: _AcumuladorAusencias
    ) -> None:
        """Verifica payloads de ``cache_estado`` ausentes ou inválidos."""
        linhas = _consultar(
            self._manager,
            "SELECT chave, payload_relativo FROM cache_estado "
            "WHERE payload_relativo IS NOT NULL AND payload_relativo <> ''",
        )
        raiz = self._paths.cache_dir.resolve()
        for linha in linhas:
            relativo = str(linha[1])
            item = {"chave": str(linha[0]), "valor": relativo}
            try:
                caminho = _resolver_no_cache(raiz, relativo)
            except ValueError as exc:
                acumulador.adicionar(
                    "caminhos_invalidos", {**item, "motivo": str(exc)}
                )
                continue
            if not caminho.exists():
                acumulador.adicionar("payloads_ausentes", item)

    def _estatisticas_tabelas(
        self: DiagnosticoOperacional,
    ) -> dict[str, object]:
        """Reporta estatísticas por tabela via ``dbstat`` quando disponível."""
        with self._manager.connection() as conn:
            capacidades = detect_compiled_capabilities(conn)
            contagens = _contagens_operacionais(conn)
            if not capacidades.get("dbstat", False):
                return {
                    "disponivel": False,
                    "motivo": "capacidade_ausente",
                    "tabelas": [],
                    "contagens_operacionais": contagens,
                }
            try:
                linhas = conn.execute(
                    "SELECT name, SUM(pgsize) AS bytes FROM dbstat "
                    "GROUP BY name ORDER BY bytes DESC, name"
                ).fetchall()
            except Exception:
                _LOGGER.debug(
                    "Diagnóstico: dbstat indisponível na consulta",
                    exc_info=True,
                )
                return {
                    "disponivel": False,
                    "motivo": "consulta_indisponivel",
                    "tabelas": [],
                    "contagens_operacionais": contagens,
                }
        return {
            "disponivel": True,
            "motivo": None,
            "tabelas": [
                {"tabela": str(linha[0]), "bytes": int(linha[1])}
                for linha in linhas
            ],
            "contagens_operacionais": contagens,
        }


class _AcumuladorAusencias:
    """Acumula contagens e amostras limitadas por classe."""

    def __init__(self: _AcumuladorAusencias) -> None:
        """Inicializa as classes conhecidas."""
        self._classes = {
            "referencias_ausentes": [],
            "urls_ignoradas": [],
            "caminhos_invalidos": [],
            "backups_cutover_ausentes": [],
            "payloads_ausentes": [],
        }
        self._totais = {classe: 0 for classe in self._classes}

    def adicionar(
        self: _AcumuladorAusencias, classe: str, item: dict[str, object]
    ) -> None:
        """Adiciona um item à classe, respeitando o limite de amostra."""
        self._totais[classe] += 1
        if len(self._classes[classe]) < LIMITE_AMOSTRA:
            self._classes[classe].append(item)

    def como_dict(self: _AcumuladorAusencias) -> dict[str, object]:
        """Serializa o relatório de ausências."""
        return {
            classe: {
                "total": self._totais[classe],
                "amostra": list(itens),
            }
            for classe, itens in self._classes.items()
        }


def _tamanho(path: Path) -> int:
    """Retorna o tamanho do arquivo em bytes ou zero se ausente."""
    try:
        return path.stat().st_size
    except OSError:
        return 0


def _backups_ordenados(diretorio: Path) -> list[Path]:
    """Lista backups promovidos em ordem cronológica estável."""
    if not diretorio.exists():
        return []
    arquivos = [
        caminho for caminho in diretorio.glob("flowscope-*.db") if caminho.is_file()
    ]
    return sorted(arquivos, key=lambda p: (p.stat().st_mtime, p.name))


def _info_backup(caminho: Path) -> dict[str, object]:
    """Extrai metadados básicos de um arquivo de backup."""
    stat = caminho.stat()
    return {
        "path": str(caminho),
        "nome": caminho.name,
        "size_bytes": stat.st_size,
        "modificado_em": datetime.fromtimestamp(
            stat.st_mtime, tz=UTC
        ).isoformat(),
    }


def _e_url(valor: str) -> bool:
    """Indica se o valor é uma URL HTTP/HTTPS que não deve ser checada."""
    normalizado = valor.strip().lower()
    return normalizado.startswith(("http://", "https://"))


def _resolver_no_cache(raiz: Path, relativo: str) -> Path:
    """Resolve caminho relativo de payload sem permitir escape do cache."""
    candidato = (raiz / relativo).resolve()
    try:
        candidato.relative_to(raiz)
    except ValueError as exc:
        raise ValueError(f"Caminho fora do cache: {relativo}") from exc
    return candidato


def _consultar(
    manager: DatabaseManager, sql: str
) -> list[tuple[object, ...]]:
    """Executa uma consulta read-only tolerando tabela ausente."""
    try:
        with manager.connection() as conn:
            conn.execute("PRAGMA query_only = ON")
            return list(conn.execute(sql).fetchall())
    except PersistenceError:
        _LOGGER.debug("Diagnóstico: consulta indisponível", exc_info=True)
        return []


def _contagens_operacionais(conn: sqlite3.Connection) -> dict[str, int]:
    """Retorna contagens baratas das tabelas operacionais existentes."""
    contagens: dict[str, int] = {}
    for tabela in _TABELAS_OPERACIONAIS:
        try:
            linha = execute_sql(
                conn, f"SELECT COUNT(*) FROM {tabela}"
            ).fetchone()
        except Exception:
            _LOGGER.debug(
                "Diagnóstico: contagem indisponível para %s",
                tabela,
                exc_info=True,
            )
            continue
        contagens[tabela] = int(linha[0]) if linha is not None else 0
    return contagens


__all__ = ["LIMITE_AMOSTRA", "DiagnosticoOperacional"]
