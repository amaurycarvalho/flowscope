"""Testes do seletor de testes para o CI de push."""

from __future__ import annotations

from pathlib import Path

import pytest

from scripts import select_changed_tests as selector


def _write(root: Path, relative: str, content: str = "") -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


@pytest.fixture
def project(tmp_path: Path) -> Path:
    _write(tmp_path, "src/flowscope/domain/calc.py", "def add(a, b):\n    return a + b\n")
    _write(
        tmp_path,
        "src/flowscope/application/use_case.py",
        "from flowscope.domain.calc import add\n",
    )
    _write(tmp_path, "src/flowscope/domain/orphan.py", "VALUE = 1\n")
    _write(
        tmp_path,
        "tests/test_domain/test_calc.py",
        "from flowscope.domain.calc import add\n",
    )
    _write(
        tmp_path,
        "tests/test_application/test_use_case.py",
        "from flowscope.application.use_case import add\n",
    )
    _write(
        tmp_path,
        "tests/test_domain/test_via_helper.py",
        "from tests.support_calc import add\n",
    )
    _write(tmp_path, "tests/test_other/test_other.py", "def test_other():\n    pass\n")
    _write(tmp_path, "tests/support_calc.py", "from flowscope.domain.calc import add\n")
    return tmp_path


def test_source_change_selects_direct_and_transitive_tests(project: Path) -> None:
    selection = selector.select_tests(["src/flowscope/domain/calc.py"], project)

    assert selection.mode == "tests"
    assert set(selection.tests) == {
        "tests/test_application/test_use_case.py",
        "tests/test_domain/test_calc.py",
        "tests/test_domain/test_via_helper.py",
    }


def test_mixed_source_and_docs_keeps_selective_selection(project: Path) -> None:
    selection = selector.select_tests(
        ["src/flowscope/domain/calc.py", "docs/guia.md"], project
    )

    assert selection.mode == "tests"
    assert "tests/test_other/test_other.py" not in selection.tests


def test_changed_test_file_is_selected(project: Path) -> None:
    selection = selector.select_tests(["tests/test_domain/test_calc.py"], project)

    assert selection.mode == "tests"
    assert selection.tests == ("tests/test_domain/test_calc.py",)


@pytest.mark.parametrize(
    "path",
    [
        ".github/workflows/ci.yml",
        "Makefile",
        "pyproject.toml",
        "scripts/select_changed_tests.py",
        "tests/conftest.py",
        "tests/fixtures/data.json",
        "tests/architecture/guardrail.py",
    ],
)
def test_global_files_fallback_to_full_suite(project: Path, path: str) -> None:
    selection = selector.select_tests([path], project)

    assert selection.mode == "full"


def test_no_impact_changes_skip_tests(project: Path) -> None:
    selection = selector.select_tests(
        [
            "docs/guia.md",
            "openspec/changes/x/proposal.md",
            "src/flowscope/icons/filter.png",
            "README.md",
            ".agents/skills/foo/SKILL.md",
        ],
        project,
    )

    assert selection.mode == "none"


def test_source_without_mapped_tests_fallback_to_full(project: Path) -> None:
    selection = selector.select_tests(["src/flowscope/domain/orphan.py"], project)

    assert selection.mode == "full"


def test_removed_test_file_fallback_to_full(project: Path) -> None:
    selection = selector.select_tests(["tests/test_domain/test_missing.py"], project)

    assert selection.mode == "full"


def test_unknown_file_fallback_to_full(project: Path) -> None:
    selection = selector.select_tests(["config.yaml"], project)

    assert selection.mode == "full"


def test_syntax_error_in_graph_fallback_to_full(project: Path) -> None:
    _write(project, "tests/test_broken.py", "def broken(:\n")

    selection = selector.select_tests(["src/flowscope/domain/calc.py"], project)

    assert selection.mode == "full"


def test_empty_changes_skip_tests(project: Path) -> None:
    selection = selector.select_tests([], project)

    assert selection.mode == "none"


def test_pytest_command_for_tests_has_no_coverage_threshold() -> None:
    selection = selector.Selection("tests", ("tests/test_x.py",))

    command = selector.pytest_command(selection)

    assert "tests/test_x.py" in command
    assert "--cov-fail-under" not in command
    assert all("--cov" not in arg for arg in command)


def test_pytest_command_for_full_runs_default_testpaths() -> None:
    command = selector.pytest_command(selector.Selection("full"))

    assert "--cov-fail-under" not in command
    assert command[-2:] == ["pytest", "--tb=short"]


def test_pytest_command_for_none_is_empty() -> None:
    assert selector.pytest_command(selector.Selection("none")) == []


def test_changed_files_uses_valid_base(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(selector, "_rev_exists", lambda ref, root: True)
    monkeypatch.setattr(selector, "_is_ancestor", lambda base, head, root: True)
    monkeypatch.setattr(
        selector, "_diff_files", lambda base, head, root: ["src/flowscope/domain/calc.py"]
    )

    assert selector.changed_files_from_git("a", "b", tmp_path) == [
        "src/flowscope/domain/calc.py"
    ]


def test_changed_files_uses_merge_base_for_new_branch(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(selector, "_rev_exists", lambda ref, root: True)
    monkeypatch.setattr(selector, "_merge_base", lambda head, root: "base")
    monkeypatch.setattr(
        selector, "_diff_files", lambda base, head, root: ["src/flowscope/domain/calc.py"]
    )

    assert selector.changed_files_from_git("0" * 40, "b", tmp_path) == [
        "src/flowscope/domain/calc.py"
    ]


def test_changed_files_rejects_force_push_non_ancestor(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(selector, "_rev_exists", lambda ref, root: True)
    monkeypatch.setattr(selector, "_is_ancestor", lambda base, head, root: False)

    assert selector.changed_files_from_git("a", "b", tmp_path) is None


def test_changed_files_returns_none_without_resolvable_range(
    monkeypatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(selector, "_rev_exists", lambda ref, root: True)
    monkeypatch.setattr(selector, "_merge_base", lambda head, root: None)

    assert selector.changed_files_from_git("0" * 40, "b", tmp_path) is None


def test_changed_files_returns_none_for_missing_head(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(selector, "_rev_exists", lambda ref, root: False)

    assert selector.changed_files_from_git("a", "missing", tmp_path) is None
