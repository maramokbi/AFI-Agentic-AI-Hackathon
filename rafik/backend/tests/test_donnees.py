"""Espace Admin des données : import en deux temps, édition, restauration, export, synchronisation de la plateforme."""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select, update

from rafik.api import app
from rafik.config import reglages

c = TestClient(app)


@pytest.fixture
def versions_propres():
    """Les tests qui créent des versions les retirent ensuite : la base de démonstration garde son historique réel."""
    from rafik import donnees
    from rafik.db import session
    from rafik.models import JeuDonnees, Journal
    with session() as s:
        dernier = s.execute(select(JeuDonnees.id).order_by(JeuDonnees.id.desc()).limit(1)).scalar() or 0
        actifs = list(s.execute(select(JeuDonnees.id).where(JeuDonnees.actif)).scalars())
        dernier_journal = s.execute(select(Journal.id).order_by(Journal.id.desc()).limit(1)).scalar() or 0
    yield
    with session() as s:
        s.execute(delete(JeuDonnees).where(JeuDonnees.id > dernier))
        s.execute(update(JeuDonnees).values(actif=False))
        s.execute(update(JeuDonnees).where(JeuDonnees.id.in_(actifs)).values(actif=True))
        s.execute(delete(Journal).where(Journal.id > dernier_journal, Journal.action.like("donnees_%")))
        j = s.execute(select(JeuDonnees).where(JeuDonnees.code == "suivi", JeuDonnees.actif)).scalar_one()
        donnees.synchroniser(s, "suivi", donnees._grilles(s, j))


def _admin():
    r = c.post("/api/admin/connexion", json={"mot_de_passe": reglages().admin_mot_de_passe, "nom": "Test"})
    assert r.status_code == 200, r.text
    return {"X-Rafik-Admin": r.json()["jeton"]}


def test_admin_refuse_sans_session():
    assert c.get("/api/admin/jeux").status_code == 401
    assert c.post("/api/admin/connexion", json={"mot_de_passe": "faux"}).status_code == 401
    # les trois rôles métier n'ouvrent pas l'espace Admin
    assert c.get("/api/admin/jeux", headers={"X-Rafik-Role": "admin_juridique"}).status_code == 401


def test_tableau_afi_reprend_les_colonnes_d_origine():
    t = c.get("/api/tableau-afi").json()
    titres = [x["titre"] for x in t["colonnes"]]
    assert "Référence AO/CS" in titres and "Objet" in titres and "Montant du contrat" in titres
    assert {x["groupe"] for x in t["colonnes"]} >= {"Appel d'offres", "Evaluation", "Contrat"}
    refs = {l["reference"] for l in t["lignes"] if l["reference"]}
    assert len(refs) == 22
    # lignes inscrites au tableau mais pas encore lancées : gardées, sans fiche marché
    assert any(l["rafik"]["statut"] == "non_lance" for l in t["lignes"])


def test_plan_et_rapprochement():
    p = c.get("/api/plan").json()
    assert p["synthese"]["lignes"] == 31 and p["synthese"]["appels_offres"] == 26
    l1 = next(l for l in p["lignes"] if l["feuille"] == "ao" and l["numero"] == 1)
    assert l1["rapprochement"]["reference"] == "01/2025"
    assert l1["ouverture_prevue"] == {"annee": 2026, "mois": 4}


def test_modification_synchronise_marches_et_restauration(demo_propre, versions_propres):
    h = _admin()
    v0 = c.get("/api/version-donnees").json()["version_donnees"]
    lignes = c.get("/api/admin/jeux/suivi/lignes", headers=h).json()["lignes"]["suivi"]
    l = next(x for x in lignes if x["valeurs"].get("C") == "06/2026")
    ancien = l["valeurs"].get("AH")
    # le marché 06/2026 n'a pas de date de signature : l'Admin la renseigne
    r = c.patch(f"/api/admin/jeux/suivi/lignes/{l['ligne']}", headers=h,
                json={"feuille": "suivi", "valeurs": {"AH": "20/11/2026"}, "commentaire": "test"})
    assert r.status_code == 200, r.text
    assert c.get("/api/version-donnees").json()["version_donnees"] > v0
    m = c.get("/api/marches/06_2026").json()
    assert m["statut"]["signe"] and any(e["type"] == "signature" and e["date"] == "2026-11-20" for e in m["evenements"])
    # Rafik (outil etat_marche) voit la même donnée
    from rafik.agent.outils import etat_marche
    assert "20/11/2026" in str(etat_marche({"role": "dg"}, "06/2026"))
    # restauration de la version précédente : la signature disparaît partout
    hist = c.get("/api/admin/jeux/suivi/historique", headers=h).json()
    precedente = hist[1]["version"]
    assert c.post(f"/api/admin/jeux/suivi/restaurer/{precedente}", headers=h).status_code == 200
    m = c.get("/api/marches/06_2026").json()
    assert not m["statut"]["signe"] and ancien is None


def test_export_puis_reimport_identique():
    h = _admin()
    for fmt in ("xlsx", "csv"):
        r = c.get(f"/api/admin/jeux/suivi/export?format={fmt}", headers=h)
        assert r.status_code == 200 and len(r.content) > 1000
        a = c.post("/api/admin/jeux/suivi/analyser", headers={**h, "X-Nom-Fichier": f"export.{fmt}"}, content=r.content)
        assert a.status_code == 200, a.text
        ap = a.json()
        assert ap["marches"]["ajoutes"] == [] and ap["marches"]["retires"] == [], fmt
        assert ap["marches"]["modifies"] == [], (fmt, ap["marches"]["modifies"][:2])


def test_fichier_refuse_avec_message():
    h = _admin()
    r = c.post("/api/admin/jeux/suivi/analyser", headers={**h, "X-Nom-Fichier": "x.csv"}, content=b"a;b\n1;2\n")
    assert r.status_code == 422 and "en-têtes" in r.json()["detail"]
