import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@pytest.fixture
def cfg():
    from ballast import config
    return config.load()


@pytest.fixture
def bars(cfg):
    from ballast import synthetic
    from ballast.config import symbols
    return synthetic.make(symbols(cfg), days=600)


@pytest.fixture
def state_dir(tmp_path, monkeypatch):
    from ballast import report, store
    monkeypatch.setattr(store, "ROOT", tmp_path / "state")
    monkeypatch.setattr(report, "OUT", tmp_path / "reports")
    os.environ["BALLAST_STATE"] = str(tmp_path / "state")
    return tmp_path / "state"
