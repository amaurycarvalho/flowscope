from __future__ import annotations

import pytest

from flowscope.infrastructure.persistence.bootstrap import (
    PersistenceRuntime,
    initialize_persistence,
)
from flowscope.infrastructure.persistence.paths import DataPaths


@pytest.fixture
def paths(tmp_path) -> DataPaths:
    return DataPaths.for_injected_cache(tmp_path)


@pytest.fixture
def runtime(paths: DataPaths) -> PersistenceRuntime:
    return initialize_persistence(paths, app_version="test")
