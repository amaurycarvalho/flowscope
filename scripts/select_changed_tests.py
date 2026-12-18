#!/usr/bin/env python3
"""Select and run tests impacted by changed files in CI."""

from __future__ import annotations

import argparse
import ast
import subprocess
import sys
from collections import defaultdict, deque
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

REPO_ROOT = Path(__file__).resolve().parent.parent

GLOBAL_EXACT = {
    "Makefile",
    "pyproject.toml",
    "flowscope.spec",
    "release-please-config.json",
    ".release-please-manifest.json",
}
GLOBAL_PREFIXES = (".github/", "scripts/")
NO_IMPACT_PREFIXES = (
    "docs/",
    "openspec/",
    ".agents/",
    ".opencode/",
    "src/flowscope/icons/",
)
NO_IMPACT_EXACT = {"LICENSE", "README.md", "CHANGELOG.md", "CONTRIBUTING.md"}


@dataclass(frozen=True)
class Selection:
    """Result of test selection."""

    mode: str
    tests: tuple[str, ...] = ()
    reason: str = ""


def _git(args: Sequence[str], root: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=root,
        text=True,
        capture_output=True,
        check=False,
    )


def _is_zero_ref(ref: str) -> bool:
    return bool(ref) and set(ref) <= {"0"}


def _rev_exists(ref: str, root: Path) -> bool:
    return _git(["cat-file", "-e", f"{ref}^{{commit}}"], root).returncode == 0


def _is_ancestor(base: str, head: str, root: Path) -> bool:
    return _git(["merge-base", "--is-ancestor", base, head], root).returncode == 0


def _merge_base(head: str, root: Path) -> str | None:
    for candidate in ("origin/main", "main"):
        if not _rev_exists(candidate, root):
            continue
        result = _git(["merge-base", candidate, head], root)
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.strip()
    return None


def _diff_files(base: str, head: str, root: Path) -> list[str] | None:
    result = _git(["diff", "--name-only", base, head], root)
    if result.returncode != 0:
        return None
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def changed_files_from_git(
    base_ref: str | None, head_ref: str | None, root: Path = REPO_ROOT
) -> list[str] | None:
    """Resolve changed files for the pushed range, or None when indeterminate."""
    head = (head_ref or "HEAD").strip()
    if not _rev_exists(head, root):
        return None
    base = (base_ref or "").strip()
    if not base or _is_zero_ref(base):
        merge_base = _merge_base(head, root)
        return _diff_files(merge_base, head, root) if merge_base else None
    if not _rev_exists(base, root) or not _is_ancestor(base, head, root):
        return None
    return _diff_files(base, head, root)


def _is_test_file(path: str) -> bool:
    return (
        path.startswith("tests/")
        and path.endswith(".py")
        and Path(path).name.startswith("test_")
    )


def _is_no_impact(path: str) -> bool:
    if path in NO_IMPACT_EXACT or path.endswith(".md"):
        return True
    return path.startswith(NO_IMPACT_PREFIXES)


def _is_global(path: str) -> bool:
    if path in GLOBAL_EXACT:
        return True
    if path.startswith(GLOBAL_PREFIXES):
        return True
    if path.startswith("tests/") and not _is_test_file(path):
        return True
    return Path(path).name == "conftest.py"


def _module_name(root_folder: Path, path: Path) -> str:
    relative = path.relative_to(root_folder).with_suffix("")
    parts = list(relative.parts)
    if parts and parts[-1] == "__init__":
        parts.pop()
    if root_folder.name == "tests":
        return ".".join(["tests", *parts])
    return ".".join(parts)


def _resolve_import_from(node: ast.ImportFrom, module: str, is_package: bool) -> set[str]:
    if node.level == 0:
        base = node.module or ""
    else:
        package_parts = module.split(".") if is_package else module.split(".")[:-1]
        keep = len(package_parts) - (node.level - 1)
        if keep < 0:
            return set()
        parts = package_parts[:keep]
        if node.module:
            parts.extend(node.module.split("."))
        base = ".".join(parts)
    found = {base} if base else set()
    for alias in node.names:
        if alias.name != "*":
            found.add(f"{base}.{alias.name}" if base else alias.name)
    return found


def _parse_imports(source: str, module: str, is_package: bool) -> set[str] | None:
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None
    imports: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imports.update(_resolve_import_from(node, module, is_package))
    return imports


def _collect_modules(root: Path, folder: str) -> dict[str, tuple[str, set[str]]] | None:
    base = root / folder
    if not base.is_dir():
        return {}
    modules: dict[str, tuple[str, set[str]]] = {}
    for file in sorted(base.rglob("*.py")):
        rel = file.relative_to(root).as_posix()
        module = _module_name(base, file)
        try:
            source = file.read_text(encoding="utf-8")
        except OSError:
            return None
        imports = _parse_imports(source, module, file.name == "__init__.py")
        if imports is None:
            return None
        modules[module] = (rel, imports)
    return modules


