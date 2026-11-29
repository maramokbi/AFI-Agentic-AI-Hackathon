"""Résolveur de lieux commun à toute l'équipe : zones et gouvernorats cités dans un texte.

Tolère les fautes, l'arabizi et le tunisien : « gaseline », « gasserine », « el kasrine » → Kasserine ;
« bizert », « binzart » → Bizerte ; « kef » → Le Kef ; « el kreb » → zone El Krib.

    from donnees.entites import resoudre_lieux
    resoudre_lieux("n7eb 9at3a f gaseline")
    → [{"type": "gouvernorat", "code_zone": None, "gouvernorat": "Kasserine", "nom": "Kasserine",
        "forme_lue": "gaseline", "score": 0.9, "debut": 15, "fin": 23}]

Sources : les zones (dalila.zones) et les 24 gouvernorats (dalila.gouvernorats), noms français et
arabes, plus la table ALIAS des formes tunisiennes et arabizi. Les noms sont lus une fois et gardés
en mémoire. Sans base (tests, base arrêtée), seuls les gouvernorats sont connus, sauf si l'appelant
donne ses zones (paramètre `zones`).

Une zone qui porte le nom d'un gouvernorat (« Gafsa ») est comprise comme le gouvernorat, sauf avec
preference="zone" (quand l'appelant attend une zone : details_zone, lister_lots...).
"""
from __future__ import annotations

import difflib
import re
import unicodedata
from functools import lru_cache
from typing import Iterable, Optional

SEUIL = 0.75
MOTS_MAX = 5                 # un nom de zone compte au plus 5 mots (« Zone Exemple Sfax A »)

# Les 24 gouvernorats (copie de dalila.gouvernorats) : connus même sans base.
GOUVERNORATS = [
    ("Tunis", "تونس"), ("Ariana", "أريانة"), ("Ben Arous", "بن عروس"), ("Manouba", "منوبة"),
    ("Béja", "باجة"), ("Bizerte", "بنزرت"), ("Gabès", "قابس"), ("Gafsa", "قفصة"),
    ("Jendouba", "جندوبة"), ("Kairouan", "القيروان"), ("Kasserine", "القصرين"), ("Kébili", "قبلي"),
    ("Le Kef", "الكاف"), ("Mahdia", "المهدية"), ("Médenine", "مدنين"), ("Monastir", "المنستير"),
    ("Nabeul", "نابل"), ("Sidi Bouzid", "سيدي بوزيد"), ("Siliana", "سليانة"), ("Sfax", "صفاقس"),
    ("Sousse", "سوسة"), ("Tataouine", "تطاوين"), ("Tozeur", "توزر"), ("Zaghouan", "زغوان"),
]

# Formes tunisiennes, arabizi et fautes fréquentes → nom officiel du gouvernorat.
ALIAS = {
    "Tunis": ["tounes", "tounis", "tunes", "tunisi", "تونس العاصمة"],
    "Ariana": ["aryana", "ariena", "l ariana"],
    "Ben Arous": ["ben 3arous", "ben aarous", "benarous", "bin arous"],
    "Manouba": ["mannouba", "manuba", "el manouba"],
    "Béja": ["beja", "beija", "bja"],
    "Bizerte": ["bizert", "bizerta", "binzart", "bnzart", "benzart", "bizzerte"],
    "Gabès": ["gabes", "9abes", "qabes", "gabis", "gabess"],
    "Gafsa": ["9afsa", "qafsa", "gafssa"],
    "Jendouba": ["jandouba", "jendoba", "jandoba"],
    "Kairouan": ["kairaouan", "kerouan", "9irwan", "qairawan", "kairwan", "el kairouan"],
    "Kasserine": ["gasrine", "kasrine", "gasserine", "kasserin", "el kasrine", "el gasrine",
                  "l9asrine", "9asrine", "gaserine", "kassrine"],
    "Kébili": ["kebili", "9bili", "gbili", "qebili"],
    "Le Kef": ["kef", "el kef", "lkef", "l kef", "elkef"],
    "Mahdia": ["mehdia", "mahdiya", "el mahdia"],
    "Médenine": ["medenine", "mednine", "mednin", "madanin"],
    "Monastir": ["mestir", "mounastir", "monestir", "el monastir"],
    "Nabeul": ["nabel", "nabeul", "nabil"],
    "Sidi Bouzid": ["sidi bouzaid", "sidibouzid", "sidi bozid", "sidi bouzid"],
    "Siliana": ["sliana", "silyana"],
    "Sfax": ["sfa9s", "sfaks", "sfakes", "sfaqes", "sfaqs", "sfex", "sfakis",
             "اسفقس", "سفاقس", "صفاقص", "سفاكس", "اسفاقس"],   # orthographes entendues par la dictée (Whisper)
    # Zones : orthographes des cahiers des charges (« CC-Tina-2003.pdf ») et variantes courantes
    "THYNA": ["tina", "thina", "tyna", "thyna", "ثينة", "تينة", "طينه", "ثينه"],
    "Sousse": ["sousa", "soussa", "souse", "susa"],
    "Tataouine": ["tataouin", "tatawin", "tatouine", "tataween"],
    "Tozeur": ["touzer", "tozer", "touzeur"],
    "Zaghouan": ["zaghwan", "zaghuan", "zagouan"],
}

