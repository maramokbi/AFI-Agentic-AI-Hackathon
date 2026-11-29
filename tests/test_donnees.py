"""Tests P2 sans base de données (rapides) + tests avec base (sautés si Postgres absent)."""
import pytest

from donnees.decoupage import blocs, regrouper, sections
from donnees.import_afi import lire_dump, type_pg
from donnees.langues import detecter_langue
from donnees.recherche import fusion_rrf
from donnees.traduction import memes_nombres

DUMP = """
CREATE TABLE `lots` (
  `LOT_ID` int(11) NOT NULL,
  `ZONE_ID` varchar(50) NOT NULL,
  `LOT_PROMOTEUR` varchar(200) DEFAULT '',
  `LOT_SUP` int(10) UNSIGNED DEFAULT 0
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

INSERT INTO `lots` (`LOT_ID`, `ZONE_ID`, `LOT_PROMOTEUR`, `LOT_SUP`) VALUES
(1, '931803', 'Société l\\'Avenir (A), Tunis', 500),
(2, '931803', '', NULL),
(3, '88888', 'م.الكيميائي', 0);

ALTER TABLE `lots`
  ADD PRIMARY KEY (`LOT_ID`);
"""


def test_lecture_dump():
    t = lire_dump(DUMP)["lots"]
    assert [c for c, _ in t.colonnes] == ["lot_id", "zone_id", "lot_promoteur", "lot_sup"]
    assert t.cle == ["lot_id"]
    assert t.lignes[0] == ["1", "931803", "Société l'Avenir (A), Tunis", "500"]
    assert t.lignes[1][3] is None
    assert t.lignes[2][2] == "م.الكيميائي"


def test_types():
    assert type_pg("int(10) UNSIGNED") == "bigint"
    assert type_pg("tinyint(1)") == "smallint"
    assert type_pg("decimal(16,3)") == "numeric(16,3)"
    assert type_pg("mediumtext") == "text"


def test_tableau_jamais_coupe():
    texte = "Article 1\nIntro.\n\n| a | b |\n|---|---|\n| 1 | 2 |\n| 3 | 4 |\n\nSuite."
    b = blocs(texte)
    assert "| a | b |\n|---|---|\n| 1 | 2 |\n| 3 | 4 |" in b


def test_sections_par_article():
    texte = "Préambule\n\nArticle 1 : Objet\nLe présent cahier...\n\nArticle 2 : Activités\nSont autorisées..."
    titres = [t for t, _ in sections(texte)]
    assert titres == [None, "Article 1 : Objet", "Article 2 : Activités"]


def test_regrouper_respecte_taille():
    texte = "\n\n".join(f"Paragraphe numéro {i} avec du texte." for i in range(100))
    morceaux = regrouper(texte, 300, 50)
    assert len(morceaux) > 5
    assert all(len(m) <= 400 for m in morceaux)


def test_langues():
    assert detecter_langue("يخضع هذا الكراس إلى الشروط التالية") == "ar"
    assert detecter_langue("Le présent cahier des charges fixe les conditions de la zone") == "fr"
    assert detecter_langue("This guide is for the investors of the industrial land") == "en"


def test_nombres_traduction():
    assert memes_nombres("الارتفاع الأقصى 12 م و 30%", "La hauteur maximale est de 12 m et 30 %")
    assert memes_nombres("مساحة ١٢٠٠ م²", "Superficie de 1200 m²")
    assert not memes_nombres("12 m", "15 m")


def test_rrf():
    s = fusion_rrf([[1, 2, 3], [3, 1], [3]], k=60)
    assert max(s, key=s.get) == 3


def test_rrf_ponderee():
    """Le plein texte pèse moins que les vecteurs : un passage premier en plein texte seulement
    passe derrière le premier des vecteurs."""
    s = fusion_rrf([[1, 2], [2, 3]], k=60, poids=[1.0, 0.3])
    assert max(s, key=s.get) == 2          # présent dans les deux listes
    s = fusion_rrf([[1], [3]], k=60, poids=[1.0, 0.3])
    assert s[1] > s[3]


