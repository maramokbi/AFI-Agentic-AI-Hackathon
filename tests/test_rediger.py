"""Tests de langue/rediger.py (tâche T1). Qwen est remplacé par un faux traducteur.

Critère de la fiche P1 : les balises et les nombres sont identiques avant et après,
sur 20 réponses.
"""

import pytest

from langue import rediger as r

REPONSES = [
    "Voici une zone adaptée : [[ZONE:931803:El Krib]]. [[CHOIX:Voir les pièces]]",
    "- [[ZONE:931009:EL MAHRES]] (Sfax) : 35 DT/m²\n- [[ZONE:931006:THYNA]] (Sfax) : 100 DT/m²\n[[CHOIX:Voir les lots]]",
    "Le plus grand lot disponible fait 2909 m², dans la zone [[ZONE:931011:MENZEL CHEKIR]].",
    "- [[LOT:5315:Lot C11]] : 622 m²\n- [[LOT:5317:Lot C2]] : 724 m²\n[[CHOIX:Voir les pièces]]",
    "3 autre(s) lot(s) : disponibilité à confirmer auprès de l'AFI.",
    "Prix : 32 DT/m². Surface totale : 100200 m². Gare (Gaafour) : 16 km.",
    "Téléphone +216 71 124 260. Source : chatbot_connaissances:26",
    "Aucune zone ne correspond à ces critères. [[CHOIX:Contacter l'AFI]]",
    "Le cahier des charges est ici : [[PDF:https://www.afi.nat.tn/cc.pdf#page=39:Article 10]]",
    "Bonjour ! Comment puis-je vous aider ?",
    "La zone est à 1.2 km d'une banque et à 140 km du port.",
    "Eau potable : 40 m³/jour/ha. Électricité : 100 kVA/ha.",
    "Il y a 20 lots disponibles sur 33 dans [[ZONE:931803:El Krib]].",
    "[[ZONE:999001:A]] puis [[ZONE:999001:A]] : la même balise deux fois, à 35 et 35 DT.",
    "Les frais sont de 0 dinar.",
    "Zone 1, zone 2, zone 3 : 10, 20 et 30 DT/m².",
    "COS 0,6 et hauteur maximale 12 m (article 10, page 39).",
    "Je n'ai pas trouvé cette information. [[CHOIX:Contacter l'AFI]]",
    "Lot A1 de 10000 m² à 2,5 km de l'autoroute A1.",
    "Réponse sur 2 lignes.\nDeuxième ligne avec 7 mots et [[CHOIX:Oui]] [[CHOIX:Non]].",
]


def faux_traducteur(texte_masque, lang, ecriture):
    """Traduit « à la main » : garde les repères, change les mots."""
    return "TR " + texte_masque.replace("zone", "area").replace("lot", "plot")


@pytest.fixture(autouse=True)
def sans_modele_de_dialecte(monkeypatch):
    """Par défaut, aucun modèle de dialecte, quel que soit le config.yaml du poste."""
    monkeypatch.setattr(r, "modele_dialecte", lambda: None)


@pytest.fixture
def qwen(monkeypatch):
    monkeypatch.setattr(r, "_traduire", faux_traducteur)


@pytest.fixture
def derja(monkeypatch):
    """Un modèle de dialecte est réglé (ex. ESPRIT-Derja-Qwen3-8B-v2 dans Ollama)."""
    monkeypatch.setattr(r, "modele_dialecte", lambda: "faux-derja")


# --- Avec un modèle de dialecte ----------------------------------------------------------

def test_avec_modele_de_dialecte_on_repond_en_tunisien(derja, monkeypatch):
    assert r.langue_de_redaction("tn", "arabizi") == "tn"
    assert r.langue_de_redaction("tn", "arabe") == "tn"
    assert r.langue_de_redaction("en", "latin") == "en"       # les autres langues ne changent pas

    recu = []
    monkeypatch.setattr(r, "_traduire", lambda t, lang, ecr: recu.append((lang, ecr)) or "famma 9at3a : " + t)
    message = "Le plus grand lot fait 2909 m², dans la zone [[ZONE:931011:MENZEL CHEKIR]]."
    resultat = r.rediger(message, "tn", "arabizi")

    assert recu == [("tn", "arabizi")]                         # question en arabizi → réponse en arabizi
    assert resultat.startswith("famma 9at3a : ")               # 9 et 3 collés à des lettres : acceptés
    assert "2909 m²" in resultat and "[[ZONE:931011:MENZEL CHEKIR]]" in resultat

    r.rediger(message, "tn", "arabe")
    assert recu[-1] == ("tn", "arabe")                         # lettres arabes → lettres arabes


