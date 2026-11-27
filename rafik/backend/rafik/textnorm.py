"""Normalisation du texte arabe / français et détection de la langue du message (fr, ar, tn)."""
from __future__ import annotations

import re
import unicodedata

_DIACRITIQUES = re.compile(r"[ؐ-ًؚ-ٰٟۖ-ۭـ]")  # harakat + tatweel
_ALEFS = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي"})
_CHIFFRES_AR = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
_ARABE = re.compile(r"[؀-ۿ]")
_LATIN = re.compile(r"[A-Za-zÀ-ÿ]")


def normaliser_arabe(t: str) -> str:
    t = _DIACRITIQUES.sub("", t)
    t = t.translate(_ALEFS).translate(_CHIFFRES_AR)
    return t


def normaliser(t: str) -> str:
    """Forme utilisée pour l'index plein texte : arabe sans voyelles ni variantes de alef, espaces simplifiés."""
    t = unicodedata.normalize("NFC", t or "")
    t = normaliser_arabe(t)
    return re.sub(r"\s+", " ", t).strip()


# Mots fréquents du tunisien (écrit en lettres arabes ou en arabizi) : servent seulement à reconnaître la langue.
_TN_ARABIZI = {
    "chnowa", "chnoua", "chnia", "chniya", "nheb", "n7eb", "n7ebb", "3andi", "3andna", "mta3", "mte3", "mta3na",
    "kifech", "kifeh", "9addech", "9adech", "qaddech", "wa9tech", "waqtech", "barcha", "behi", "lyoum", "ghodwa",
    "famma", "fama", "mouch", "mich", "mech", "3lech", "aleh", "chkoun", "chkon", "win", "bech", "bich", "taw",
    "zeda", "7atta", "ya3ni", "ena", "enti", "howa", "7allina", "7alina", "3oroudh", "3roudh", "safka", "sfa9a",
    "sefka", "9at3a", "nejjem", "najjem", "tnajjem", "lezem", "lazem", "lazmin", "chkoune", "elli", "illi",
}
_TN_ARABE = {
    "شنوة", "شنوا", "شنية", "نحب", "عندي", "عندنا", "متاع", "متع", "كيفاش", "قداش", "وقتاش", "برشا", "باهي",
    "اليوم", "فما", "موش", "مش", "علاش", "شكون", "وين", "باش", "توا", "زادة", "يعني", "انا", "هو", "حلينا",
    "نجم", "تنجم", "لازم", "لازمني", "الي", "اللي", "هاذي", "هاذا", "ياخي", "بالله", "صفقة", "خلص",
}


def detecter_langue(message: str) -> str:
    """Renvoie 'fr', 'ar' (arabe standard) ou 'tn' (tunisien, en lettres arabes ou en arabizi)."""
    m = (message or "").strip()
    if not m:
        return "fr"
    mots = re.findall(r"[\w']+", m.lower())
    nb_arabe = len(_ARABE.findall(m))
    nb_latin = len(_LATIN.findall(m))
    if nb_arabe > nb_latin:
        norm = {normaliser_arabe(w) for w in mots}
        tn = {normaliser_arabe(w) for w in _TN_ARABE}
        return "tn" if len(norm & tn) >= 1 else "ar"
    # Arabizi : chiffres collés aux lettres (3, 7, 9, 5) ou mots tunisiens connus
    arabizi = sum(1 for w in mots if re.search(r"[a-z][3579]|[3579][a-z]", w))
    connus = sum(1 for w in mots if w in _TN_ARABIZI)
    if connus >= 1 or arabizi >= 2:
        return "tn"
    return "fr"


def ecriture_arabizi(message: str) -> bool:
    return detecter_langue(message) == "tn" and len(_ARABE.findall(message)) == 0
