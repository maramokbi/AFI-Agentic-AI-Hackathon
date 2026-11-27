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


# Glossaire tunisien → français (lettres arabes et arabizi), propre au domaine des marchés. Il est ajouté en note au
# message envoyé au modèle : un modèle généraliste de 7 milliards de paramètres comprend mal le dialecte seul.
GLOSSAIRE_TN = {
    # lettres arabes
    "شكون": "qui", "شنوة": "quoi / quel", "شنوا": "quoi / quel", "قداش": "combien", "وقتاش": "quand", "كيفاش": "comment",
    "علاش": "pourquoi", "وين": "où", "يحل": "ouvre", "حل": "ouvrir", "حلينا": "nous avons ouvert", "يقيم": "évalue",
    "يقيمها": "les évalue", "نحب": "je veux", "عندي": "j'ai", "متاع": "de", "متع": "de", "الصفقة": "le marché",
    "العروض": "les offres", "اليوم": "aujourd'hui", "غدوة": "demain", "البارح": "hier", "سجل": "enregistre",
    "سجلها": "enregistre-la", "قيد": "enregistre", "قيدها": "enregistre-la", "باش": "pour / afin de", "فما": "il y a",
    "الآجال": "les délais", "نهار": "jours", "جاتنا": "nous avons reçu", "وصلنا": "nous avons reçu",
    "التقرير": "le rapport", "مضينا": "nous avons signé", "اللجنة": "la commission",
    # arabizi
    "chkoun": "qui", "chnowa": "quoi", "chnoua": "quoi", "9addech": "combien", "qaddech": "combien", "wa9tech": "quand",
    "kifech": "comment", "3lech": "pourquoi", "win": "où", "y7el": "ouvre", "7allina": "nous avons ouvert",
    "7alina": "nous avons ouvert", "7el": "ouvrir", "el 3oroudh": "les offres", "3oroudh": "offres", "3roudh": "offres",
    "mta3": "de", "mte3": "de", "lyoum": "aujourd'hui", "ghodwa": "demain", "lbere7": "hier", "9ayed": "enregistre",
    "9ayedha": "enregistre-la", "sajjel": "enregistre", "sajjelha": "enregistre-la", "nheb": "je veux",
    "n7eb": "je veux", "3andi": "j'ai", "bech": "pour", "famma": "il y a", "safka": "marché", "sfa9a": "marché",
    "lajna": "commission", "lajnet": "commission de", "el mora9ba": "le contrôle", "mora9ba": "contrôle",
    "ta9yim": "évaluation", "ra2y": "avis", "ra2yha": "son avis", "nhar": "jour(s)", "jetna": "nous avons reçu",
    "wsolna": "nous avons reçu", "taqrir": "rapport", "ta9rir": "rapport", "mdhina": "nous avons signé",
    "el ijra2at el mobassta": "la procédure simplifiée", "mobassta": "simplifiée", "achghal": "travaux",
}


def glose(message: str) -> str | None:
    """Traduction mot à mot des termes tunisiens reconnus ; None si aucun."""
    m = normaliser_arabe((message or "").lower())
    trouves = []
    for mot, sens in GLOSSAIRE_TN.items():
        cle = normaliser_arabe(mot)
        if re.search(rf"(?<![\w]){re.escape(cle)}(?![\w])", m) and (mot, sens) not in trouves:
            trouves.append((mot, sens))
    return " ; ".join(f"{a} = {b}" for a, b in trouves) or None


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