def test_arabizi_un_nombre_isole_ajoute_est_rejete(derja, monkeypatch):
    monkeypatch.setattr(r, "_traduire", lambda t, *a: t + " b 12 dinar")
    message = "Prix : 35 DT/m² dans [[ZONE:931803:El Krib]]."
    assert r.rediger(message, "tn", "arabizi") == message


def test_arabizi_unite_modifiee_rejetee(derja, monkeypatch):
    """Vu avec le vrai Qwen : « m² » devenu « m3 »."""
    monkeypatch.setattr(r, "_traduire", lambda t, *a: "soum " + t.replace("m²", "m3"))
    message = "Prix : 35 DT/m² dans [[ZONE:931803:El Krib]]."
    assert r.rediger(message, "tn", "arabizi") == message


def test_nombre_isole():
    assert r._NOMBRE_ISOLE.findall("famma 9at3a b 35 dinar w 7ata 2,5 km") == ["35", "2,5"]


def test_proteger_puis_restaurer_redonne_le_texte():
    for texte in REPONSES:
        masque, reperes = r.proteger(texte)
        assert "[[" not in masque and not r._NOMBRE.search(r._REPERE.sub("", masque))
        assert r.restaurer(masque, reperes) == texte


@pytest.mark.parametrize("lang, ecriture", [("en", "latin"), ("ar", "arabe"), ("tn", "arabe"),
                                            ("de", "latin"), ("tr", "latin")])
def test_balises_et_nombres_identiques_sur_20_reponses(qwen, lang, ecriture):
    assert len(REPONSES) == 20
    for texte in REPONSES:
        resultat = r.rediger(texte, lang, ecriture)
        assert resultat.startswith("TR ")                 # la traduction a bien été gardée
        assert r.identiques(texte, resultat)


def test_langue_de_redaction():
    assert r.langue_de_redaction("en", "latin") == "en"
    assert r.langue_de_redaction("fr", "latin") is None
    assert r.langue_de_redaction("tn", "arabe") == "ar"      # dialecte en lettres arabes → arabe standard
    assert r.langue_de_redaction("tn", "arabizi") is None    # arabizi → réponse en français
    assert r.langue_de_redaction("dz", "latin") is None


def test_traduction_videe_de_son_texte_rejetee(monkeypatch):
    """Vu avec le vrai Qwen : il rend les repères sans aucun mot."""
    monkeypatch.setattr(r, "_traduire", lambda t, *a: "\n".join(r._REPERE.findall(t)))
    assert r.rediger(REPONSES[2], "en", "latin") == REPONSES[2]


def test_unite_modifiee_rejetee(monkeypatch):
    """Vu avec le vrai Qwen : « m² » devenu « m3 »."""
    monkeypatch.setattr(r, "_traduire", lambda t, *a: t.replace("m²", "m3"))
    assert r.rediger(REPONSES[2], "en", "latin") == REPONSES[2]


def test_le_francais_n_est_pas_traduit(qwen):
    assert r.rediger(REPONSES[0], "fr", "latin") == REPONSES[0]


def test_qwen_indisponible_reponse_en_francais(monkeypatch):
    monkeypatch.setattr(r, "_traduire", lambda *a: None)
    assert r.rediger(REPONSES[1], "en", "latin") == REPONSES[1]


def test_un_repere_perdu_rejette_la_traduction(monkeypatch):
    monkeypatch.setattr(r, "_traduire", lambda t, *a: t.replace("⟦B1⟧", ""))
    assert r.rediger(REPONSES[0], "en", "latin") == REPONSES[0]


def test_un_repere_repete_rejette_la_traduction(monkeypatch):
    monkeypatch.setattr(r, "_traduire", lambda t, *a: t + " ⟦N1⟧")
    assert r.rediger(REPONSES[5], "en", "latin") == REPONSES[5]


def test_un_nombre_ajoute_rejette_la_traduction(monkeypatch):
    monkeypatch.setattr(r, "_traduire", lambda t, *a: t + " (about 12 dollars)")
    assert r.rediger(REPONSES[5], "en", "latin") == REPONSES[5]


def test_question_en_arabizi_reponse_en_francais(monkeypatch):
    """Qwen n'écrit pas un arabizi lisible : on ne lui demande pas, la réponse reste en français."""
    appels = []
    monkeypatch.setattr(r, "_traduire", lambda *a: appels.append(a) or "charabia")
    message = "Prix : 35 DT/m² dans [[ZONE:931803:El Krib]]."
    assert r.rediger(message, "tn", "arabizi") == message
    assert appels == []