def _build_graph(root: Path) -> tuple[dict[str, str], dict[str, set[str]]] | None:
    modules: dict[str, tuple[str, set[str]]] = {}
    for folder in ("src", "tests"):
        collected = _collect_modules(root, folder)
        if collected is None:
            return None
        modules.update(collected)
    file_by_module = {module: rel for module, (rel, _) in modules.items()}
    reverse: dict[str, set[str]] = defaultdict(set)
    for importer, (_, imports) in modules.items():
        for imported in imports:
            if imported in modules:
                reverse[imported].add(importer)
    return file_by_module, reverse


def _impacted_modules(changed: Iterable[str], reverse: dict[str, set[str]]) -> set[str]:
    impacted = set(changed)
    queue = deque(changed)
    while queue:
        module = queue.popleft()
        for dependent in reverse.get(module, set()):
            if dependent not in impacted:
                impacted.add(dependent)
                queue.append(dependent)
    return impacted


def _source_module(path: str) -> str:
    relative = Path(path).with_suffix("")
    parts = list(relative.parts)[1:]
    if parts and parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def _select_from_source(
    source_paths: list[str], test_paths: set[str], root: Path
) -> Selection:
    graph = _build_graph(root)
    if graph is None:
        return Selection("full", reason="source graph unavailable")
    file_by_module, reverse = graph
    changed_modules: set[str] = set()
    for path in source_paths:
        module = _source_module(path)
        if module not in file_by_module:
            return Selection("full", reason=f"unknown source module: {path}")
        changed_modules.add(module)
    impacted = _impacted_modules(changed_modules, reverse)
    selected = set(test_paths)
    for module in impacted:
        path = file_by_module[module]
        if _is_test_file(path):
            selected.add(path)
    if not selected:
        return Selection("full", reason="no tests mapped to changed source")
    return Selection("tests", tuple(sorted(selected)), "source/test dependencies")


def _classify_paths(
    changed_files: Sequence[str], root: Path
) -> tuple[list[str], set[str], bool] | Selection:
    source_paths: list[str] = []
    test_paths: set[str] = set()
    for path in changed_files:
        if _is_global(path):
            return Selection("full", reason=f"global file changed: {path}")
        if _is_no_impact(path):
            continue
        if path.startswith("src/"):
            if not path.endswith(".py") or Path(path).name == "__init__.py":
                return Selection("full", reason=f"unmapped source file changed: {path}")
            source_paths.append(path)
            continue
        if _is_test_file(path):
            if not (root / path).is_file():
                return Selection("full", reason=f"removed test file changed: {path}")
            test_paths.add(path)
            continue
        return Selection("full", reason=f"unmapped file changed: {path}")
    return source_paths, test_paths, bool(source_paths or test_paths)


def select_tests(changed_files: Sequence[str], root: Path = REPO_ROOT) -> Selection:
    """Select tests impacted by changed files with fail-safe fallback."""
    normalized = [path.strip().replace("\\", "/") for path in changed_files if path.strip()]
    if not normalized:
        return Selection("none", reason="no changed files")
    classified = _classify_paths(normalized, root)
    if isinstance(classified, Selection):
        return classified
    source_paths, test_paths, has_changes = classified
    if not has_changes:
        return Selection("none", reason="no test-impacting changes")
    if source_paths:
        return _select_from_source(source_paths, test_paths, root)
    return Selection("tests", tuple(sorted(test_paths)), "changed test files")


def pytest_command(selection: Selection) -> list[str]:
    """Build the pytest command without the full-gate coverage threshold."""
    if selection.mode == "none":
        return []
    command = [sys.executable, "-m", "pytest", "--tb=short"]
    if selection.mode == "tests":
        command.extend(selection.tests)
    return command


def run_pytest(selection: Selection, root: Path = REPO_ROOT) -> int:
    """Execute pytest for the selected mode."""
    command = pytest_command(selection)
    if not command:
        print("test-ci: no tests impacted")
        return 0
    result = subprocess.run(command, cwd=root, check=False)
    return result.returncode


def main(argv: list[str] | None = None) -> int:
    """Select impacted tests from the pushed diff and run pytest."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="")
    parser.add_argument("--head", default="HEAD")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    changed = changed_files_from_git(args.base, args.head, REPO_ROOT)
    if changed is None:
        selection = Selection("full", reason="diff range indeterminate")
    else:
        selection = select_tests(changed, REPO_ROOT)

    if selection.mode == "full":
        print(f"test-ci: full suite ({selection.reason})")
    elif selection.mode == "none":
        print(f"test-ci: no tests ({selection.reason})")
    else:
        print(f"test-ci: {len(selection.tests)} tests ({selection.reason})")
        for test in selection.tests:
            print(f"  {test}")

    if args.dry_run:
        return 0
    return run_pytest(selection, REPO_ROOT)


if __name__ == "__main__":
    sys.exit(main())
