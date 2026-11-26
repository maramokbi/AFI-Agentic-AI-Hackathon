"""Tests des outils de l'agent, sur les données FICTIVES de donnees/exemple.

Lancement : pytest
"""

import json

import pytest

from agent import outils


@pytest.fixture(autouse=True)
def donnees_exemple(monkeypatch):
    """Force la lecture de donnees/exemple, même si P2 a déposé de vrais CSV."""
    config = outils._config()
    config["chemins"]["csv"] = "donnees/dossier_absent_pour_les_tests"
    monkeypatch.setattr(outils, "_config", lambda: config)


def codes(reponse):
    return sorted(z["code_zone"] for z in reponse["zones"])


# --- rechercher_zones -------------------------------------------------------

def test_rechercher_zones_sans_critere_renvoie_tout():
    r = outils.rechercher_zones()
    assert isinstance(r, dict) and r["ok"] is True
    assert r["nombre"] == 5
    assert r["exemple"] is True


def test_rechercher_zones_par_gouvernorat():
    assert codes(outils.rechercher_zones(gouvernorat="Gouvernorat Exemple 1")) == [931803, 999001]
    assert codes(outils.rechercher_zones(gouvernorat=2)) == [999002, 999003]


def test_rechercher_zones_gouvernorat_inconnu():
    r = outils.rechercher_zones(gouvernorat="Atlantide")
    assert r["ok"] is False and "erreur" in r


def test_rechercher_zones_par_prix_surface_dev_commodite():
    assert codes(outils.rechercher_zones(prix_max=30)) == [931803, 999004]
    assert codes(outils.rechercher_zones(surface_min=5000)) == [931803, 999002]
    assert codes(outils.rechercher_zones(dev_regional=True)) == [931803, 999001, 999004]
    assert codes(outils.rechercher_zones(commodite="port")) == [931803, 999002]


def test_rechercher_zones_criteres_combines():
    r = outils.rechercher_zones(
        gouvernorat="Gouvernorat Exemple 1", surface_min=3000, prix_max=40,
        dev_regional=True, commodite="port",
    )
    assert codes(r) == [931803]
    assert r["zones"][0]["zone_libelle_francais"] == "El Krib"


# --- lister_lots ------------------------------------------------------------

def test_lister_lots_de_la_zone():
    r = outils.lister_lots(931803)
    assert isinstance(r, dict) and r["ok"] is True
    assert r["nombre"] == 3
    assert [lot["LOT_SUP_LOTIS"] for lot in r["lots"]] == [1500, 3000, 5200]


def test_lister_lots_entre_deux_surfaces():
    r = outils.lister_lots(931803, surface_min=2000, surface_max=5000)
    assert [lot["LOT_SUP_LOTIS"] for lot in r["lots"]] == [3000]


def test_lister_lots_zone_sans_lot():
    assert outils.lister_lots(123456)["nombre"] == 0


# --- details_zone -----------------------------------------------------------

def test_details_zone():
    r = outils.details_zone(931803)
    assert isinstance(r, dict) and r["ok"] is True
    assert r["zone"]["zone_libelle_francais"] == "El Krib"
    assert r["zone"]["prixunitaire"] == 30
    assert len(r["commodites"]) == 2
    assert len(r["services_proches"]) == 2
    assert r["nombre_lots"] == 3


def test_details_zone_inconnue():
    r = outils.details_zone(123456)
    assert r["ok"] is False and "erreur" in r


# --- service_afi ------------------------------------------------------------

def test_service_afi():
    r = outils.service_afi("attestation")
    assert isinstance(r, dict) and r["ok"] is True
    assert set(r["service"]) == {"nom", "conditions", "pieces", "frais", "lieu_depot", "lien"}


def test_service_afi_inconnu_propose_la_liste():
    r = outils.service_afi("téléportation")
    assert r["ok"] is False
    assert len(r["services_disponibles"]) == 5


# --- contact_afi ------------------------------------------------------------

def test_contact_afi():
    r = outils.contact_afi()
    assert isinstance(r, dict) and r["ok"] is True
    assert set(r["contact"]) == {"nom", "telephone", "email", "adresse", "site"}
    assert isinstance(r["complet"], bool)


# --- règles communes à tous les outils --------------------------------------

def toutes_les_reponses():
    return [
        outils.rechercher_zones(),
        outils.rechercher_zones(gouvernorat="Gouvernorat Exemple 1", surface_min=1000),
        outils.lister_lots(931803),
        outils.lister_lots(999004),
        outils.details_zone(931803),
        outils.details_zone(999004),
        outils.service_afi("acquisition"),
        outils.contact_afi(),
    ]


def test_jamais_de_nom_de_promoteur():
    """lots.csv contient deux promoteurs fictifs : ils ne doivent sortir nulle part."""
    texte = json.dumps(toutes_les_reponses(), ensure_ascii=False).upper()
    assert "PROMOTEUR" not in texte
    assert "FICTIF SARL" not in texte
    assert "LOT_PROJET" not in texte


def test_reponses_convertibles_en_json():
    """L'API renvoie du JSON : chaque réponse doit pouvoir être convertie."""
    for reponse in toutes_les_reponses():
        assert isinstance(reponse, dict)
        json.dumps(reponse)