def test_articles_cites():
    from donnees.recherche import articles_cites

    assert articles_cites("que dit l'article 12 du cahier ?") == [12]
    assert articles_cites("art. 5 et article n° 7") == [5, 7]
    assert articles_cites("الفصل ١٢ من كراس الشروط") == [12]
    assert articles_cites("lot de 3000 m2 à Sfax") == []


def test_un_resultat_par_article():
    from donnees.recherche import regrouper

    res = [{"origine": "cahier_charges", "origine_id": 1, "titre": "CC.pdf — Article 7", "id": 1},
           {"origine": "cahier_charges", "origine_id": 1, "titre": "CC.pdf — Article 7", "id": 2},
           {"origine": "cahier_charges", "origine_id": 1, "titre": "CC.pdf — Article 8", "id": 3},
           {"origine": "connaissance", "origine_id": 14, "titre": "Documents", "id": 4},
           {"origine": "connaissance", "origine_id": 14, "titre": "Documents", "id": 5}]
    assert [r["id"] for r in regrouper(res)] == [1, 3, 4]


# ---------------------------------------------------------------- avec la base
def _base():
    try:
        from donnees.reglages import connexion

        c = connexion()
        c.execute("SELECT 1 FROM dalila.zones LIMIT 1")
        return c
    except Exception:
        return None


base = pytest.mark.skipif(_base() is None, reason="Postgres/dalila non disponible")


@base
def test_aucun_promoteur_dans_dalila():
    with _base() as c:
        n = c.execute("SELECT count(*) FROM information_schema.columns WHERE table_schema = 'dalila' "
                      "AND column_name ILIKE '%promoteur%'").fetchone()[0]
    assert n == 0


@base
def test_comptes_import():
    with _base() as c:
        assert c.execute("SELECT count(*) FROM dalila.zones").fetchone()[0] == 185
        assert c.execute("SELECT count(*) FROM dalila.lots").fetchone()[0] == 6579
        assert c.execute("SELECT count(*) FROM dalila.zones WHERE gouv_id IS NULL").fetchone()[0] == 0


@base
def test_pas_disponible_sans_code_confirme():
    with _base() as c:
        n = c.execute("""SELECT count(*) FROM dalila.v_lots l LEFT JOIN dalila.codes c
                         ON c.champ = 'lot_etape' AND c.code = l.etape_code
                         WHERE l.disponible AND c.disponible IS NOT TRUE""").fetchone()[0]
    assert n == 0


@base
def test_disponibles_comme_le_chatbot_afi():
    # chiffres annoncés par le chatbot AFI (afi.chatbot_logs) pour quelques zones
    attendu = {88888: 159, 931899: 76, 930900: 57, 932119: 54, 931500: 19, 931606: 0}
    with _base() as c:
        lignes = c.execute("SELECT code_zone, nb_lots_disponibles FROM dalila.v_zones WHERE code_zone = ANY(%s)",
                           (list(attendu),)).fetchall()
    assert dict(lignes) == attendu


def test_titres_des_cahiers():
    from donnees.decoupage import TITRE
    for t in ["Article Premier -Le cahier des charges", "Article 14 : Coefficient d'utilisation foncière",
              "TITRE PREMIER : OBJET DU CAHIER DES CHARGES", "15 . 3 - Assainissement :", "13 - 1 : Espaces plantés",
              "Article I – Les pièces écrites", "**Article 2 – Les pièces graphiques**"]:
        assert TITRE.match(t), t
    for t in ["Le présent règlement s'applique", "- 1 place de stationnement pour 30 m2", "2020"]:
        assert not TITRE.match(t), t


def test_entetes_retires():
    from donnees.decoupage import nettoyer_pages
    entete = "CAHIER DES CHARGES DU LOTISSEMENT DE LA ZI D'EL KRIB"
    pages = [(i, f"{entete}\nTexte propre {i}.\n{i}") for i in range(1, 8)]
    for _, texte in nettoyer_pages(pages):
        assert entete not in texte and "Texte propre" in texte
        assert not texte.strip().endswith(tuple("0123456789"))


