"""Tests de l'API intégrée (tâche I1) : normaliser() → agent → rediger().

L'agent et les fonctions de P1 sont remplacés par des faux pour vérifier l'enchaînement.
"""

import pytest
from pydantic import ValidationError

from agent import api


@pytest.fixture
def faux_agent(monkeypatch):
    recu = {}

    def repondre(question, history=None, contexte=None, concepts=None, question_originale=None):
        recu["question"], recu["history"] = question, history
        recu["concepts"] = concepts
        return {
            "message": "Voici une zone adaptée : [[ZONE:931803:El Krib]]. [[CHOIX:Voir les pièces]]",
            "source": "sql", "action": None, "outils": ["rechercher_zones"],
        }

    monkeypatch.setattr(api.agent, "repondre", repondre)
    # La voie rapide (outils sans le modèle) est testée à part : ici, tout passe par l'agent.
    monkeypatch.setattr(api.agent, "reponse_par_les_outils", lambda message, concepts=None: None)
    # Ces tests vérifient l'enchaînement de l'API, pas le travail de P1 : passage direct.
    monkeypatch.setattr(api, "normaliser", lambda texte, use_llm=True: {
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
    monkeypatch.setattr(api, "normaliser", lambda texte, use_llm=True: {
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


def test_hors_sujet_et_suspect_ne_passent_pas_par_le_modele(faux_agent, monkeypatch):
    monkeypatch.setattr(api.agent, "_contact", lambda: "Téléphone AFI.")
    for perimetre, attendu in (("hors_sujet", "sort de ce cadre"), ("suspect", "Je ne peux pas suivre")):
        monkeypatch.setattr(api, "normaliser", lambda texte, use_llm=True, p=perimetre: {
            "lang": "fr", "ecriture": "latin", "question_fr": texte, "concepts": [], "perimetre": p})
        faux_agent.clear()
        r = api.chatbot(api.Demande(message="Quelle est la capitale de la France ?", lang="fr"))
        assert attendu in r.message and r.source == "regle"
        assert faux_agent == {}                                   # l'agent n'a pas été appelé
        assert ("Téléphone AFI." in r.message) == (perimetre == "hors_sujet")   # contact donné si hors sujet


def test_classement_hors_sujet_errone_ignore(faux_agent, monkeypatch):
    """Vu : P1 classe « Compare les zones El Krib et Thyna » hors sujet."""
    monkeypatch.setattr(api, "normaliser", lambda texte, use_llm=True: {
        "lang": "fr", "ecriture": "latin", "question_fr": texte, "concepts": [], "perimetre": "hors_sujet"})
    api.chatbot(api.Demande(message="Compare les zones El Krib et Thyna", lang="fr"))
    assert faux_agent["question"] == "Compare les zones El Krib et Thyna"   # l'agent est bien appelé


def test_les_concepts_de_p1_sont_transmis_a_l_agent(faux_agent, monkeypatch):
    monkeypatch.setattr(api, "normaliser", lambda texte, use_llm=True: {
        "lang": "tn", "ecriture": "arabizi", "question_fr": "Je veux lot commodite 3000 m²",
        "concepts": ["Vouloir", "Lot", "Commodite:Port", "Surface:3000"], "perimetre": "afi"})
    api.chatbot(api.Demande(message="n7eb 9at3a 3000 m2 9rib mel port", lang="tn"))
    assert faux_agent["concepts"] == ["Vouloir", "Lot", "Commodite:Port", "Surface:3000"]


def test_message_court_n_est_pas_traite_comme_hors_sujet(faux_agent, monkeypatch):
    monkeypatch.setattr(api, "normaliser", lambda texte, use_llm=True: {
        "lang": "fr", "ecriture": "latin", "question_fr": texte, "concepts": [], "perimetre": "hors_sujet"})
    api.chatbot(api.Demande(message="Merci beaucoup", lang="fr"))   # message court, sans mot du domaine
    assert faux_agent["question"] == "Merci beaucoup"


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
    assert set(etat["donnees"]) == {"base", "recherche_documents", "base_joignable", "prechauffage_termine"}
    assert all(isinstance(v, bool) for v in etat["donnees"].values())


def test_avertissement_si_la_recherche_documents_est_coupee(monkeypatch, caplog):
    monkeypatch.setattr(api.agent, "RECHERCHE_DOCUMENTS", False)
    monkeypatch.setattr(api.threading, "Thread", lambda **k: type("T", (), {"start": lambda self: None})())
    monkeypatch.setattr(api.journal, "propagate", True)
    with caplog.at_level("WARNING", logger="dalila"):
        api.demarrage()
    assert "RECHERCHE DANS LES DOCUMENTS DÉSACTIVÉE" in caplog.text


def test_voie_rapide_sans_modele(faux_agent, monkeypatch):
    """Demande claire : normaliser() sans le modèle, puis les outils ; l'agent n'est pas appelé."""
    modes = []
    monkeypatch.setattr(api, "normaliser", lambda texte, use_llm=True: modes.append(use_llm) or {
        "lang": "tn", "ecriture": "arabizi", "question_fr": "", "concepts": ["Lot", "Lieu:Sfax"], "perimetre": "afi"})
    monkeypatch.setattr(api.agent, "reponse_par_les_outils", lambda message, concepts=None: {
        "message": f"direct {message} {concepts}", "source": "sql", "action": None, "outils": ["rechercher_zones"]})
    r = api.chatbot(api.Demande(message="n7eb 9at3a f Sfax", lang="fr"))
    assert r.message == "direct n7eb 9at3a f Sfax ['Lot', 'Lieu:Sfax']" and r.lang == "tn"
    assert modes == [False] and faux_agent == {}


def test_bonjour_recoit_l_accueil_sans_modele(faux_agent):
    for salut in ("Bonjour", "bonjour Dalila !", "3aslema", "السلام عليكم"):
        r = api.chatbot(api.Demande(message=salut, lang="fr"))
        assert "je suis Dalila" in r.message and r.source == "regle"
    assert faux_agent == {}


def test_question_de_suite_avec_un_lieu_mal_ecrit(monkeypatch):
    """« des zones à Bizerte ? » puis « et gasserine ? » → rechercher_zones(gouvernorat="Kasserine")."""
    from langue import normaliser as p1

    recu = []
    monkeypatch.setattr(p1, "_appeler_llm", lambda *a, **k: None)
    monkeypatch.setattr(api, "contexte_question", None)
    monkeypatch.setitem(api.agent.FONCTIONS, "rechercher_zones",
                        lambda **k: recu.append(k) or {"ok": True, "nombre": 0, "zones": []})
    monkeypatch.setattr(api.agent, "reglages_agent", lambda: {"filets_d_abord": True, "reponse_directe": True})
    historique = [{"role": "user", "content": "des zones à Bizerte ?"},
                  {"role": "assistant", "content": "- [[ZONE:930901:MATEUR]] (Bizerte)"}]
    api.chatbot(api.Demande(message="et gasserine ?", lang="fr", history=historique))
    assert recu and recu[0]["gouvernorat"] == "Kasserine"


def test_courte_question_hors_sujet(faux_agent, monkeypatch):
    """Vu : « recette du couscous » (3 mots) passait par le modèle, 30 s pour une réponse vague."""
    monkeypatch.setattr(api.agent, "_contact", lambda: "Téléphone AFI.")
    monkeypatch.setattr(api, "normaliser", lambda texte, use_llm=True: {
        "lang": "fr", "ecriture": "latin", "question_fr": texte, "concepts": [], "perimetre": "hors_sujet"})
    r = api.chatbot(api.Demande(message="recette du couscous", lang="fr"))
    assert "sort de ce cadre" in r.message and r.source == "regle" and faux_agent == {}


def test_la_recherche_est_prechauffee_avant_le_modele(monkeypatch):
    """Vu : bge-m3 chargé après Qwen sur un PC de 16 Go → l'API plantait faute de mémoire."""
    import donnees.recherche as recherche

    ordre = []
    monkeypatch.setattr(api.agent, "RECHERCHE_DOCUMENTS", True)
    monkeypatch.setattr(recherche, "prechauffer", lambda: ordre.append("recherche"))
    monkeypatch.setattr(api.agent, "prechauffer", lambda: ordre.append("qwen") or True)
    api._prechauffer()
    assert ordre == ["recherche", "qwen"] and api.PRECHAUFFAGE["termine"] is True


def test_hors_sujet_avec_un_lieu(monkeypatch):
    """Vu : « What is the weather in Tunis today? » renvoyait les zones de Tunis."""
    from langue import normaliser as p1

    monkeypatch.setattr(p1, "_appeler_llm", lambda system, user, max_tokens=120: "NON" if max_tokens == 3 else None)
    monkeypatch.setattr(api, "contexte_question", None)
    monkeypatch.setattr(api.agent, "_contact", lambda: "Téléphone AFI.")
    monkeypatch.setattr(api.agent, "repondre", lambda *a, **k: pytest.fail("l'agent ne doit pas être appelé"))
    monkeypatch.setattr(api, "rediger", lambda message_fr, lang, ecriture: message_fr)   # pas de vrai modèle
    r = api.chatbot(api.Demande(message="What is the weather in Tunis today?", lang="fr"))
    assert r.source == "regle" and "[[ZONE:" not in r.message



def test_la_reponse_suit_la_langue_de_la_question(faux_agent, monkeypatch):
    """Bouton traduit : sa langue ; « Sfax ? » : la langue de la question précédente."""
    from langue.normaliser import normaliser as vrai_normaliser

    recu = []
    monkeypatch.setattr(api, "normaliser", vrai_normaliser)
    monkeypatch.setattr(api, "rediger", lambda message_fr, lang, ecriture: recu.append((lang, ecriture)) or message_fr)
    monkeypatch.setattr(api.agent, "reponse_par_les_outils", lambda message, concepts=None: {
        "message": "ok", "source": "sql", "action": None, "outils": []})

    api.chatbot(api.Demande(message="Contact the AFI", lang="fr"))
    assert faux_agent == {} and recu[-1] == ("en", "latin")

    historique = [{"role": "user", "content": "Which zones do you have in Bizerte?"}, {"role": "assistant", "content": "..."}]
    api.chatbot(api.Demande(message="Sfax ?", lang="fr", history=historique))
    assert recu[-1] == ("en", "latin")

    api.chatbot(api.Demande(message="عرض القطع", lang="fr"))
    assert recu[-1] == ("ar", "arabe")


def test_une_panne_donne_un_message_et_non_une_erreur(faux_agent, monkeypatch):
    """Audit du 28/11 : base arrêtée → erreur 500 (API) ou « Erreur locale : ... » (page)."""
    def panne(*a, **k):
        raise ConnectionError("connection timeout expired")
    monkeypatch.setattr(api.agent, "repondre", panne)
    r = api.chatbot(api.Demande(message="Je cherche un lot à Sfax", lang="fr"))
    assert r.message == api.agent.MESSAGE_INDISPONIBLE and r.source == "regle"
    assert "timeout" not in r.message


def test_l_avis_retrouve_sa_question(faux_agent):
    r = api.chatbot(api.Demande(message="Je cherche un lot à Sfax", lang="fr"))
    echange = api.reponse_retenue(r.log_id)
    assert echange["question"] == "Je cherche un lot à Sfax" and echange["reponse"] == r.message
    assert api.reponse_retenue("pas un nombre") is None


def test_la_connexion_a_la_base_a_un_delai():
    from donnees.reglages import dsn
    assert "connect_timeout=" in dsn()


def test_base_arretee_reponse_immediate(faux_agent, monkeypatch):
    monkeypatch.setattr(api.agent, "SUR_BASE", True)
    monkeypatch.setattr(api, "_base_joignable", lambda: False)
    monkeypatch.setattr(api.agent, "repondre", lambda *a, **k: pytest.fail("ni outils ni modèle sans base"))
    r = api.chatbot(api.Demande(message="Je cherche un lot à Sfax", lang="fr"))
    assert r.message == api.agent.MESSAGE_INDISPONIBLE


def test_pas_de_nouvel_essai_juste_apres_une_panne(monkeypatch):
    import psycopg
    from donnees import reglages
    essais = []
    monkeypatch.setattr(reglages, "connexion", lambda: essais.append(1) or (_ for _ in ()).throw(
        psycopg.OperationalError("connection timeout expired")))
    monkeypatch.setattr(reglages._locale, "conn", None, raising=False)
    monkeypatch.setitem(reglages._derniere_panne, "instant", None)
    for _ in range(3):
        with pytest.raises(psycopg.OperationalError):
            reglages.connexion_lecture()
    assert len(essais) == 1 and reglages.base_en_panne()
