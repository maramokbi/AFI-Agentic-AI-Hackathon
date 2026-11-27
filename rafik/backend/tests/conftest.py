import datetime as dt
import os

import pytest

# date de référence fixe : les échéances et alertes sont reproductibles
os.environ.setdefault("RAFIK_DATE_REFERENCE", "2026-11-28")

AUJ = dt.date(2026, 11, 28)


@pytest.fixture
def demo_propre():
    """Remet règles, notes et événements saisis dans l'état initial avant ET après le test."""
    from rafik.ingest.charger import reinitialiser_demo
    reinitialiser_demo()
    yield
    reinitialiser_demo()
