import csv
from pathlib import Path

from langue.arabizi import arabizi_vers_arabe as conv


def test_mots_simples():
    assert conv("3andi") == "عندي"
    assert conv("n7eb") == "نحب"
    assert conv("barcha") == "برشة"


def test_mots_proteges():
    # les mots européens et les lieux en orthographe standard restent intacts
    assert conv("n7eb terrain f Sfax") == "نحب terrain ف Sfax"


def test_unites_et_nombres():
    assert "3000 m2" in conv("n7eb 3000 m2 f Sfax")


def test_exception():
    assert conv("9at3a") == "قطعة"


def test_phrase_sans_chiffres():
    assert conv("nheb nechri ardh fi") == "نحب نشري أرض في"


def test_lieu_en_arabizi_converti():
    assert conv("nheb nechri ardh fi 3in drahem") == "نحب نشري أرض في عين دراهم"
    assert conv("n7eb 9at3a f sfa9s") == "نحب قطعة ف صفاقس"


def test_documents():
    assert conv("chnowa el wtha2e9 el matlouba") == "شنوة el وثائق el مطلوبة"


def test_men_mel():
    assert conv("9rib men mina") == "قريب من ميناء"
    assert conv("9rib mel mina") == "قريب من ميناء"


def test_phrase_melangee():
    assert conv("3ejbetni soussa nheb nestathmer feha") == "عجبتني سوسة نحب نستثمر فيها"
    assert conv("عجبتني سوسة نحب nestathmer feha") == "عجبتني سوسة نحب نستثمر فيها"


def test_le_francais_ne_change_pas():
    assert conv("le prix du lot ou le terrain") == "le prix du lot ou le terrain"


def test_dictionnaire_valide():
    chemin = Path(__file__).parent.parent / "langue" / "dictionnaire_arabizi.csv"
    lignes = list(csv.DictReader(open(chemin, encoding="utf-8-sig")))
    formes = [l["forme"].lower() for l in lignes]
    assert "forme" not in formes, "ligne d'en-tête en double dans le CSV"
    assert len(formes) == len(set(formes)), "forme en double dans le dictionnaire"
    assert all(l["arabe"] and l["type"] in ("mot", "lieu", "expression") for l in lignes)