def test_ocr_ligne_a_ligne_coupe_aux_articles():
    texte = ("CAHIER DES CHARGES\nArticle 9 : Coefficient d'occupation du sol\nLe COS maximum autorisé est de 0,50.\n"
             "Article 10 : Hauteur maximale des constructions\nLa hauteur ne pourra excéder 16 mètres.")
    titres = [t for t, _ in sections(texte)]
    assert titres == [None, "Article 9 : Coefficient d'occupation du sol", "Article 10 : Hauteur maximale des constructions"]


def test_regles_phrases_exactes():
    from donnees.regles import extraire
    pages = [(14, "24 . 2 - 1 Coefficient d'occupation du sol\nLe C.O.S maximum est de 50% de la superficie du terrain sous réserve du\n"
                  "respect des dispositions relatives aux marges de retrait.\nLe C.U.F maximum = 1,5."),
             (16, "25. 4 - Hauteur des constructions\nPour les zones à vocation industrielle la hauteur des constructions ne pourra excéder 12 mètres."),
             (12, "23. 2 - Sont autorisés :\nLes industries manufacturières.\n23. 3 - Sont interdites :\nLes dépôts de ferraille."),
             (25, "Article 34 - Autorisation de raccordement pour nécessité de chantier\nTexte.")]
    r = {(x["regle"], x["page"]): x for x in extraire(pages)}
    assert "50%" in r[("cos", 14)]["valeur"] and "marges de retrait" in r[("cos", 14)]["valeur"]
    assert "1,5" in r[("cuf", 14)]["valeur"]
    assert "12 mètres" in r[("hauteur_max", 16)]["valeur"]
    assert "manufacturières" in r[("activites_autorisees", 12)]["extrait"]
    assert "ferraille" in r[("activites_interdites", 12)]["extrait"]
    assert ("activites_autorisees", 25) not in r


def test_regles_contexte_sous_zone():
    from donnees.regles import extraire
    pages = [(20, "## CHAPITRE II : REGLEMENT APPLICABLE A LA ZONE « A » ZONE DES GRANDS LOTS\n"
                  "## Article 10 : Hauteur maximale des constructions\n"
                  "La hauteur des constructions ne pourra excéder 14 mètres.\n"
                  "Les clôtures mitoyennes auront une hauteur maximale de 2,20 m."),
             (24, "## CHAPITRE III : REGLEMENT APPLICABLE A LA ZONE « B » ZONE DE MOYENS LOTS\n"
                  "## Article 10 : Hauteur maximale des constructions\n"
                  "La hauteur des constructions ne pourra excéder 16 mètres.")]
    r = extraire(pages)
    h = [x for x in r if x["regle"] == "hauteur_max"]
    assert len(h) == 2
    assert "ZONE « A »" in h[0]["extrait"] and "14 mètres" in h[0]["extrait"]
    assert "ZONE « B »" in h[1]["extrait"] and "16 mètres" in h[1]["extrait"]
    assert any(x["regle"] == "clotures" and "2,20" in x["valeur"] for x in r)


def test_html_ocr_vers_markdown():
    from donnees.decoupage import html_vers_markdown
    brut = ('Titre\n<div style="text-align:\n\ncenter;"><img src="imgs/a.jpg" alt="Image" /></div>\n'
            '<div style="text-align: center;"><html><body><table border="1"><tr><td>Lot</td><td>m²</td></tr>'
            '<tr><td colspan="2">Zone A</td></tr><tr><td>1</td><td>2 395</td></tr></table></body></html></div>')
    propre = html_vers_markdown(brut)
    assert "<" not in propre
    assert "| Lot | m² |" in propre and "| Zone A |  |" in propre and "| 1 | 2 395 |" in propre


