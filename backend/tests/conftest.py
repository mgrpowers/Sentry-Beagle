import os
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def isolated_data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    d = tmp_path / "data"
    d.mkdir()
    monkeypatch.setenv("TAXCHECKER_DATA_DIR", str(d))
    # Reload settings module so paths pick up env (simplest: mutate before app import in each test)
    monkeypatch.chdir(tmp_path)
    yield d
