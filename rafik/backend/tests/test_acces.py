"""Accès des employés : demande, validation par l'administrateur, rôles attribués appliqués par le serveur."""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete

from rafik.api import app
from rafik.config import reglages

c = TestClient(app)
NOM = "Test Accès Employé"


@pytest.fixture
def connexion_obligatoire(monkeypatch):
    from rafik.db import session
    from rafik.models import Journal, Utilisateur
    monkeypatch.setattr(reglages(), "auth_active", True)
    yield
    with session() as s:
        s.execute(delete(Utilisateur).where(Utilisateur.nom == NOM))
        s.execute(delete(Journal).where(Journal.objet == NOM))


def _admin():
    r = c.post("/api/admin/connexion", json={"mot_de_passe": reglages().admin_mot_de_passe, "nom": "Test"})
    return {"X-Rafik-Admin": r.json()["jeton"]}


def test_parcours_complet(connexion_obligatoire):
    # sans session : aucune donnée
    assert c.get("/api/marches").status_code == 401
    # demande d'accès : en attente, pas de connexion possible
    assert c.post("/api/auth/demande", json={"nom": NOM, "mot_de_passe": "court"}).status_code == 422
    assert c.post("/api/auth/demande", json={"nom": NOM, "mot_de_passe": "motdepasse-1", "service": "Marchés"}).json()["statut"] == "en_attente"
    assert c.post("/api/auth/demande", json={"nom": NOM, "mot_de_passe": "autre-mdp-1"}).status_code == 409
    r = c.post("/api/auth/connexion", json={"nom": NOM, "mot_de_passe": "motdepasse-1"})
    assert r.status_code == 403 and "attente" in r.json()["detail"]
    # l'administrateur approuve avec le seul rôle Direction générale
    h = _admin()
    u = next(x for x in c.get("/api/admin/utilisateurs", headers=h).json()["utilisateurs"] if x["nom"] == NOM)
    assert c.post(f"/api/admin/utilisateurs/{u['id']}/approuver", headers=h, json={"roles": []}).status_code == 422
    assert c.post(f"/api/admin/utilisateurs/{u['id']}/approuver", headers=h, json={"roles": ["dg"]}).json()["statut"] == "approuve"
    assert c.post("/api/auth/connexion", json={"nom": NOM, "mot_de_passe": "faux-mdp-123"}).status_code == 401
    j = c.post("/api/auth/connexion", json={"nom": NOM.lower(), "mot_de_passe": "motdepasse-1"}).json()["jeton"]
    # un rôle non attribué demandé par l'en-tête est ignoré : le serveur applique les droits de la DG
    hj = {"X-Rafik-Jeton": j, "X-Rafik-Role": "agent_marches"}
    assert c.get("/api/moi", headers=hj).json()["role_actif"] == "dg"
    corps = {"type": "rapport_evaluation", "date": "2026-11-28", "confirme": True}
    assert c.post("/api/marches/20_2026/evenements", json=corps, headers=hj).status_code == 403
    assert c.get("/api/journal", headers=hj).status_code == 200
    # retrait de rôle et désactivation : effet immédiat sur la session ouverte
    c.post(f"/api/admin/utilisateurs/{u['id']}/roles", headers=h, json={"roles": ["agent_marches"]})
    assert c.get("/api/journal", headers=hj).status_code == 403
    c.post(f"/api/admin/utilisateurs/{u['id']}/desactiver", headers=h, json={})
    assert c.get("/api/marches", headers=hj).status_code == 401
    r = c.post("/api/auth/connexion", json={"nom": NOM, "mot_de_passe": "motdepasse-1"})
    assert r.status_code == 403


def test_session_falsifiee_refusee(connexion_obligatoire):
    assert c.get("/api/marches", headers={"X-Rafik-Jeton": "MXwyMDAwMDAwMDAwfGFh.faux"}).status_code == 401