def test_reranker_reclasse_et_favorise_la_zone(monkeypatch):
    from donnees import recherche

    class Faux:
        def predict(self, paires, **_):
            return [0.9 if "hauteur" in texte else 0.2 for _, texte in paires]

    monkeypatch.setattr(recherche, "modele_reranker", lambda: Faux())
    passages = [dict(titre=None, texte="prix", texte_fr=None, code_zone=1),
                dict(titre="Art. 7", texte="hauteur 12 m", texte_fr=None, code_zone=2),
                dict(titre=None, texte="prix du m2", texte_fr=None, code_zone=3)]
    res = recherche.reclasser("hauteur maximale", passages, code_zone=3)
    assert res[0]["code_zone"] == 2 and res[0]["score_reranker"] == 0.9
    assert res[1]["code_zone"] == 3  # 0,2 + bonus de zone passe devant l'autre 0,2


def test_lien_page_pdf():
    from donnees.recherche import lien_page
    c = {"url": "https://www.afi.nat.tn/x.pdf", "origine": "cahier_charges", "page_debut": 34}
    assert lien_page(c) == "https://www.afi.nat.tn/x.pdf#page=34"
    assert lien_page({"url": None, "origine": "connaissance", "page_debut": None}) is None


@base
def test_rechercher_format_p3():
    from donnees.recherche import rechercher
    res = rechercher("comment obtenir une attestation de mainlevée", 3)
    assert 0 < len(res) <= 3
    assert {"texte", "source", "url", "url_page", "page", "origine", "code_zone", "score"} <= set(res[0])


# ---------------------------------------------------------------- signalements et outils de l'agent
def test_anonymiser():
    from donnees.signalements import anonymiser
    t = anonymiser("je m'appelle Sami Ben Ali, tel 98 123 456, mail sami@x.tn, CIN 01234567, je cherche un lot de 3000 m2")
    assert "Sami" not in t and "98 123 456" not in t and "sami@x.tn" not in t and "01234567" not in t
    assert "3000 m2" in t and "lot" in t


def test_verdict_de():
    from donnees.recherche import verdict_de
    assert verdict_de(0.70) == "pertinent" and verdict_de(0.53) == "incertain"
    assert verdict_de(0.40) == "hors_sujet" and verdict_de(None) == "hors_sujet"


def test_visiteur_perdu():
    from donnees.signalements import est_incompris
    for m in ["ma fhemtch", "je ne comprends pas", "I don't understand", "ما فهمتش", "??"]:
        assert est_incompris(m), m
    assert not est_incompris("je cherche un lot à Sfax")


@base
def test_classement_des_questions():
    from donnees.signalements import classer, lieu_de
    assert lieu_de("n7eb 9at3a f Sfax")[1] == "Sfax"
    assert classer("recette du couscous", None, "hors_sujet") == "hors_perimetre"
    assert classer("quel est le COS à OM Laatham Sidi Bouzid", None, "hors_sujet") == "document_manquant"
    assert classer("subvention pour un projet de drones", None, "hors_sujet") == "information_absente"
    assert classer("hauteur maximale", None, "pertinent") is None


@base
def test_outils_agent_compatibles_p3(monkeypatch):
    import json
    from donnees import outils_agent as o
    monkeypatch.setattr(o, "_signaler", lambda *a, **k: None)
    z = o.rechercher_zones(gouvernorat="Jendouba")
    assert z["ok"] and z["zones"]
    assert {"code_zone", "zone_libelle_francais", "gouvernorat", "prixunitaire"} <= set(z["zones"][0])
    lots = o.lister_lots(931500, surface_min=2000)
    assert lots["nombre"] == 7 and {"LOT_ID", "LOT_NUM", "LOT_SUP_LOTIS"} <= set(lots["lots"][0])
    d = o.details_zone(931803)
    assert {"zc_libelle_francais", "zc_distance", "zc_unite"} <= set(d["commodites"][0])
    assert {"categorie", "nom", "distance_km"} <= set(d["services_proches"][0])
    assert o.rechercher_zones(gouvernorat="Atlantide")["ok"] is False
    json.dumps([z, lots, d, o.contact_afi()], ensure_ascii=False)       # les résultats partent au LLM en JSON


@base
def test_signalement_d_une_question_mal_ecrite():
    from donnees.signalements import lieu_de
    assert lieu_de("9addech l'hauteur fi el kreb") == (931803, "Siliana")
    assert lieu_de("n7eb 9at3a f gaseline") == (None, "Kasserine")
    assert lieu_de("recette du couscous") == (None, None)


