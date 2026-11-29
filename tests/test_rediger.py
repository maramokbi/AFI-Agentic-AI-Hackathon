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


# --- Phrases types en tunisien (langue/phrases_tn.csv), sans modèle ------------------------

def test_tableau_des_phrases_tunisiennes():
    """Mêmes repères dans les trois versions ; aucun chiffre dans l'arabe, aucun nombre isolé en arabizi."""
    import csv
    from pathlib import Path

    chemin = Path(r.__file__).with_name("phrases_tn.csv")
    lignes = list(csv.DictReader(open(chemin, encoding="utf-8", newline="")))
    assert len(lignes) >= 10
    for ligne in lignes:
        attendus = sorted(__import__("re").findall(r"\{[\dx]\}", ligne["fr"])) if ligne["fr"] != "*" else []
        for colonne in ("tn_arabe", "tn_arabizi"):
            assert sorted(__import__("re").findall(r"\{[\dx]\}", ligne[colonne])) == attendus, ligne["cle"]
        sans_reperes = __import__("re").sub(r"\{[\dx]\}", " ", ligne["tn_arabe"])
        assert not any(c.isdecimal() for c in sans_reperes), ligne["cle"]   # « ² » de m² autorisé
        assert not r._NOMBRE_ISOLE.search(__import__("re").sub(r"\{[\dx]\}", " ", ligne["tn_arabizi"])), ligne["cle"]


def test_les_gabarits_de_l_agent_ont_leur_phrase_tunisienne():
    """Si un gabarit de l'agent change, ce test rappelle de mettre le tableau à jour."""
    from agent import agent

    zones_vides = agent.gabarit_zones({"zones": [], "statut_inconnu": 15, "plus_grand_lot_disponible": {
        "code_zone": 931011, "zone_libelle_francais": "MENZEL CHEKIR", "superficie_m2": 2909}})
    lots = agent.gabarit_lots({"statut_inconnu": 3, "lots": [
        {"LOT_ID": n, "LOT_NUM": f"C{n}", "LOT_SUP_LOTIS": 600 + n} for n in range(1, 13)]})
    aucun_lot = agent.gabarit_lots({"lots": []})
    details = agent.gabarit_details({"zone": {"code_zone": 931803, "zone_libelle_francais": "El Krib",
                                              "gouvernorat": "Siliana", "prixunitaire": 32, "zone_sup_total": 100200},
                                     "commodites": [], "services_proches": []})

    for message in (zones_vides, lots, aucun_lot, details, agent.MESSAGE_SANS_INFORMATION):
        for ecriture in ("arabe", "arabizi"):
            resultat = r.rediger(message, "tn", ecriture)
            for mot_francais in ("Aucun", "disponible", "plus grand", "Prix", "Surface", "trouvé", "autre(s)"):
                assert mot_francais not in resultat, (mot_francais, resultat)
            # mêmes balises ; libellés des boutons traduits en arabe, gardés en français en arabizi
            attendu = message if ecriture == "arabizi" else r.traduire_choix(message, "ar")
            assert sorted(r._BALISE.findall(resultat)) == sorted(r._BALISE.findall(attendu))


def test_reponse_de_demo_en_tunisien():
    message = ("Aucune zone ne correspond à ces critères.\n"
               "Le plus grand lot disponible fait 2909 m², dans la zone [[ZONE:931011:MENZEL CHEKIR]].\n"
               "15 autre(s) lot(s) : disponibilité à confirmer auprès de l'AFI.\n[[CHOIX:Contacter l'AFI]]")
    arabe = r.rediger(message, "tn", "arabe")
    assert "2909 m²" in arabe and "15" in arabe and "[[ZONE:931011:MENZEL CHEKIR]]" in arabe
    assert arabe.startswith("ما لقيتش حتى منطقة") and "أكبر قطعة" in arabe
    assert r.identiques(r.traduire_choix(message, "ar"), arabe)
    # Audit du 28/11 (BF3) : une question en arabizi reçoit les phrases types en arabizi.
    assert r.rediger(message, "tn", "arabizi") == (
        "ma l9itech 7atta mant9a tetmecha m3a echourout hedhi.\n"
        "akber 9at3a mawjouda fiha 2909 m², fi mant9et [[ZONE:931011:MENZEL CHEKIR]].\n"
        "famma 15 9at3at okhrin, lazem tet2aked men tawaforhom m3a l'AFI.\n[[CHOIX:Contacter l'AFI]]")