# Mots qui ne sont jamais un lieu à eux seuls.
VIDES = {
    "de", "d", "du", "des", "la", "le", "les", "l", "el", "al", "a", "au", "aux", "en", "et", "ou", "f", "fi",
    "w", "wa", "mel", "men", "in", "of", "the", "and", "zone", "zones", "zi", "industrielle", "industrielles",
    "industriel", "extension", "extention", "ii", "iii", "lot", "lots", "prix", "pour", "dans", "sur", "une",
    "un", "est", "quel", "quels", "quelle", "quelles", "ville", "region", "gouvernorat",
    # noms communs présents dans certains noms de zones (« Ariana Aéroport »)
    "aeroport", "port", "gare", "route", "autoroute", "cite", "nord", "sud", "ouest", "centre",
    "nouvelle", "ancienne", "technopole", "pole", "parc", "site",
    "في", "من", "و", "منطقة", "صناعية",
    # mots arabizi et tunisiens fréquents dans les questions
    "9at3a", "9ta3", "9at3et", "ardh", "ard", "n7eb", "nheb", "n7ebb", "famma", "fama", "chnowa", "chnoua",
    "barcha", "win", "mte3", "bech", "9adech", "9addech", "soum", "wraq", "kifech", "3andi", "tawa",
    "matlouba", "matloub", "matloubin", "wtha2e9", "wara9a", "wra9", "nechri", "nichri", "talbetli",
    "na3touni", "banka", "9ard", "projet", "sardine", "chnoua", "nheb",
    "9rib", "qrib", "9rayeb", "grib",          # « près de » : vu « 9rib mel port » pris pour El Krib
    # le pays n'est pas le gouvernorat de Tunis (audit du 28/11 : « factory in Tunisia » → Tunis).
    # « tounes », « tunus » et « تونس » restent : ils désignent aussi la ville.
    "tunisia", "tunisie", "tunesien", "tunisian", "tunisien", "tunisienne", "tunisiens", "tunisiennes",
}
_TASHKEEL = re.compile("[ً-ْـ]")
_MOT = re.compile(r"\w+", re.UNICODE)
_ARABE = re.compile("[؀-ۿ]")


def plat(texte: str) -> str:
    """Minuscules, sans accents, sans diacritiques arabes ; alif, ta marbouta et ya unifiés."""
    t = unicodedata.normalize("NFKC", str(texte or "")).lower()
    t = _TASHKEEL.sub("", t)
    t = t.translate(str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ة": "ه", "ى": "ي", "’": " ", "'": " "}))
    t = "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")
    return " ".join(re.findall(r"\w+", t))


def phonetique(texte: str) -> str:
    """Clé sonore : article retiré, g/q/9 → k, l → r, lettres doublées réduites, chiffres arabizi."""
    t = plat(texte)
    t = re.sub(r"^(?:el|al|l|ال)\s+", "", t)
    t = re.sub(r"^ال(?=\w{3})", "", t)
    t = t.translate(str.maketrans({"g": "k", "q": "k", "9": "k", "l": "r", "3": "", "2": "", "7": "h", "5": "k"}))
    t = t.replace("ou", "u")
    return re.sub(r"(\w)\1+", r"\1", t)