@base
def test_gouvernorat_mal_ecrit_et_libelle_de_source(monkeypatch):
    from donnees import outils_agent as o
    monkeypatch.setattr(o, "_signaler", lambda *a, **k: None)
    for forme in ("gaseline", "Kasserine", "القصرين"):
        r = o.rechercher_zones(gouvernorat=forme)
        assert r["ok"] and r["gouvernorat_compris"] == "Kasserine", forme
    assert o.contact_afi()["source_libelle"] == "FAQ officielle de l'AFI"
    assert o.service_afi("mainlevée")["source_libelle"] == "FAQ officielle de l'AFI"


@base
def test_aucun_lot_propose_le_plus_proche_et_signale(monkeypatch):
    from donnees import outils_agent as o
    vus = []
    monkeypatch.setattr(o, "_signaler", lambda type_, sujet=None, **k: vus.append((type_, sujet)))
    r = o.rechercher_zones(gouvernorat="Sfax", surface_min=3000)
    assert r["nombre"] == 0 and r["plus_grand_lot_disponible"]["superficie_m2"] == 2909
    assert vus == [("demande_non_satisfaite", "lot disponible ≥ 3000 m² à Sfax")]
    assert o.regles_zone(931899)["document_manquant"] is True


@base
def test_signalements_regroupes_et_alerte():
    from donnees.reglages import connexion
    from donnees.signalements import signaler
    sujet = "TEST pytest : lot ≥ 9999 m² à Sfax"
    try:
        g1 = signaler("n7eb 9at3a kbira f Sfax", type="demande_non_satisfaite", personne="pytest-a", sujet=sujet, attendre=True)
        g2 = signaler("je veux un très grand lot à Sfax", type="demande_non_satisfaite", personne="pytest-a", sujet=sujet, attendre=True)
        with connexion() as c:
            assert c.execute("SELECT statut, nb_personnes FROM dalila.signalement_groupes WHERE id=%s", (g1,)).fetchone() == ("nouveau", 1)
        g3 = signaler("lot 10000 m2 Sfax", type="demande_non_satisfaite", personne="pytest-b", sujet=sujet, attendre=True)
        assert g1 == g2 == g3
        with connexion() as c:
            assert c.execute("SELECT statut, nb_personnes, nb_questions FROM dalila.signalement_groupes WHERE id=%s",
                             (g1,)).fetchone() == ("alerte", 2, 3)
            assert c.execute("SELECT count(*) FROM dalila.signalements WHERE personne LIKE 'pytest%%'").fetchone()[0] == 0
    finally:
        with connexion() as c:
            c.execute("DELETE FROM dalila.signalement_groupes WHERE sujet = %s", (sujet,))


@base
def test_questions_resolues_ne_regressent_pas():
    from donnees.reglages import connexion
    from donnees.recherche import rechercher_documents
    with connexion() as c:
        cas = c.execute("SELECT question_fr, question, code_zone, attendu FROM dalila.tests_regression").fetchall()
    for qfr, q, zone, attendu in cas:
        ids = {r["id"] for r in rechercher_documents(qfr, q, zone)}
        assert ids & set(attendu.get("chunk_ids", [])) or not attendu.get("chunk_ids"), qfr


def test_type_de_commodite():
    from donnees.outils_agent import type_commodite
    assert type_commodite("près d'un port") == "port" and type_commodite("ميناء") == "port"
    assert type_commodite("matar") == "aeroport" and type_commodite("électricité") == "electricite"
    assert type_commodite("ma fhemtch") is None and type_commodite("banque") is None


@base
def test_lot_pres_d_un_port_le_moins_cher(monkeypatch):
    # exemple BF10 du cahier des charges : « Lot de 3000 m² près d'un port, moins cher possible »
    from donnees import outils_agent as o
    monkeypatch.setattr(o, "_signaler", lambda *a, **k: None)
    r = o.rechercher_zones(surface_min=3000, commodite="port")
    assert r["nombre"] >= 1 and all(z["proximite"]["distance_km"] <= 30 for z in r["zones"])
    d = o.details_zone(931803)
    assert ("Port (La Goulette)", "140", "km") in [(c["zc_libelle_francais"], c["zc_distance"], c["zc_unite"]) for c in d["commodites"]]


