"""Glossaire du domaine AFI : tunisien (lettres arabes et arabizi), arabe et anglais → mots français des documents.

La recherche plein texte de PostgreSQL ne connaît que le français (index « french ») : « nejjem nbi3 el terrain »
ne trouve aucun mot. Le glossaire ajoute à la recherche par mots-clés les mots français correspondants
(« vendre », « cession ») ; la recherche par vecteurs (bge-m3, multilingue) n'en a pas besoin.

Idée reprise de RAFIK (branche origin/RAFIK, textnorm.GLOSSAIRE_TN), adaptée au vocabulaire des terrains
industriels. Les formes arabizi suivent les graphies courantes (3 = ع, 7 = ح, 9 = ق, 5 = خ) ; une forme
est reconnue comme mot entier, avec ou sans l'article (« el », « ال »).
"""
from __future__ import annotations

import re
import unicodedata

GLOSSAIRE: dict[str, str] = {
    # --- terrain, lot, zone
    "9at3a": "lot terrain", "9ta3": "lots", "ardh": "terrain", "ard": "terrain", "mant9a": "zone", "zona": "zone",
    "قطعة": "lot terrain", "قطع": "lots", "أرض": "terrain", "ارض": "terrain", "أراضي": "terrains", "مقسم": "lot",
    "مقاسم": "lots", "منطقة": "zone", "المنطقة": "zone", "plot": "lot", "plots": "lots", "land": "terrain",
    "factory": "usine", "usine": "usine", "ma3mel": "usine", "معمل": "usine", "مصنع": "usine",
    # --- acheter, vendre, louer, diviser
    "nechri": "acheter acquisition", "nichri": "acheter acquisition", "نشري": "acheter acquisition",
    "شراء": "achat acquisition", "اقتناء": "acquisition", "buy": "acheter acquisition", "purchase": "acquisition",
    "nbi3": "vendre cession revente", "نبيع": "vendre cession revente", "بيع": "vente cession", "sell": "vendre cession",
    "resell": "revente cession", "nkari": "louer location", "nkri": "louer location", "كراء": "location",
    "rent": "location", "nfarra9": "diviser morcellement", "نقسم": "diviser morcellement", "تقسيم": "morcellement",
    "split": "morcellement division", "divide": "morcellement division", "subdivide": "morcellement",
    # --- construire, hauteur, étages, mur, retrait
    "nbni": "construire construction", "bni": "construction", "نبني": "construire construction",
    "البناء": "construction", "بناء": "construction", "build": "construire construction",
    "building": "construction bâtiment", "tabe9": "étage hauteur", "twabe9": "étages hauteur", "طابق": "étage hauteur",
    "طوابق": "étages hauteur", "storey": "étage hauteur", "floors": "étages hauteur", "high": "hauteur",
    "height": "hauteur", "علو": "hauteur", "ارتفاع": "hauteur", "7it": "mur clôture", "حيط": "mur clôture",
    "سور": "clôture", "fence": "clôture", "wall": "mur clôture", "b3id": "retrait distance", "بعيدة": "retrait distance",
    "parking": "stationnement", "شجر": "plantation espaces verts", "trees": "plantation espaces verts",
    # --- délais, obligations, droits
    "9addech": "combien délai", "قداش": "combien délai", "wa9tech": "quand délai", "وقتاش": "quand délai",
    "nestanna": "délai", "mouhla": "délai", "مهلة": "délai", "أجل": "délai", "آجال": "délais",
    "deadline": "délai", "nejjem": "autorisé possible", "najjem": "autorisé possible", "نجم": "autorisé possible",
    "allowed": "autorisé", "mamnou3": "interdit", "ممنوع": "interdit", "forbidden": "interdit",
    "lezem": "obligation obligatoire", "lazem": "obligation obligatoire", "لازم": "obligation obligatoire",
    "must": "obligation", "obligations": "obligations",
    # --- papiers, services, argent
    "wra9": "documents pièces", "wara9a": "document attestation", "أوراق": "documents pièces",
    "الأوراق": "documents pièces", "وثائق": "documents", "ورقة": "document attestation", "papers": "documents",
    "banka": "banque", "بانكة": "banque", "بنك": "banque", "كريدي": "crédit prêt", "credit": "crédit prêt",
    "9ardh": "prêt", "9ard": "prêt", "قرض": "prêt", "loan": "prêt", "rahn": "hypothèque", "رهن": "hypothèque",
    "mortgage": "hypothèque", "mazad": "enchères", "مزاد": "enchères", "auction": "enchères",
    "soum": "prix", "سوم": "prix", "السوم": "prix", "price": "prix", "flous": "prix montant",
    "avantages": "avantages incitations", "incentives": "incitations avantages", "حوافز": "incitations avantages",
    "امتيازات": "avantages", "منح": "primes subventions",
    # --- commodités
    "mina": "port", "ميناء": "port", "matar": "aéroport", "مطار": "aéroport", "airport": "aéroport",
    "ka7raba": "électricité", "كهرباء": "électricité", "electricity": "électricité", "ma": "eau", "ماء": "eau",
    "water": "eau", "gaz": "gaz", "غاز": "gaz", "tri9": "route", "طريق": "route", "road": "route",
    "zbel": "déchets", "فضلات": "déchets", "waste": "déchets rejets",
    # --- français courant → vocabulaire des cahiers des charges (« diviser mon terrain » = morcellement)
    "diviser": "morcellement division", "divise": "morcellement division", "subdiviser": "morcellement",
    "partager": "morcellement", "découper": "morcellement", "parcelles": "morcellement lots",
    "revendre": "cession revente", "céder": "cession", "mur": "clôture", "muret": "clôture",
    "entoure": "clôture", "planter": "plantation espaces verts", "arbres": "plantation espaces verts",
    "panneau": "enseigne publicité", "pancarte": "enseigne publicité", "évacuer": "rejet évacuation assainissement",
    "égout": "assainissement", "respecte": "déchéance résolution obligations", "sanction": "déchéance résolution",
    "garer": "stationnement", "voitures": "stationnement", "étages": "hauteur niveaux",
}

_TASHKEEL = re.compile("[ً-ْـ]")


def _cle(mot: str) -> str:
    t = unicodedata.normalize("NFKC", mot).lower()
    t = _TASHKEEL.sub("", t).translate(str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي"}))
    return t


_INDEX = {_cle(k): v for k, v in GLOSSAIRE.items()}


def termes_francais(texte: str) -> list[str]:
    """Mots français correspondant aux mots tunisiens, arabes ou anglais du texte (sans doublon)."""
    ajouts: list[str] = []
    for mot in re.findall(r"\w+", texte or ""):
        cle = _cle(mot)
        variantes = [cle, re.sub(r"^(el|al|l)(?=\w{3})", "", cle), re.sub(r"^ال(?=\w{2})", "", cle),
                     re.sub(r"^[وبل]ال?(?=\w{3})", "", cle)]
        sens = next((_INDEX[v] for v in variantes if v in _INDEX), None)
        if sens:
            ajouts += [m for m in sens.split() if m not in ajouts]
    return ajouts


def enrichir(texte: str) -> str:
    """Le texte suivi des mots français du glossaire (pour la recherche par mots-clés seulement)."""
    ajouts = termes_francais(texte)
    return texte + (" " + " ".join(ajouts) if ajouts else "")
