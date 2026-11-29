"""Glossaire tunisien / arabe / anglais → français (donnees/glossaire.py) et reclassement léger de la recherche."""

from donnees.glossaire import enrichir, termes_francais


def test_mots_tunisiens_arabes_et_anglais_traduits():
    assert {"vendre", "cession"} <= set(termes_francais("nejjem nbi3 el terrain mte3i"))
    assert "hauteur" in termes_francais("9addech men tabe9 najjem nbni")
    assert "aéroport" in termes_francais("قريبة من المطار")          # avec l'article
    assert "clôture" in termes_francais("how high can the fence be")
    assert termes_francais("recette du couscous") == []


def test_enrichir_garde_le_texte_d_origine():
    assert enrichir("n7eb ardh").startswith("n7eb ardh ") and "terrain" in enrichir("n7eb ardh")
    assert enrichir("bonjour") == "bonjour"


def test_reclassement_leger(monkeypatch):
    from donnees import recherche

    monkeypatch.setattr(recherche, "config", lambda: {"recherche": {"bonus_zone": 0.1,
                                                                    "poids_leger": {"rrf": 0.7, "sens": 0.0, "mots": 0.3}}})
    passages = [
        {"titre": "Article 5", "texte": "Le stationnement des véhicules est interdit.", "texte_fr": None,
         "score_rrf": 0.033, "similarite": 0.6, "code_zone": 1},
        {"titre": "Article 10", "texte": "La hauteur maximale des constructions est de 12 mètres.", "texte_fr": None,
         "score_rrf": 0.030, "similarite": 0.6, "code_zone": 1},
    ]
    classes = recherche.reclasser_leger("hauteur maximale construction", passages, code_zone=1)
    assert classes[0]["titre"] == "Article 10"                 # les mots de la question l'emportent


def test_francais_courant_vers_les_mots_des_cahiers():
    from donnees.glossaire import termes_francais

    assert "morcellement" in termes_francais("puis-je diviser mon terrain en plusieurs parcelles")
    assert "clôture" in termes_francais("quelle hauteur pour le mur")
    assert "enseigne" in termes_francais("puis-je mettre un panneau publicitaire")
