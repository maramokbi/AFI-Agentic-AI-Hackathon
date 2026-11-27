"""API : rôles, validation humaine des saisies, notes internes et contradictions (annexe 3)."""
from fastapi.testclient import TestClient

from rafik.api import app

c = TestClient(app)
AGENT = {"X-Rafik-Role": "agent_marches"}
DG = {"X-Rafik-Role": "dg"}
ADMIN = {"X-Rafik-Role": "admin_juridique"}


def test_sante_et_liste():
    s = c.get("/api/sante").json()
    assert s["base"] and s["comptes"]["marche"] == 24
    ms = c.get("/api/marches").json()
    assert len(ms) == 24 and sum(1 for m in ms if m["simule"]) == 2


def test_detail_marche_reel():
    d = c.get("/api/marches/06_2026").json()
    assert d["reference"] == "06/2026" and not d["simule"]
    assert any(a["code"] == "SEUIL_ART50" for a in d["anomalies"])


def test_saisie_exige_confirmation_et_role(demo_propre):
    corps = {"type": "convocation_commission", "date": "2026-11-26", "detail": "Convocation des membres"}
    assert c.post("/api/marches/20_2026/evenements", json=corps, headers=AGENT).status_code == 422  # pas confirmé
    assert c.post("/api/marches/20_2026/evenements", json={**corps, "confirme": True}, headers=DG).status_code == 403
    r = c.post("/api/marches/20_2026/evenements", json={**corps, "confirme": True}, headers=AGENT)
    assert r.status_code == 200
    inv = [e for e in r.json()["echeances"] if e["regle"]["code"] == "INVIT_OUVERTURE"]
    assert inv and inv[0]["cloture"]["date"] == "2026-11-26"


def test_note_dg_validee_active_la_regle_interne(demo_propre):
    assert c.post("/api/textes/NOTE-DG-SIM-01/valider", json={}, headers=AGENT).status_code == 403
    r = c.post("/api/textes/NOTE-DG-SIM-01/valider", json={"justification": "démo"}, headers=ADMIN)
    assert r.status_code == 200 and "EVAL_15J" in r.json()["regles_activees"]
    regle = next(x for x in c.get("/api/regles").json()["regles"] if x["code"] == "EVAL_15J")
    assert regle["actif"] and "NOTE-DG-SIM-01" in regle["source"]


def test_note_contradictoire_bloquee(demo_propre):
    r = c.post("/api/textes/NOTE-INT-SIM-02/valider", json={}, headers=ADMIN)
    assert r.status_code == 409 and "Art. 72" in r.json()["detail"]
    regle = next(x for x in c.get("/api/regles").json()["regles"] if x["code"] == "NOTE_AVIS_30J")
    assert regle["statut_validation"] == "bloque_conflit" and not regle["actif"]  # blocage bien enregistré


def test_note_non_validee_invisible_sauf_admin():
    codes_agent = {t["code"] for t in c.get("/api/textes", headers=AGENT).json()}
    codes_admin = {t["code"] for t in c.get("/api/textes", headers=ADMIN).json()}
    assert "NOTE-DG-SIM-01" not in codes_agent and "NOTE-DG-SIM-01" in codes_admin


def test_journal_reserve():
    assert c.get("/api/journal", headers=AGENT).status_code == 403
    assert c.get("/api/journal", headers=DG).status_code == 200


def test_document_marque_projet():
    h = c.get("/api/documents/pv_ouverture/19_2026").text
    assert "PROJET À VALIDER" in h and "19/2026" in h
