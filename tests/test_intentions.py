"""Routeur sémantique (agent/intentions.py) et routage par l'intention (agent/comprehension.py).

bge-m3 est remplacé par un faux encodeur (sac de mots) : ces tests vérifient la logique, pas le modèle.
La qualité réelle est mesurée par mesures/eval_reponses.py sur mesures/questions_difficiles.jsonl.
"""
import re
import zlib

import numpy as np
import pytest

from agent import agent, comprehension, intentions, outils
from agent.intentions import Intention

VRAI_CLASSER = intentions.classer        # conftest le remplace pendant les tests ; on garde le vrai ici


def faux_vecteurs(textes):
    """Sac de mots normalisé : deux phrases qui partagent des mots sont proches."""
    sortie = []
    for t in textes:
        v = np.zeros(512)
        for mot in re.findall(r"\w+", t.lower()):
            # crc32 et non hash() : hash() change à chaque lancement de Python, et une collision
            # tirée au hasard faisait parfois échouer « xyzzy plugh » (vu à l'audit du 28/11)
            v[zlib.crc32(mot.encode()) % 512] += 1
        sortie.append(v / (np.linalg.norm(v) or 1))
    return np.array(sortie)


@pytest.fixture
def faux_encodeur(monkeypatch):
    monkeypatch.setattr(intentions, "_encodeur", lambda: faux_vecteurs)
    intentions._exemples_vectorises.cache_clear()
    yield
    intentions._exemples_vectorises.cache_clear()


def test_classer_avec_un_faux_encodeur(faux_encodeur):
    r = VRAI_CLASSER("attestation de mainlevée")
    assert r is not None and r.nom == "service_mainlevee" and r.score > 0.9
    assert VRAI_CLASSER("xyzzy plugh") is None                  # rien de proche : pas de décision
    assert VRAI_CLASSER("") is None


@pytest.fixture
def donnees_csv(monkeypatch):
    config = outils._config()
    config["chemins"]["csv"] = "tests/csv"
    config["lots"] = {"etats_disponibles": [1]}
    monkeypatch.setattr(outils, "_config", lambda: config)
    monkeypatch.setattr(agent, "FONCTIONS", {
        nom: getattr(outils, nom) for nom in ["rechercher_zones", "lister_lots", "details_zone", "service_afi", "contact_afi"]})
    monkeypatch.setattr(agent, "RECHERCHE_DOCUMENTS", False)
    monkeypatch.setattr(agent, "SUR_BASE", False)
    monkeypatch.setattr(agent, "reglages_agent", lambda: {"filets_d_abord": True, "reponse_directe": True,
                                                          "routeur_semantique": True})


def intention(nom):
    return lambda question, vecteur=None: Intention(nom, 0.8, 0.1)


def test_hors_sujet_reconnu_par_le_sens_sans_modele(donnees_csv, monkeypatch):
    """Vu : « chkoun rbe7 el match lbere7 » attendait 14 s le modèle, puis le mode dégradé."""
    monkeypatch.setattr(intentions, "classer", intention("hors_sujet"))
    r = agent.reponse_par_les_outils("chkoun rbe7 el match lbere7", [])
    assert r["source"] == "regle" and "sort de ce cadre" in r["message"]
    assert r["comprehension"]["intention"] == "hors_sujet"


def test_hors_sujet_ignore_si_la_question_parle_d_un_lieu(donnees_csv, monkeypatch):
    monkeypatch.setattr(intentions, "classer", intention("hors_sujet"))
    assert comprehension.route_par_intention(comprehension.comprendre("météo à Sfax", ["Lieu:Sfax"])) is None


def test_service_reconnu_par_le_sens(donnees_csv, monkeypatch):
    recu = []
    monkeypatch.setitem(agent.FONCTIONS, "service_afi", lambda nom: recu.append(nom) or
                        {"ok": True, "service": "S", "fiche": "Fiche.", "source": "chatbot_connaissances:23"})
    monkeypatch.setattr(intentions, "classer", intention("service_mainlevee"))
    r = agent.reponse_par_les_outils("comment on enlève la garantie sur mon terrain", [])
    assert recu == ["mainlevée"] and r["outils"] == ["service_afi"]


def test_prix_d_une_zone_citee(donnees_csv, monkeypatch):
    monkeypatch.setattr(intentions, "classer", intention("prix"))
    comp = comprehension.comprendre("chhal el metre fi el krib", [])
    route = comprehension.route_par_intention(comp)
    assert [n for n, _ in route] == ["details_zone"] and comp.zones == [931803]
    assert comp.intention == "prix" and comp.source_intention == "sens"


def test_les_regles_passent_avant_le_sens(donnees_csv, monkeypatch):
    monkeypatch.setattr(intentions, "classer", lambda *a, **k: pytest.fail("le sens ne doit pas être consulté"))
    r = agent.reponse_par_les_outils("Comment contacter l'AFI ?", [])
    assert r["outils"] == ["contact_afi"] and r["comprehension"]["source_intention"] == "regles"


def test_comprehension_est_un_contrat_valide(donnees_csv):
    comp = comprehension.comprendre("je veux 3000 m2 à Sfax près du port", ["Lieu:Sfax", "Surface:3000", "Commodite:Port"])
    assert comp.gouvernorats == ["Sfax"] and comp.surface_min == 3000 and comp.commodite == "port"
    assert comp.lieux[0].type == "gouvernorat"
    with pytest.raises(Exception):
        comprehension.Lieu(type="ville", nom="Sfax")               # type inconnu : refusé par Pydantic
