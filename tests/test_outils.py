"""Tests des outils SQL (tâche M4) : un test par outil.

Ils tournent sur les 5 lignes de fausses données de tests/csv.
Lancement : python -m pytest
"""

import json

import pytest

from agent import outils


@pytest.fixture(autouse=True)
def fausses_donnees(monkeypatch):
    """Fait lire tests/csv aux outils, avec 1 comme valeur « disponible » de LOT_ETAT."""
    config = outils._config()
    config["chemins"]["csv"] = "tests/csv"
    config["lots"] = {"etats_disponibles": [1]}
    monkeypatch.setattr(outils, "_config", lambda: config)


def codes(reponse):
    return [z["code_zone"] for z in reponse["zones"]]


def test_rechercher_zones():
    # Critère « fini quand » de la fiche P3.
    r = outils.rechercher_zones(gouvernorat="Sfax", surface_min=3000)
    assert isinstance(r, dict) and r["ok"] is True
    assert codes(r) == [999001, 999002]                      # triées par prix : 35 puis 100
    assert all(z["gouvernorat"] == "Sfax" for z in r["zones"])

    assert codes(outils.rechercher_zones(gouvernorat="Sfax", prix_max=60)) == [999001, 999003]
    assert codes(outils.rechercher_zones(dev_regional=True)) == [931803, 999001]
    assert codes(outils.rechercher_zones(commodite="port")) == [931803, 999001]
    assert len(outils.rechercher_zones()["zones"]) <= 5      # les 5 meilleures
    assert outils.rechercher_zones(gouvernorat="Atlantide")["ok"] is False


def test_lister_lots():
    r = outils.lister_lots(999001)
    assert isinstance(r, dict) and r["ok"] is True
    assert [lot["LOT_SUP_LOTIS"] for lot in r["lots"]] == [3500]   # le lot d'état 5 est écarté

    assert outils.lister_lots(999001, surface_min=4000)["nombre"] == 0
    assert outils.lister_lots(999002, surface_min=3000, surface_max=6000)["nombre"] == 1


def test_details_zone():
    r = outils.details_zone(999001)
    assert isinstance(r, dict) and r["ok"] is True
    assert r["zone"]["prixunitaire"] == 35
    assert r["zone"]["zone_sup_total"] == 200000
    assert len(r["commodites"]) == 2
    assert len(r["services_proches"]) == 2
    assert outils.details_zone(123456)["ok"] is False


def test_service_afi():
    r = outils.service_afi("mainlevée")
    assert isinstance(r, dict) and r["ok"] is True
    assert r["source"] == "chatbot_connaissances:23"

    # L'entrée 39 parle aussi d'« attestation », mais elle est hors des entrées 12 à 25.
    assert outils.service_afi("présentation")["ok"] is False


def test_contact_afi():
    r = outils.contact_afi()
    assert isinstance(r, dict) and r["ok"] is True
    assert r["source"] == "chatbot_connaissances:26"
    assert "téléphone" in r["contact"]


def test_jamais_de_nom_de_promoteur():
    """Aucune colonne hors liste blanche (projet, dossier, contrat) ne sort d'un outil."""
    reponses = [
        outils.rechercher_zones(),
        outils.lister_lots(999001),
        outils.details_zone(999001),
        outils.service_afi("conditions"),
        outils.contact_afi(),
    ]
    texte = json.dumps(reponses, ensure_ascii=False)   # vérifie aussi la conversion en JSON
    for interdit in ["LOT_PROMOTEUR", "LOT_PROJET", "Projet fictif", "D-FICTIF", "C-FICTIF"]:
        assert interdit not in texte
