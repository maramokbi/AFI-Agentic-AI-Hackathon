import datetime as dt
import os

import pytest

# date de référence fixe : les échéances et alertes sont reproductibles
os.environ.setdefault("RAFIK_DATE_REFERENCE", "2026-11-28")
# les tests métier envoient le rôle directement (X-Rafik-Role) ; la connexion des comptes est testée dans test_acces.py
os.environ["RAFIK_AUTH_ACTIVE"] = "false"
# mot de passe Admin propre aux tests (indépendant de rafik/.env)
os.environ["RAFIK_ADMIN_MOT_DE_PASSE"] = "mdp-admin-des-tests"

AUJ = dt.date(2026, 11, 28)


@pytest.fixture
def demo_propre():
    """Remet règles, notes et événements saisis dans l'état initial avant ET après le test."""
    from rafik.ingest.charger import reinitialiser_demo
    reinitialiser_demo()
    yield
    reinitialiser_demo()
