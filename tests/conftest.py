import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest


@pytest.fixture(autouse=True)
def cache_de_traductions_isole(tmp_path, monkeypatch):
    """Les tests n'écrivent jamais dans le vrai cache de traductions (langue/traductions_cache.json)."""
    try:
        from langue import rediger
    except ImportError:
        return
    monkeypatch.setattr(rediger, "CACHE_TRADUCTIONS", tmp_path / "traductions_cache.json")
