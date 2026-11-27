import csv
from pathlib import Path

CHEMIN = Path(__file__).parent.parent / "langue" / "lexique.csv"
LIGNES = list(csv.DictReader(open(CHEMIN, encoding="utf-8-sig")))


def concepts_de(forme):
    return {l["concept"] for l in LIGNES if l["forme"].lower() == forme.lower()}


def test_colonnes():
    assert set(LIGNES[0]) >= {"forme", "ecriture", "dialecte", "concept"}


def test_valeurs_autorisees():
    for l in LIGNES:
        assert l["forme"] and l["concept"], l
        assert l["ecriture"] in ("arabizi", "arabe", "latin"), l
        assert l["dialecte"] in ("tn", "dz", "ly", "fr", "en", "ar", "de", "tr"), l


def test_pas_de_doublon():
    cles = [(l["forme"].lower(), l["ecriture"], l["dialecte"], l["concept"]) for l in LIGNES]
    assert len(cles) == len(set(cles))


def test_critere_m1_tout_pointe_vers_lot():
    # critère du plan : « 9at3a », « قطعة », « plot » et « terrain » -> Lot
    for forme in ("9at3a", "قطعة", "plot", "terrain"):
        assert "Lot" in concepts_de(forme), forme


def test_huit_langues_presentes():
    assert {l["dialecte"] for l in LIGNES} == {"tn", "dz", "ly", "fr", "en", "ar", "de", "tr"}
