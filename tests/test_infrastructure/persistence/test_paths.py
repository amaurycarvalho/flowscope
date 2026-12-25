from __future__ import annotations

from pathlib import Path

import pytest

from flowscope.infrastructure.persistence.errors import PersistenceValidationError
from flowscope.infrastructure.persistence.paths import DataPaths


class TestDataPaths:
    def test_linux_defaults_com_xdg(self, tmp_path):
        home = tmp_path / "home"
        env = {"XDG_DATA_HOME": str(tmp_path / "xdg")}
        paths = DataPaths.resolve(
            env=env, platform_name="Linux", home=home
        )
        assert paths.data_dir == tmp_path / "xdg" / "flowscope"
        assert paths.cache_dir == home / ".cache" / "flowscope"
        assert paths.config_path == home / ".flowscope" / "config.json"
        assert paths.logs_dir == home / ".flowscope" / "logs"
        assert paths.backups_dir == paths.data_dir / "backups"
        assert paths.legacy_root == paths.cache_dir
        assert paths.db_path == paths.data_dir / "flowscope.db"

    def test_linux_sem_xdg_usa_local_share(self, tmp_path):
        home = tmp_path / "home"
        paths = DataPaths.resolve(env={}, platform_name="Linux", home=home)
        assert paths.data_dir == home / ".local" / "share" / "flowscope"
        assert paths.cache_dir == home / ".cache" / "flowscope"

    def test_windows_defaults(self, tmp_path):
        home = tmp_path / "home"
        local = tmp_path / "local"
        paths = DataPaths.resolve(
            env={"LOCALAPPDATA": str(local)},
            platform_name="Windows",
            home=home,
        )
        assert paths.data_dir == local / "flowscope" / "data"
        assert paths.cache_dir == local / "flowscope" / "cache"
        assert paths.config_dir == home / ".flowscope"
        assert paths.legacy_root == paths.cache_dir

    def test_windows_sem_localappdata(self, tmp_path):
        home = tmp_path / "home"
        paths = DataPaths.resolve(env={}, platform_name="Windows", home=home)
        assert paths.data_dir == home / "AppData" / "Local" / "flowscope" / "data"
        assert paths.cache_dir == home / "AppData" / "Local" / "flowscope" / "cache"

    def test_macos_defaults(self, tmp_path):
        home = tmp_path / "home"
        paths = DataPaths.resolve(env={}, platform_name="Darwin", home=home)
        assert paths.data_dir == (
            home / "Library" / "Application Support" / "flowscope"
        )
        assert paths.cache_dir == home / "Library" / "Caches" / "flowscope"

    def test_overrides_explicitos(self, tmp_path):
        paths = DataPaths.resolve(
            data_dir=tmp_path / "d",
            cache_dir=tmp_path / "c",
            config_dir=tmp_path / "cfg",
            logs_dir=tmp_path / "logs",
            backups_dir=tmp_path / "bkp",
            legacy_root=tmp_path / "legacy",
            platform_name="Linux",
            home=tmp_path / "home",
        )
        assert paths.data_dir == tmp_path / "d"
        assert paths.backups_dir == tmp_path / "bkp"
        assert paths.logs_dir == tmp_path / "logs"
        assert paths.legacy_root == tmp_path / "legacy"

    def test_injected_cache_mantem_isolamento(self, tmp_path):
        paths = DataPaths.for_injected_cache(tmp_path)
        assert paths.data_dir.is_relative_to(tmp_path)
        assert paths.backups_dir.is_relative_to(tmp_path)
        assert paths.config_path.is_relative_to(tmp_path)
        assert paths.legacy_root == tmp_path

    def test_referencia_legada_relativa(self, tmp_path):
        paths = DataPaths.for_injected_cache(tmp_path)
        arquivo = tmp_path / "noticias" / "2026" / "a.html"
        relativo = paths.legacy_relative_path(arquivo)
        assert relativo == "noticias/2026/a.html"
        assert paths.resolve_legacy_path(relativo) == arquivo.resolve()

    def test_referencia_legada_rejeita_escape(self, tmp_path):
        paths = DataPaths.for_injected_cache(tmp_path)
        with pytest.raises(PersistenceValidationError):
            paths.legacy_relative_path(tmp_path.parent / "fora.txt")
        with pytest.raises(PersistenceValidationError):
            paths.resolve_legacy_path("../fora.txt")
        with pytest.raises(PersistenceValidationError):
            paths.resolve_legacy_path("/absoluto.txt")
        with pytest.raises(PersistenceValidationError):
            paths.resolve_legacy_path("")

    def test_resolve_com_paths_relativos(self, tmp_path):
        paths = DataPaths.for_injected_cache(tmp_path)
        relativo = Path("docs") / "x.pdf"
        assert paths.resolve_legacy_path(str(relativo)) == (
            tmp_path / relativo
        ).resolve()