def test_phrase_libre_en_francais_retiree_quand_le_tunisien_suffit():
    """Vu avec le vrai Qwen : sa phrase libre restait en français au-dessus du tunisien."""
    message = ("Désolé, il n'y a pas de lots disponibles à Sfax pour le moment.\n\n"
               "Aucune zone ne correspond à ces critères.\n[[CHOIX:Contacter l'AFI]]")
    assert r.rediger(message, "tn", "arabe") == (
        "ما لقيتش حتى منطقة تتماشى مع الشروط هاذي.\n[[CHOIX:الاتصال بالوكالة العقارية الصناعية]]")
    assert r.rediger(message, "tn", "arabizi") == (
        "ma l9itech 7atta mant9a tetmecha m3a echourout hedhi.\n[[CHOIX:Contacter l'AFI]]")


def test_fiche_sans_phrase_type_reste_entiere(monkeypatch):
    """Texte libre sans phrase type ni modèle : rien n'est retiré (il reste en français)."""
    monkeypatch.setattr(r, "_traduire", lambda *a: None)
    fiche = "Pour obtenir une attestation, déposez une demande au siège.\nSource : chatbot_connaissances:23"
    assert r.rediger(fiche, "tn", "arabizi") == (
        "Pour obtenir une attestation, déposez une demande au siège.\nالمصدر : chatbot_connaissances:23")


def test_introduction_libre_d_une_liste():
    message = ("Voici les zones disponibles à Sfax :\n- [[ZONE:931009:EL MAHRES]] (Sfax) : 35 DT/m²\n"
               "- [[ZONE:931006:THYNA]] (Sfax) : prix non renseigné\n[[CHOIX:Voir les lots]]")
    resultat = r.rediger(message, "tn", "arabe")
    assert resultat.startswith("هاذم النتائج اللي لقيتهم :\n- [[ZONE:931009:EL MAHRES]] (صفاقس) : 35 DT/m²")
    assert "(صفاقس) : السوم موش محدد" in resultat and "Sfax" not in resultat
    # en arabizi : intro et « prix non renseigné » en arabizi, la ligne de prix reste telle quelle
    arabizi = r.rediger(message, "tn", "arabizi")
    assert "- [[ZONE:931009:EL MAHRES]] (Sfax) : 35 DT/m²" in arabizi
    assert "Voici" not in arabizi and "non renseigné" not in arabizi
    assert not any("؀" <= c <= "ۿ" for c in arabizi)


@pytest.mark.parametrize("lang, ecriture", [("en", "latin"), ("ar", "arabe"), ("dz", "arabe"),
                                            ("de", "latin"), ("tr", "latin")])
def test_balises_et_nombres_identiques_sur_20_reponses(qwen, lang, ecriture):
    assert len(REPONSES) == 20
    cible = r.langue_de_redaction(lang, ecriture)
    for texte in REPONSES:
        resultat = r.rediger(texte, lang, ecriture)
        assert resultat != texte                          # la traduction a bien été gardée
        # mêmes balises et nombres ; seuls les libellés des boutons sont traduits
        assert r.identiques(r.traduire_choix(texte, cible), resultat)


def test_langue_de_redaction():
    assert r.langue_de_redaction("en", "latin") == "en"
    assert r.langue_de_redaction("fr", "latin") is None
    assert r.langue_de_redaction("tn", "arabe") == "ar"      # dialecte en lettres arabes → arabe standard
    assert r.langue_de_redaction("tn", "arabizi") == "ar"    # arabizi → lettres arabes (choix du 28/11)
    assert r.langue_de_redaction("dz", "latin") == "ar"


def test_traduction_videe_de_son_texte_rejetee(monkeypatch):
    """Vu avec le vrai Qwen : il rend les repères sans aucun mot."""
    monkeypatch.setattr(r, "_traduire", lambda t, *a: "\n".join(r._REPERE.findall(t)))
    assert r.rediger(REPONSES[10], "en", "latin") == REPONSES[10]


def test_unite_modifiee_rejetee(monkeypatch):
    """Vu avec le vrai Qwen : « m² » devenu « m3 »."""
    monkeypatch.setattr(r, "_traduire", lambda t, *a: t.replace("m²", "m3"))
    texte = "La zone fait 120 m² de bureaux."
    assert r.rediger(texte, "en", "latin") == texte


def test_le_francais_n_est_pas_traduit(qwen):
    assert r.rediger(REPONSES[0], "fr", "latin") == REPONSES[0]


def test_qwen_indisponible_reponse_en_francais(monkeypatch):
    monkeypatch.setattr(r, "_traduire", lambda *a: None)
    assert r.rediger(REPONSES[9], "en", "latin") == REPONSES[9]     # texte libre : reste en français


