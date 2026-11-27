"""Tests de l'API intégrée (tâche I1) : normaliser() → agent → rediger().

L'agent et les fonctions de P1 sont remplacés par des faux pour vérifier l'enchaînement.
"""

import pytest
from pydantic import ValidationError

from agent import api


@pytest.fixture
def faux_agent(monkeypatch):
    recu = {}

    def repondre(question, history=None):
        recu["question"], recu["history"] = question, history
        return {
            "message": "Voici une zone adaptée : [[ZONE:931803:El Krib]]. [[CHOIX:Voir les pièces]]",
            "source": "sql", "action": None, "outils": ["rechercher_zones"],
        }

    monkeypatch.setattr(api.agent, "repondre", repondre)
    # Ces tests vérifient l'enchaînement de l'API, pas le travail de P1 : passage direct.
    monkeypatch.setattr(api, "normaliser", lambda texte: {
        "lang": None, "ecriture": "latin", "question_fr": texte, "concepts": []})
    monkeypatch.setattr(api, "rediger", lambda message_fr, lang, ecriture: message_fr)
    monkeypatch.setattr(api, "contexte_question", None)   # pas de base de données dans ces tests
    return recu


def test_la_reponse_suit_le_contrat(faux_agent):
    r = api.chatbot(api.Demande(message="Je cherche un lot à Sfax", lang="fr"))
    assert set(r.model_dump()) == {"message", "log_id", "source", "action", "lang"}
    assert "[[ZONE:931803:El Krib]]" in r.message and "[[CHOIX:Voir les pièces]]" in r.message
    assert r.source == "sql" and r.action is None and r.lang == "fr"
    assert isinstance(r.log_id, int)
    assert faux_agent["question"] == "Je cherche un lot à Sfax"


def test_normaliser_puis_agent_puis_rediger(faux_agent, monkeypatch):
    """Exemple du contrat : la question en arabizi passe par les deux fonctions de P1."""
    monkeypatch.setattr(api, "normaliser", lambda texte: {
        "lang": "tn", "ecriture": "arabizi",
        "question_fr": "Je veux un lot de 3000 m² à Sfax", "concepts": ["Lot", "Lieu:Sfax"],
    })
    monkeypatch.setattr(api, "rediger", lambda message_fr, lang, ecriture: f"<{lang}/{ecriture}> {message_fr}")

    r = api.chatbot(api.Demande(message="n7eb 9at3a 3000 m2 f Sfax", lang="tn",
                                history=[{"role": "user", "content": "3aslema"}]))

    assert faux_agent["question"] == "Je veux un lot de 3000 m² à Sfax"   # l'agent reçoit du français
    assert faux_agent["history"] == [{"role": "user", "content": "3aslema"}]
    assert r.message.startswith("<tn/arabizi> ")                           # la sortie passe par rediger()
    assert r.lang == "tn"


def test_les_limites_de_la_demande():
    with pytest.raises(ValidationError):
        api.Demande(message="a" * 501)
    with pytest.raises(ValidationError):
        api.Demande(message="x", history=[{"role": "user", "content": "m"}] * 21)
    with pytest.raises(ValidationError):
        api.Demande(message="x", lang="xx")


def test_health_dit_ce_qui_est_simule():
    etat = api.health()
    assert etat["status"] == "ok"
    assert set(etat["simule"]) == {"normaliser", "rediger"}