# ------------------------------------------------------------------- noms connus
def _zones_de_la_base() -> list[tuple[int, str, str, Optional[str], bool]]:
    """(code_zone, nom_fr, nom_ar, gouvernorat, visible) de toutes les zones ; [] sans base."""
    try:
        from donnees.reglages import connexion_lecture

        with connexion_lecture().cursor() as cur:
            cur.execute("SELECT code_zone, nom_fr, nom_ar, gouvernorat, visible_carte FROM dalila.v_zones")
            return [(int(c), f or "", a or "", g, bool(v)) for c, f, a, g, v in cur.fetchall()]
    except Exception:  # noqa: BLE001 - base arrêtée ou absente : gouvernorats seuls
        return []


def _sans_gouvernorat(nom: str, gouvernorat: Optional[str]) -> Optional[str]:
    """« Ras El Morj Monastir » → « ras el morj » : le visiteur ne dit pas toujours le gouvernorat."""
    if not gouvernorat:
        return None
    formes = [plat(gouvernorat)] + [plat(a) for a in ALIAS.get(gouvernorat, [])]
    reste = f" {plat(nom)} "
    for f in sorted(formes, key=len, reverse=True):
        reste = reste.replace(f" {f} ", " ")
    mots = [m for m in reste.split()]
    while mots and mots[0] in VIDES:
        mots.pop(0)
    while mots and (mots[-1] in VIDES or mots[-1].isdigit()):
        mots.pop()
    reste = " ".join(mots)
    if len(reste) < 4 or all(m in VIDES or m.isdigit() for m in mots) or reste == plat(nom):
        return None
    return reste


def _index(zones: Iterable[tuple]) -> list[dict]:
    """Une entrée par forme connue : nom officiel, forme simplifiée, clé sonore, nombre de mots."""
    entrees = []

    def ajouter(forme: str, **lieu) -> None:
        p = plat(forme)
        if len(p) >= 3:
            entrees.append(lieu | {"forme": p, "son": phonetique(p), "mots": len(p.split())})
        if p.startswith("ال") and len(p) >= 5:   # « القصرين » écrit « قصرين »
            entrees.append(lieu | {"forme": p[2:], "son": phonetique(p[2:]), "mots": len(p.split())})

    for nom_fr, nom_ar in GOUVERNORATS:
        lieu = {"type": "gouvernorat", "code_zone": None, "gouvernorat": nom_fr, "nom": nom_fr, "visible": True}
        for forme in [nom_fr, nom_ar] + ALIAS.get(nom_fr, []):
            ajouter(forme, **lieu)
    for z in zones:
        code, nom_fr, nom_ar, gouv, visible = (list(z) + [None, None, True])[:5]
        lieu = {"type": "zone", "code_zone": int(code), "gouvernorat": gouv, "nom": nom_fr,
                "visible": True if visible is None else bool(visible)}
        for forme in (nom_fr, nom_ar, _sans_gouvernorat(nom_fr, gouv), _sans_gouvernorat(nom_ar or "", gouv),
                      *ALIAS.get(nom_fr, [])):   # alias d'une zone (« Tina », « ثينة » pour THYNA)
            if forme:
                ajouter(forme, **lieu)
    return entrees


@lru_cache(maxsize=1)
def _index_base() -> tuple[dict, ...]:
    return tuple(_index(_zones_de_la_base()))


@lru_cache(maxsize=8)
def _index_donne(zones: tuple) -> tuple[dict, ...]:
    return tuple(_index(zones))


def vider_cache() -> None:
    """À appeler après une modification des zones dans la base."""
    _index_base.cache_clear()
    _index_donne.cache_clear()


# ------------------------------------------------------------------- correspondance
def _score(texte: str, son: str, entree: dict) -> float:
    if texte == entree["forme"]:
        return 1.0
    r = difflib.SequenceMatcher(None, texte, entree["forme"])
    plein = r.ratio() if r.real_quick_ratio() >= SEUIL and r.quick_ratio() >= SEUIL else 0.0
    if son == entree["son"]:
        return max(plein, 0.9)
    s = difflib.SequenceMatcher(None, son, entree["son"])
    sonore = 0.95 * s.ratio() if s.real_quick_ratio() >= SEUIL and s.quick_ratio() >= SEUIL else 0.0
    return max(plein, sonore)


def _ressemblant(a: str, b: str) -> bool:
    """Garde-fou des correspondances approchées : même première lettre sonore, longueurs proches
    (vu : « hauteur » pris pour la zone « Mateur »)."""
    return bool(a) and bool(b) and a[0] == b[0] and abs(len(a) - len(b)) <= 3


