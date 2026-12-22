"""Exceções da camada de persistência local.

As exceções traduzem falhas do driver SQLite para a linguagem da aplicação,
sem vazar detalhes indiscriminados do ``sqlite3`` para as camadas externas.
"""

from __future__ import annotations


class PersistenceError(RuntimeError):
    """Erro base da infraestrutura de persistência."""


class PersistenceConnectionError(PersistenceError):
    """Falha ao abrir ou preparar uma conexão SQLite."""


class PersistenceTransactionError(PersistenceError):
    """Falha no controle transacional de uma unidade de trabalho."""


class PersistenceSecurityError(PersistenceError):
    """Falha ao aplicar a configuração de segurança da conexão."""


class PersistenceValidationError(PersistenceError):
    """Entrada externa ou arquivo candidato inválido para persistência."""


class PersistenceDecimalError(PersistenceError):
    """Conversão decimal inválida, com perda de precisão ou overflow."""


class PersistenceMigrationError(PersistenceError):
    """Falha na execução ou no controle de migrações de schema."""


class PersistenceBackupError(PersistenceError):
    """Falha ao gerar, validar ou promover um backup."""


class PersistenceRestoreError(PersistenceError):
    """Falha ao restaurar um backup sem danificar o banco atual."""


class PersistenceIntegrityError(PersistenceError):
    """Falha detectada ao verificar a integridade do banco."""


class PersistenceImportError(PersistenceError):
    """Falha no framework de importação legada."""


class PersistenceCutoverError(PersistenceError):
    """Falha no contrato de validação ou cutover de um domínio."""