def test_sans_qwen_les_phrases_fixes_sont_traduites(monkeypatch):
    """Vu le 28/11 : Qwen met 15 à 50 s par réponse et laisse souvent du français."""
    monkeypatch.setattr(r, "_traduire", lambda *a: None)
    assert r.rediger(REPONSES[1], "en", "latin") == (
        "- [[ZONE:931009:EL MAHRES]] (Sfax): 35 DT/m²\n- [[ZONE:931006:THYNA]] (Sfax): 100 DT/m²\n"
        "[[CHOIX:See the lots]]")
    arabe = r.rediger(REPONSES[7], "ar", "arabe")
    assert arabe == "لا توجد منطقة تستجيب لهذه المعايير. [[CHOIX:الاتصال بالوكالة العقارية الصناعية]]"
    assert r.rediger(REPONSES[2], "de", "latin").startswith("Das größte verfügbare Grundstück hat 2909 m²")
    assert "(صفاقس)" in r.rediger(REPONSES[1], "ar", "arabe")      # gouvernorat en lettres arabes


def test_bouton_traduit_rendu_en_francais():
    assert r.choix_en_francais("Contact the AFI") == ("Contacter l'AFI", "en")
    assert r.choix_en_francais("عرض القطع") == ("Voir les lots", "ar")
    assert r.choix_en_francais("Je cherche un lot") == ("Je cherche un lot", None)


def test_seul_le_texte_libre_va_au_modele(monkeypatch):
    recu = []
    monkeypatch.setattr(r, "_traduire", lambda t, *a: recu.append(t) or "Free sentence.")
    monkeypatch.setattr(r, "CACHE_TRADUCTIONS", r.CACHE_TRADUCTIONS.with_name("_test_cache.json"))
    try:
        resultat = r.rediger("Voici ce que j'ai trouvé.\nAucune zone ne correspond à ces critères.", "en", "latin")
        assert recu == ["Voici ce que j'ai trouvé."]
        assert resultat == "Free sentence.\nNo zone matches these criteria."
        assert r.rediger("Voici ce que j'ai trouvé.", "en", "latin") == "Free sentence." and len(recu) == 1   # cache
    finally:
        r.CACHE_TRADUCTIONS.unlink(missing_ok=True)


def test_un_repere_perdu_rejette_la_traduction(monkeypatch):
    monkeypatch.setattr(r, "_traduire", lambda t, *a: t.replace("⟦B1⟧", ""))
    assert r.rediger(REPONSES[0], "en", "latin") == r.traduire_choix(REPONSES[0], "en")   # texte resté en français


def test_un_repere_repete_rejette_la_traduction(monkeypatch):
    monkeypatch.setattr(r, "_traduire", lambda t, *a: t + " ⟦N1⟧")
    assert r.rediger(REPONSES[5], "en", "latin") == REPONSES[5]


def test_un_nombre_ajoute_rejette_la_traduction(monkeypatch):
    monkeypatch.setattr(r, "_traduire", lambda t, *a: t + " (about 12 dollars)")
    assert r.rediger(REPONSES[5], "en", "latin") == REPONSES[5]


def test_question_en_arabizi_reponse_en_lettres_arabes(monkeypatch):
    """Qwen n'écrit pas un arabizi lisible : on ne lui demande jamais d'arabizi, seulement de l'arabe."""
    appels = []
    monkeypatch.setattr(r, "_traduire", lambda texte, lang, ecriture: appels.append((lang, ecriture)) or None)
    r.rediger("Prix : 35 DT/m² dans [[ZONE:931803:El Krib]].", "tn", "arabizi")
    assert appels == [("ar", "arabe")]
    assert r.rediger("- Prix : 35 DT/m²", "dz", "arabizi") == "- السعر : 35 DT/m²"


def test_fiche_de_service_traduite_sans_modele(monkeypatch):
    """Les lignes des fiches de la FAQ sont dans langue/phrases_fiches.csv : pas d'attente du modèle."""
    monkeypatch.setattr(r, "_traduire", lambda *a: pytest.fail("le modèle ne doit pas être appelé"))
    fiche = ("**Attestation de mainlevée**\nFrais : 50 DT.\nÉtapes :\n1) demande écrite justifiée au nom du PDG de l'AFI\n"
             "2) remise au demandeur.\nSource : FAQ officielle de l'AFI")
    assert r.rediger(fiche, "en", "latin") == ("**Release of mortgage certificate**\nFees: 50 DT.\nSteps:\n"
                                                "1) written request with reasons addressed to the AFI CEO\n"
                                                "2) delivery to the applicant.\nSource: official AFI FAQ")
    assert r.rediger(fiche, "ar", "arabe").startswith("**شهادة في رفع اليد**\nالمعاليم : 50 DT.")