@base
def test_recherche_par_mots_cles_avec_les_lieux_corriges():
    from donnees.recherche import lieux_corriges
    assert lieux_corriges("hauteur maximale fi el kreb") == ("hauteur maximale fi El Krib", 931803)
    assert lieux_corriges("zones industrielles à gaseline") == ("zones industrielles à Kasserine", None)
    assert lieux_corriges("Quelle hauteur maximale ?", "9addech l'hauteur fi el kreb")[1] == 931803


# ---------------------------------------------------------------- provenance des passages
@base
def test_chaque_passage_a_sa_provenance():
    """Document d'origine, page, fichier, source officielle, date d'extraction, statut de validation OCR."""
    with _base() as c:
        incomplets = c.execute("SELECT origine, count(*) FROM dalila.v_chunks_provenance "
                               "WHERE cardinality(manques) > 0 GROUP BY 1").fetchall()
        assert incomplets == []
        # un passage de cahier des charges pointe vers SON document, avec des pages qui existent
        faux = c.execute("""SELECT count(*) FROM dalila.chunks c JOIN dalila.documents d ON d.id = c.document_id
                            WHERE c.origine = 'cahier_charges' AND (c.origine_id <> d.id OR c.source_officielle
                              IS DISTINCT FROM d.url_publique OR c.fichier IS DISTINCT FROM coalesce(d.nom_original, d.fichier)
                              OR NOT EXISTS (SELECT 1 FROM dalila.pages p WHERE p.document_id = d.id
                                             AND p.numero = c.page_debut))""").fetchone()[0]
        assert faux == 0
        statuts = {s for (s,) in c.execute("SELECT DISTINCT statut_validation FROM dalila.chunks")}
        assert statuts <= {"ocr_corrige", "ocr_non_relu", "ocr_a_verifier", "ocr_erreur", "sans_ocr"}
        assert c.execute("SELECT count(*) FROM dalila.chunks WHERE origine <> 'cahier_charges' "
                         "AND statut_validation <> 'sans_ocr'").fetchone()[0] == 0
        assert c.execute("SELECT count(*) FROM dalila.chunks WHERE source_officielle LIKE 'carte/%'").fetchone()[0] == 0


@base
def test_statut_ocr_du_passage_suit_ses_pages():
    """Une page à vérifier dans la plage du passage le rend « ocr_a_verifier » (le pire statut l'emporte)."""
    with _base() as c:
        n = c.execute("""SELECT count(*) FROM dalila.chunks c WHERE c.origine = 'cahier_charges'
                           AND c.statut_validation <> 'ocr_a_verifier'
                           AND EXISTS (SELECT 1 FROM dalila.pages p WHERE p.document_id = c.document_id
                                       AND p.numero BETWEEN c.page_debut AND c.page_fin AND p.statut = 'a_verifier')
                      """).fetchone()[0]
    assert n == 0


@base
def test_recherche_renvoie_la_provenance(monkeypatch):
    """Sans charger bge-m3 (trop lourd pour les tests) : le vecteur d'un passage de la base sert de question."""
    import numpy as np

    from donnees import indexation
    from donnees.recherche import rechercher

    with _base() as c:
        texte = c.execute("SELECT embedding::text FROM dalila.chunks WHERE code_zone = 932119 "
                          "AND origine = 'cahier_charges' AND texte ILIKE '%hauteur%' LIMIT 1").fetchone()[0]
    v = np.array([float(x) for x in texte.strip("[]").split(",")], dtype=np.float32)
    monkeypatch.setattr(indexation, "vecteur", lambda _texte: v)
    res = rechercher("hauteur maximale des constructions", code_zone=932119)
    pdf = [r for r in res if r["origine"] == "cahier_charges"]
    assert pdf, res
    for r in pdf:
        assert r["document_id"] and r["fichier"] and r["source_officielle"].startswith("https://")
        assert r["page"] and r["statut_validation"].startswith("ocr_") and isinstance(r["extrait_le"], str)


