"""Guardrails arquiteturais da fronteira SQLite.

Falha se ``sqlite3`` for importado/uma conexão for aberta fora de
``infrastructure/persistence/`` ou se ``enable_load_extension(True)`` aparecer
no código-fonte. Inclui testes sintéticos positivos e negativos do próprio
guardrail, sem alterar código de produção.
"""

from __future__ import annotations

import ast
from pathlib import Path

_SRC = Path(__file__).resolve().parents[2] / "src" / "flowscope"
_PERSISTENCE = Path("infrastructure") / "persistence"


def _is_persistence(relative_path: Path) -> bool:
    """Indica se o caminho relativo pertence à camada de persistência."""
    return relative_path.parts[:2] == _PERSISTENCE.parts


def _imports_sqlite(node: ast.AST) -> bool:
    """Detecta imports diretos ou de submódulos de ``sqlite3``."""
    if isinstance(node, ast.Import):
        return any(
            alias.name == "sqlite3" or alias.name.startswith("sqlite3.")
            for alias in node.names
        )
    if isinstance(node, ast.ImportFrom):
        return bool(node.module) and (
            node.module == "sqlite3" or node.module.startswith("sqlite3.")
        )
    return False


def _opens_sqlite_connection(node: ast.AST) -> bool:
    """Detecta chamadas sintéticas de abertura ``sqlite3.connect(...)``."""
    if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
        return False
    if node.func.attr != "connect":
        return False
    return isinstance(node.func.value, ast.Name) and node.func.value.id == "sqlite3"


def _enables_extension_loading(node: ast.AST) -> bool:
    """Detecta ``enable_load_extension(True)`` em chamadas reais."""
    if not isinstance(node, ast.Call) or not node.args:
        return False
    if isinstance(node.func, ast.Attribute):
        nome = node.func.attr
    elif isinstance(node.func, ast.Name):
        nome = node.func.id
    else:
        return False
    if nome != "enable_load_extension":
        return False
    primeiro = node.args[0]
    return isinstance(primeiro, ast.Constant) and primeiro.value is True


def find_source_violations(
    relative_path: Path, source: str
) -> list[tuple[str, str]]:
    """Retorna violações de um trecho de código para o caminho relativo."""
    arvore = ast.parse(source)
    violacoes: list[tuple[str, str]] = []
    persistencia = _is_persistence(relative_path)
    for node in ast.walk(arvore):
        if _enables_extension_loading(node):
            violacoes.append((relative_path.as_posix(), "enable_load_extension(True)"))
        if persistencia:
            continue
        if _imports_sqlite(node):
            violacoes.append((relative_path.as_posix(), "import sqlite3"))
        if _opens_sqlite_connection(node):
            violacoes.append((relative_path.as_posix(), "sqlite3.connect"))
    return violacoes


def scan_source_tree(src_dir: Path = _SRC) -> list[tuple[str, str]]:
    """Varre a árvore real de ``src/flowscope`` em busca de violações."""
    violacoes: list[tuple[str, str]] = []
    for caminho in sorted(src_dir.rglob("*.py")):
        relativo = caminho.relative_to(src_dir)
        violacoes.extend(
            find_source_violations(relativo, caminho.read_text(encoding="utf-8"))
        )
    return violacoes


class TestPersistenciaFronteiras:
    """Verifica que SQLite e extensões ficam restritos à persistência."""

    def test_codigo_real_sem_violacoes(self) -> None:
        """Nenhum módulo de produção pode importar SQLite fora da persistência."""
        assert scan_source_tree() == []

    def test_guardrail_detecta_import_e_conexao_sinteticos(self) -> None:
        """Caso positivo: import e conexão fora da persistência são flagrados."""
        fonte = (
            "import sqlite3\n"
            "def abrir():\n"
            "    return sqlite3.connect(':memory:')\n"
        )
        violacoes = find_source_violations(Path("domain/exemplo.py"), fonte)
        assert (Path("domain/exemplo.py").as_posix(), "import sqlite3") in violacoes
        assert (Path("domain/exemplo.py").as_posix(), "sqlite3.connect") in violacoes

    def test_guardrail_nao_flagra_codigo_limpo(self) -> None:
        """Caso negativo: código sem SQLite não gera violações."""
        fonte = "from pathlib import Path\n\nVALOR = Path('x')\n"
        assert find_source_violations(Path("application/exemplo.py"), fonte) == []

    def test_guardrail_detecta_ativacao_de_extensao(self) -> None:
        """Ativar extensões dinâmicas reprova mesmo dentro da persistência."""
        fonte = (
            "def habilitar(conexao):\n"
            "    conexao.enable_load_extension(True)\n"
        )
        relativo = Path("infrastructure/persistence/exemplo.py")
        assert (
            relativo.as_posix(),
            "enable_load_extension(True)",
        ) in find_source_violations(relativo, fonte)

    def test_guardrail_permite_sqlite_na_persistencia(self) -> None:
        """A camada de persistência é o único ponto autorizado a importar SQLite."""
        fonte = "import sqlite3\n"
        relativo = Path("infrastructure/persistence/exemplo.py")
        assert find_source_violations(relativo, fonte) == []
