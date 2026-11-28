"""Tests du résolveur de lieux (donnees/entites.py), sans base de données : zones données à la main."""

import pytest

from donnees import entites
from donnees.entites import corriger_lieux, resoudre_lieux

# (code_zone, nom_fr, nom_ar, gouvernorat, visible) : extrait réel de dalila.v_zones
ZONES = [
    (931803, "El Krib", "الكريب", "Siliana", True),
    (932001, "GAFSA", "قفصة", "Gafsa", False),
    (931804, "El Kef Extension", "الكاف توسعة", "Le Kef", True),
    (932119, "Ras El Morj Monastir", "راس المرج المنستير", "Monastir", True),
    (930901, "MATEUR", "ماطر", "Bizerte", True),
    (930301, "ARIANA AEROPORT", "أريانة المطار", "Ariana", True),
    (932150, "Kasserine 3", "القصرين 3", "Kasserine", False),
    (931100, "Tataouine el khabta", "تطاوين الخبطة", "Tataouine", True),
]


def noms(texte, **options):
    return [(l["type"], l["code_zone"], l["nom"]) for l in resoudre_lieux(texte, zones=ZONES, **options)]


@pytest.mark.parametrize("forme", ["gaseline", "gasserine", "el kasrine", "GASRINE", "القصرين"])
def test_kasserine_mal_ecrit(forme):
    assert noms(forme) == [("gouvernorat", None, "Kasserine")]


@pytest.mark.parametrize("forme, attendu", [
    ("bizert", "Bizerte"), ("binzart", "Bizerte"), ("kef", "Le Kef"), ("قفصة", "Gafsa"),
    ("sfa9s", "Sfax"), ("sousa", "Sousse"), ("tounes", "Tunis"), ("ben 3arous", "Ben Arous"),
])
def test_gouvernorats_et_alias(forme, attendu):
    assert noms(forme) == [("gouvernorat", None, attendu)]


@pytest.mark.parametrize("forme", ["el krib", "el kreb", "El-Krib", "الكريب"])
def test_zone_el_krib(forme):
    assert noms(forme) == [("zone", 931803, "El Krib")]


def test_zone_et_gouvernorat_du_meme_nom():
    assert noms("Gafsa") == [("gouvernorat", None, "Gafsa")]
    assert noms("Gafsa", preference="zone") == [("zone", 932001, "Gafsa".upper())]


def test_nom_de_zone_sans_son_gouvernorat_et_nom_long():
    assert noms("hauteur maximale à Ras El Morj") == [("zone", 932119, "Ras El Morj Monastir")]
    assert noms("la zone el kef extension") == [("zone", 931804, "El Kef Extension")]


@pytest.mark.parametrize("texte", [
    "recette du couscous", "quels documents fournir pour acheter un lot ?",
    "hauteur maximale des constructions", "un terrain près de l'aéroport", "n7eb 9at3a",
    "Quelle est la capitale de la France ?",
    # vus le 28/11 sur tests/questions.jsonl
    "ما هي الوثائق المطلوبة؟", "ما هي أقرب المناطق الصناعية إلى ميناء؟", "Meine Bank verlangt ein Dokument",
    "bir arsa arıyorum", "chnowa el wtha2e9 el matlouba bech nechri 9at3a", "3andi projet sardine",
    "n7eb 9at3a 3000 m2 9rib mel port",
    # audit du 28/11 : le pays pris pour le gouvernorat de Tunis
    "I want to create a food-processing factory in Tunisia", "usine en Tunisie", "Grundstück in Tunesien",
])
def test_aucun_lieu_invente(texte):
    """Vu : « hauteur » pris pour la zone « Mateur », « aéroport » pour « Ariana Aéroport »."""
    assert noms(texte) == []


def test_un_nombre_n_est_pas_un_numero_de_zone():
    assert noms("3000 m2 à Kasserine 3000") == [("gouvernorat", None, "Kasserine")]


def test_position_forme_lue_et_correction():
    lieux = resoudre_lieux("des zones à gaseline ?", zones=ZONES)
    assert lieux[0]["forme_lue"] == "gaseline" and 0.75 <= lieux[0]["score"] <= 1
    assert corriger_lieux("des zones à gaseline ?", lieux) == "des zones à Kasserine ?"


def test_sans_base_les_gouvernorats_restent_connus(monkeypatch):
    monkeypatch.setattr(entites, "_zones_de_la_base", lambda: [])
    entites.vider_cache()
    try:
        assert [l["nom"] for l in resoudre_lieux("n7eb 9at3a f gaseline")] == ["Kasserine"]
    finally:
        entites.vider_cache()


def test_lettres_arabes_avec_prefixe_ou_sans_article():
    assert noms("نحب نقارن بين المناطق الصناعية في سوسة وصفاقس") == [
        ("gouvernorat", None, "Sousse"), ("gouvernorat", None, "Sfax")]
    assert noms("قصرين") == [("gouvernorat", None, "Kasserine")]
    assert noms("Monastr") == [("gouvernorat", None, "Monastir")]        # faute de frappe d'une lettre
