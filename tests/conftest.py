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


@pytest.fixture(autouse=True)
def routeur_semantique_coupe(monkeypatch):
    """Par défaut, les tests n'appellent pas bge-m3 (lent à charger) : le routeur sémantique ne répond rien.
    Les tests du routeur le rebranchent avec un faux encodeur (tests/test_intentions.py)."""
    try:
        from agent import intentions
    except ImportError:
        return
    monkeypatch.setattr(intentions, "classer", lambda question, vecteur=None: None)


@pytest.fixture(autouse=True)
def base_supposee_joignable(monkeypatch):
    """L'API vérifie la base avant de répondre ; les tests de l'enchaînement ne dépendent pas
    d'une base allumée. Le cas « base arrêtée » est testé à part (tests/test_api.py)."""
    try:
        from agent import api
    except ImportError:
        return
    monkeypatch.setattr(api, "_base_joignable", lambda: True)
