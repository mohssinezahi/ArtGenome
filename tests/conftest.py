from pathlib import Path

import pytest

from artgenome.storage import load_config


@pytest.fixture
def config():
    return load_config(Path(__file__).parents[1] / "configs/phase1.json")