def resoudre_lieux(texte: str, zones: Optional[Iterable[tuple]] = None,
                   preference: str = "gouvernorat", seuil: float = SEUIL) -> list[dict]:
    """Lieux cités dans le texte, dans l'ordre du texte, sans chevauchement.

    zones : [(code_zone, nom_fr, nom_ar, gouvernorat, visible)] pour remplacer les zones de la base
    (tests, données CSV). preference : « gouvernorat » ou « zone » quand un nom est les deux.
    Chaque lieu : type, code_zone, gouvernorat, nom, forme_lue, score, et debut/fin dans le texte.
    """
    texte = str(texte or "")
    entrees = _index_donne(tuple(tuple(z) for z in zones)) if zones is not None else _index_base()
    mots = [(m.start(), m.end(), plat(m.group())) for m in _MOT.finditer(texte)]
    mots = [(d, f, p) for d, f, p in mots if p]
    candidats = []
    for i in range(len(mots)):
        for n in range(1, MOTS_MAX + 1):
            groupe = mots[i:i + n]
            if len(groupe) < n:
                break
            formes = [p for _, _, p in groupe]
            if all(f in VIDES or f.isdigit() for f in formes):
                continue
            # un groupe qui commence ou finit par un mot vide (« extension », « de ») n'est
            # retenu que s'il est exactement un nom connu (« El Kef Extension »)
            exact_seulement = (formes[-1] in VIDES or any(f.isdigit() for f in formes)
                               or (formes[0] in VIDES and formes[0] not in ("el", "al", "le", "l")))
            t = " ".join(formes)
            if _ARABE.search(t):
                # Lettres arabes : forme exacte seulement (vu : « المطلوبة » pris pour la zone
                # Metouia, « المناطق » pour Mornaguia), avec ou sans و / ف / ب / ل / ك collé.
                variantes = {t} | ({t[1:]} if t[0] in "وفبلك" and len(t) >= 4 else set())
                for e in entrees:
                    if e["forme"] in variantes:
                        candidats.append((1.0, n, e, groupe[0][0], groupe[-1][1]))
                continue
            son = phonetique(t)
            for e in entrees:
                if abs(e["mots"] - n) > 1:
                    continue
                s = _score(t, son, e)
                if s < 1.0 and (exact_seulement or len(t) < 4 or not _ressemblant(son, e["son"])):
                    continue          # « kasserine 3000 » n'est pas la zone « Kasserine 3 »
                if s < 1.0 and n == 1 and son != e["son"] and (
                        len(t) < 5 or abs(len(t) - len(e["forme"])) > 2
                        or difflib.SequenceMatcher(None, t, e["forme"]).ratio() < 0.85):
                    continue          # un mot isolé : presque identique (vu : « Meine » → Médenine)
                if s >= seuil:
                    candidats.append((s, n, e, groupe[0][0], groupe[-1][1]))

    def rang(c):
        s, n, e, _, _ = c
        prefere = e["type"] == preference
        return (round(s, 3), n, prefere, e["visible"])

    choisis, pris = [], set()
    for s, n, e, debut, fin in sorted(candidats, key=rang, reverse=True):
        positions = set(range(debut, fin))
        if positions & pris:
            continue
        # même nom pour une zone et un gouvernorat : la préférence l'emporte
        doublon = next((c for c in choisis if c["debut"] == debut and c["fin"] == fin), None)
        if doublon:
            continue
        pris |= positions
        choisis.append({"type": e["type"], "code_zone": e["code_zone"], "gouvernorat": e["gouvernorat"],
                        "nom": e["nom"], "forme_lue": texte[debut:fin], "score": round(s, 3),
                        "debut": debut, "fin": fin})
    return sorted(choisis, key=lambda c: c["debut"])


def corriger_lieux(texte: str, lieux: Optional[list[dict]] = None) -> str:
    """Le texte avec chaque lieu reconnu écrit sous son nom officiel : « zones à gaseline » → « zones à Kasserine »."""
    lieux = resoudre_lieux(texte) if lieux is None else lieux
    for l in sorted(lieux, key=lambda x: x["debut"], reverse=True):
        if texte[l["debut"]:l["fin"]] == l["forme_lue"]:
            texte = texte[:l["debut"]] + l["nom"] + texte[l["fin"]:]
    return texte