def test_les_deux_tableaux_sont_bien_formes():
    import csv
    import re
    for nom in ("phrases.csv", "phrases_fiches.csv"):
        for ligne in csv.DictReader(open(r.Path(r.__file__).with_name(nom), encoding="utf-8")):
            for lang in ("en", "ar", "de", "tr"):
                assert ligne[lang], (nom, ligne["cle"], lang)
                assert sorted(re.findall(r"\{\w\}", ligne["fr"])) == sorted(re.findall(r"\{\w\}", ligne[lang]))


def test_lignes_de_fiche_de_zone_traduites(monkeypatch):
    """Vu : sur la fiche d'une zone, « Route nationale (GP5) : 7 km », « Gare », « bank »… restaient en français."""
    monkeypatch.setattr(r, "_traduire", lambda *a: pytest.fail("le modèle ne doit pas être appelé"))
    fiche = ("- Gare (Gaafour) : 16 km\n- Électricité :  100 kVA/ha\n- Assainissement :  zone non assainie\n"
             "- Banque : Banque Nationale Agricole (17.08 km)")
    assert r.rediger(fiche, "en", "latin") == ("- Railway station (Gaafour): 16 km\n- Electricity: 100 kVA/ha\n"
                                                "- Sanitation: zone without sewerage\n"
                                                "- Bank: Banque Nationale Agricole (17.08 km)")
    arabe = r.rediger(fiche, "ar", "arabe")
    assert "- محطة القطار (Gaafour) : 16 km" in arabe and "منطقة غير مطهرة" in arabe


def test_categories_de_services_en_francais():
    from agent.agent import gabarit_details

    texte = gabarit_details({"zone": {"code_zone": 1, "zone_libelle_francais": "Z", "gouvernorat": "Sfax",
                                      "prixunitaire": 30, "zone_sup_total": 1000}, "commodites": [],
                             "services_proches": [{"categorie": "bank", "nom": "STB", "distance_km": 1.2}]})
    assert "- Banque : STB (1.2 km)" in texte


def test_liste_de_zones_seule_reste_lisible_en_arabizi(monkeypatch):
    """Audit du 28/11 : « N7eb terrain fi Sfax » recevait la liste avec « (صفاقس) »."""
    monkeypatch.setattr(r, "_traduire", lambda *a: pytest.fail("le modèle ne doit pas être appelé"))
    liste = "- [[ZONE:931009:EL MAHRES]] (Sfax) : 35 DT/m²\n- [[ZONE:931006:THYNA]] (Sfax) : 100 DT/m²"
    assert r.rediger(liste, "tn", "arabizi") == liste


def test_le_passage_cite_n_est_jamais_retire(monkeypatch):
    """Audit du 28/11 : le texte de l'APIA disparaissait, seule la ligne « Source » restait."""
    monkeypatch.setattr(r, "_traduire", lambda *a: None)
    message = ("Pêche côtière ;\nAquaculture.\nSource : https://www.apia.com.tn/x\n\n"
               "Zones industrielles proches d'un port :\n- [[ZONE:931006:THYNA]] (Sfax) : 100 DT/m²")
    for ecriture in ("arabizi", "arabe"):
        assert "Aquaculture." in r.rediger(message, "tn", ecriture)


def test_extrait_long_reste_original_avec_mention(monkeypatch):
    """Un extrait de document long n'est pas envoyé au modèle (trop lent sans carte graphique) :
    il garde son texte, annoncé par une phrase dans la langue du visiteur ; les phrases fixes sont traduites."""
    appels = []
    monkeypatch.setattr(r, "_traduire", lambda t, *a: appels.append(t) or "traduit")
    monkeypatch.setattr(r, "traduire_extraits", lambda: False)
    extrait = ("Les projets implantés dans les zones de développement régional bénéficient d'une prime "
               "d'investissement selon le groupe de la zone, dans la limite d'un plafond fixé par décret, "
               "ainsi que de la prise en charge de la contribution patronale.")
    message = "Information à confirmer auprès de l'AFI :\n" + extrait + "\nSource : https://www.tia.gov.tn/fr"
    resultat = r.rediger(message, "en", "latin")
    assert appels == []
    assert "Excerpt from the official document (original text):" in resultat
    assert extrait in resultat and "Source: https://www.tia.gov.tn/fr" in resultat
    assert resultat.startswith("Information to be confirmed with the AFI:")
