"""Questions de suite cliquables : 2 ou 3 boutons [[CHOIX:…]] après chaque réponse.

Écrites par le code (pas par le modèle) d'après la réponse : zone citée, gouvernorat de la question, type de
question. Chaque suite est une question que Dalila sait traiter (lots d'une zone, règles de construction,
comparaison de gouvernorats, documents à fournir, procédure). La page affiche déjà les [[CHOIX:…]].
"""
from __future__ import annotations

import re
import unicodedata

MAX_SUITES = 3

GOUVERNORATS = ["Ariana", "Béja", "Ben Arous", "Bizerte", "Gabès", "Gafsa", "Jendouba", "Kairouan", "Kasserine",
                "Kébili", "Le Kef", "Mahdia", "Manouba", "Médenine", "Monastir", "Nabeul", "Sfax", "Sidi Bouzid",
                "Siliana", "Sousse", "Tataouine", "Tozeur", "Tunis", "Zaghouan"]

T = {
    "fr": {"lots": "Voir les lots disponibles à {z}", "regles": "Règles de construction à {z}", "prix": "Prix du m² à {z}",
           "comparer": "Comparer {a} et {b}", "documents": "Documents à fournir pour acheter un lot",
           "procedure": "Comment se déroule l'acquisition d'un lot ?", "zones": "Zones industrielles à {g}",
           "encheres": "Comment se déroule une vente aux enchères ?"},
    "en": {"lots": "See available lots in {z}", "regles": "Building rules (height, COS) in {z}", "prix": "Price per m² in {z}",
           "comparer": "Compare {a} and {b}", "documents": "Documents required to buy a plot",
           "procedure": "How does buying a plot work?", "zones": "Industrial zones in {g}",
           "encheres": "How does an auction of lots work?"},
    "ar": {"lots": None, "regles": "شروط البناء في منطقة {z}", "prix": "سعر المتر المربع في {z}",
           "comparer": "مقارنة بين {a} و{b}", "documents": "الوثائق المطلوبة لشراء قطعة أرض صناعية",
           "procedure": "كيف تتم عملية اقتناء قطعة أرض صناعية ؟", "zones": "المناطق الصناعية في {g}",
           "encheres": "كيف تتم البتة العمومية للقطع ؟"},
}
T["tn"] = T["ar"]   # tunisien : boutons en lettres arabes, comme les réponses
# Noms arabes des gouvernorats (une comparaison en arabe avec des noms latins est mal rédigée : « سfax »)
GOUV_AR = {"Ariana": "أريانة", "Béja": "باجة", "Ben Arous": "بن عروس", "Bizerte": "بنزرت", "Gabès": "قابس", "Gafsa": "قفصة",
           "Jendouba": "جندوبة", "Kairouan": "القيروان", "Kasserine": "القصرين", "Kébili": "قبلي", "Le Kef": "الكاف",
           "Mahdia": "المهدية", "Manouba": "منوبة", "Médenine": "مدنين", "Monastir": "المنستير", "Nabeul": "نابل",
           "Sfax": "صفاقس", "Sidi Bouzid": "سيدي بوزيد", "Siliana": "سليانة", "Sousse": "سوسة", "Tataouine": "تطاوين",
           "Tozeur": "توزر", "Tunis": "تونس", "Zaghouan": "زغوان"}


def _plat(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


def _gouvernorat(texte: str) -> str | None:
    p = _plat(texte or "")
    for g in GOUVERNORATS:
        if re.search(r"(?<![a-z])" + re.escape(_plat(g)) + r"(?![a-z])", p):
            return g
    return None


def suites(question: str, message: str, lang: str, outils: list | None = None) -> list[str]:
    t = T.get(lang) or T["fr"]
    outils = set(outils or [])
    zones = re.findall(r"\[\[ZONE:\d+:([^\]]+)\]\]", message or "")
    zone = zones[0].strip() if zones else None
    g = _gouvernorat(question) or _gouvernorat(message)
    q = _plat(question or "")
    out: list[str] = []
    if zone:
        if t["lots"] and "lister_lots" not in outils and not re.search(r"\blots?\b|9at3|قطع", q):
            out.append(t["lots"].format(z=zone))
        if "regles_zone" not in outils:
            out.append(t["regles"].format(z=zone))
    if g:
        autre = "Sousse" if g != "Sousse" else "Sfax"
        nom = (lambda x: GOUV_AR.get(x, x)) if lang in ("ar", "tn") else (lambda x: x)
        if "comparer_zones" not in outils and not re.search(r"compar|nkaren|قارن|مقارنة", q):
            out.append(t["comparer"].format(a=nom(g), b=nom(autre)))
        if not zone:
            out.append(t["zones"].format(g=nom(g)))
    if "regles_zone" in outils and zone is None and len(out) < 2:
        out.append(t["documents"])
    if not re.search(r"document|wra9|وثائق|papier", q):
        out.append(t["documents"])
    if not re.search(r"enchere|auction|بتة|مزاد", q):
        out.append(t["encheres"] if "enchere" in _plat(message or "") else t["procedure"])
    vus, res = set(), []
    for s in out:
        if s not in vus and _plat(s) != q:
            vus.add(s)
            res.append(s)
    return res[:MAX_SUITES]


def ajouter_suites(question: str, message: str, lang: str, outils: list | None = None, source: str | None = None) -> str:
    """Ajoute les questions de suite à la réponse (sans doublon avec les choix déjà proposés)."""
    if source == "regle" and len(message or "") < 140:   # salutation, message fixe court : pas de suites
        return message
    deja = {c.strip() for c in re.findall(r"\[\[CHOIX:([^\]]+)\]\]", message or "")}
    nouvelles = [s for s in suites(question, message, lang, outils) if s not in deja]
    if not nouvelles:
        return message
    return message.rstrip() + "\n" + " ".join(f"[[CHOIX:{s}]]" for s in nouvelles)