# ---------------------------------------------------------------- liens passage ↔ zone, sommaires
@base
def test_liens_passage_zone():
    """Chaque passage d'une zone existante y est relié ; les mentions ne concernent que les passages sans zone."""
    with _base() as c:
        sans_lien = c.execute("""SELECT count(*) FROM dalila.chunks ch JOIN dalila.zones z ON z.code_zone = ch.code_zone
                                 WHERE NOT EXISTS (SELECT 1 FROM dalila.chunk_zones l WHERE l.chunk_id = ch.id
                                                   AND l.code_zone = ch.code_zone AND l.lien = 'origine')""").fetchone()[0]
        mention_sur_zone = c.execute("""SELECT count(*) FROM dalila.chunk_zones l JOIN dalila.chunks ch ON ch.id = l.chunk_id
                                        WHERE l.lien = 'mention' AND ch.code_zone IS NOT NULL""").fetchone()[0]
        assert sans_lien == 0 and mention_sur_zone == 0
        # la fiche FAQ de Jendouba – El Irtiyeh est reliée à sa zone
        assert c.execute("""SELECT count(*) FROM dalila.chunk_zones l JOIN dalila.chunks ch ON ch.id = l.chunk_id
                            JOIN dalila.zones z ON z.code_zone = l.code_zone
                            WHERE ch.origine = 'connaissance' AND ch.origine_id = 91
                              AND z.nom_fr ILIKE '%irtiyeh%'""").fetchone()[0] == 1


@base
def test_sommaires_reperes_et_ecartes():
    from donnees.decoupage import _NATURE
    from donnees.recherche import _filtre

    motif = _NATURE.split("regexp_count(texte, '")[1].split("')")[0]
    sommaire = "Article 1 : Objet ....... 3\nArticle 2 : Morcellement ...... 9\nArticle 3 : Clôtures ..... 12"
    texte = "Article 5 : la hauteur maximale est de 12 m.\nLe COS est de 0,6 ... voir annexe."
    with _base() as c:
        assert c.execute("SELECT regexp_count(%s, %s)", (sommaire, motif)).fetchone()[0] >= 3
        assert c.execute("SELECT regexp_count(%s, %s)", (texte, motif)).fetchone()[0] == 0
        assert c.execute("SELECT count(*) FROM dalila.chunks WHERE nature = 'sommaire'").fetchone()[0] > 0
    assert "sommaire" in _filtre(None, None)[0]


def test_sans_le_lieu():
    """La zone comprise filtre déjà : son nom (et le « à », « fi » devant) quitte le texte comparé."""
    from donnees.recherche import sans_le_lieu

    zones = [(931803, "El Krib", "الكريب", "Siliana", True)]
    import donnees.entites as E
    original = E.resoudre_lieux
    try:
        E.resoudre_lieux = lambda texte, *a, **k: original(texte, zones=zones)
        assert sans_le_lieu("est-ce que je peux revendre mon terrain a el krib", 931803) == \
            "est-ce que je peux revendre mon terrain"
        assert sans_le_lieu("hauteur maximale fi el kreb", 931803) == "hauteur maximale"
        assert sans_le_lieu("el krib", 931803) == "el krib"          # rien d'autre : texte gardé
    finally:
        E.resoudre_lieux = original


def test_fiche_de_service_par_mot_cle():
    from donnees.outils_agent import _fiche_par_mot_cle

    fiches = [{"id": 21, "mots_cles": "leasing, autorisation de vente"},
              {"id": 23, "mots_cles": "mainlevée, main levée, attestation de mainlevée"}]
    assert _fiche_par_mot_cle(fiches, "atestation de main levée comment faire")["id"] == 23
    assert _fiche_par_mot_cle(fiches, "ma société de leasing veut vendre")["id"] == 21
    assert _fiche_par_mot_cle(fiches, "bonjour") is None
