"""Plan prévisionnel annuel des marchés de l'AFI (« المخطط التقديري السنوي لإبرام الصفقات العمومية »).

Deux feuilles : les appels d'offres (طلبات العروض) et les consultations hors marché (الإستشارات). Chaque ligne donne
l'objet, le coût estimé (en milliers de dinars), le délai d'exécution, le mode, la procédure, le financement et le
calendrier prévisionnel par étape (mois et année, en arabe).

Le rapprochement avec le tableau de suivi (quelle ligne du plan a été lancée, sous quelle référence) se fait sur les
mots de l'objet : il est indicatif et toujours présenté comme « à vérifier ».
"""
from __future__ import annotations

import re
from typing import Any

from ..textnorm import normaliser_arabe
from .tableaux import cle_titre

MOIS_AR = {"جانفي": 1, "جانفى": 1, "فيفري": 2, "فيفرى": 2, "مارس": 3, "أفريل": 4, "افريل": 4, "ماي": 5, "جوان": 6,
           "جويلية": 7, "أوت": 8, "اوت": 8, "سبتمبر": 9, "أكتوبر": 10, "اكتوبر": 10, "نوفمبر": 11, "ديسمبر": 12}
MOIS_FR = ["", "janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]

# étapes du calendrier prévisionnel : clé, mots du titre, libellé français
ETAPES = [
    ("cahier_charges", "اعدادكراس", "Préparation du cahier des charges"),
    ("annonce", "للاعلان", "Annonce de la consultation"),
    ("ouverture", "لفتحالعروض", "Ouverture des offres"),
    ("saisine_commission", "لتعهدلجنة", "Saisine de la commission des achats"),
    ("transmission", "للاحالة", "Transmission (commission des marchés / PDG)"),
    ("avis", "لاجابة", "Avis de la commission des marchés"),
    ("avis", "راي", "Avis du PDG"),
    ("publication_resultats", "لنشرالنتائج", "Publication des résultats"),
    ("notification", "لتبليغ", "Notification du marché"),
    ("demarrage", "لبداية", "Démarrage de l'exécution"),
]
CHAMPS = {  # champ → mots du titre de colonne
    "numero": ["رقم"], "objet": ["الموضوع"], "cout_kdt": ["الكلفة"], "delai_j": ["آجال", "اجال"],
    "mode": ["طريقة"], "procedure": ["الإجراءات", "الاجراءات"], "financement": ["التمويل"],
}


def mois(v: Any) -> tuple[int, int] | None:
    """« أفريل  2026 » → (2026, 4)."""
    if not v:
        return None
    s = re.sub(r"\s+", " ", str(v)).strip()
    an = re.search(r"(20\d{2})", s)
    for nom, n in MOIS_AR.items():
        if nom in s and an:
            return int(an.group(1)), n
    return None


def _nombre(v: Any) -> float | None:
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v)
    if isinstance(v, str):
        try:
            return float(v.replace(" ", "").replace(",", "."))
        except ValueError:
            return None
    return None


def _colonnes(feuille: dict) -> tuple[dict[str, str], list[tuple[str, str, str]]]:
    champs: dict[str, str] = {}
    etapes: list[tuple[str, str, str]] = []
    for c in feuille["colonnes"]:
        t = normaliser_arabe(cle_titre(c["titre"]))
        groupe = normaliser_arabe(cle_titre(c.get("groupe") or ""))
        if "التاريخ" in groupe:
            for cle, mot, lib in ETAPES:
                if normaliser_arabe(mot) in t:
                    etapes.append((cle, c["cle"], lib))
                    break
            continue
        for champ, mots in CHAMPS.items():
            if champ not in champs and any(normaliser_arabe(cle_titre(m)) in t for m in mots):
                champs[champ] = c["cle"]
                break
    return champs, etapes


def lignes(structure: dict, grilles: dict[str, dict[int, dict]]) -> list[dict]:
    """Lignes du plan, avec les champs utiles et le calendrier prévisionnel (année, mois) par étape."""
    out = []
    for f in structure["feuilles"]:
        champs, etapes = _colonnes(f)
        for r, v in sorted(grilles.get(f["code"], {}).items()):
            g = lambda ch: v.get(champs[ch]) if ch in champs else None  # noqa: E731
            cal = []
            for cle, lettre, lib in etapes:
                m = mois(v.get(lettre))
                cal.append({"etape": cle, "libelle": lib, "brut": v.get(lettre),
                            "annee": m[0] if m else None, "mois": m[1] if m else None})
            cout = _nombre(g("cout_kdt"))
            out.append({
                "feuille": f["code"], "ligne": r, "numero": g("numero"), "objet": (str(g("objet") or "")).strip(),
                "cout_kdt": cout, "cout_dt": cout * 1000 if cout is not None else None,
                "delai_j": _nombre(g("delai_j")), "mode": g("mode"), "procedure": g("procedure"),
                "financement": g("financement"), "calendrier": cal,
                "ouverture_prevue": next(({"annee": c["annee"], "mois": c["mois"]} for c in cal
                                          if c["etape"] == "ouverture" and c["annee"]), None),
            })
    return out


# --------------------------------------------------------------------------- rapprochement avec le suivi
_VIDES = {"من", "في", "و", "ال", "ب", "ل", "على", "الى", "عن", "ولايه", "بعنوان", "لفايده", "سنه", "لسنه", "للمره",
          "الاولي", "الثانيه", "الثالثه", "الرابعه"}
# mots du métier présents dans presque tous les intitulés : ils disent le type de commande, pas laquelle
_GENERIQUES = {"اشغال", "تهييه", "منطقه", "صناعيه", "مهمه", "اداره", "تنسيق", "مراقبه", "دراسه", "اقتناء", "انجاز",
               "تكمله", "شبكه", "تركيز", "لفايده", "وكاله", "مناطق", "قسط", "توسعه"}


def _mots(t: str) -> list[str]:
    t = normaliser_arabe(re.sub(r"[^\w\s]", " ", t or ""))
    out = []
    for m in t.split():
        m = m[2:] if m.startswith("ال") and len(m) > 4 else m
        m = m.lstrip("0") or m if m.isdigit() else m
        if m not in _VIDES and len(m) > 1 or m.isdigit():
            out.append(m)
    return out


def rapprocher(plan: list[dict], marches: list[dict], seuil: float = 0.75) -> None:
    """Ajoute à chaque ligne du plan `rapprochement` : la consultation du suivi lancée pour cette ligne.

    Indicatif, à vérifier. Une correspondance exige le même type de commande (premier mot : أشغال, مهمة, دراسة…) et
    au moins 75 % des mots distinctifs de la ligne du plan (lieux, numéros, objets précis) dans l'intitulé du suivi.
    Chaque consultation n'est rapprochée que d'une ligne du plan (la plus proche).
    """
    cand = []
    for m in marches:
        if m.get("simule"):
            continue
        mm = _mots(m.get("objet_ar") or "")
        cand.append((m, mm[:1], set(mm) - _GENERIQUES))
    paires = []
    for i, p in enumerate(plan):
        p["rapprochement"] = None
        mp = _mots(p["objet"])
        dist = set(mp) - _GENERIQUES
        if not mp or not dist:
            continue
        for m, premier, dm in cand:
            if premier != mp[:1]:
                continue
            s = len(dist & dm) / len(dist)
            if s >= seuil:
                paires.append((s, -abs(len(dm) - len(dist)), i, m["reference"]))
    pris_p, pris_m = set(), set()
    for s, _, i, ref in sorted(paires, reverse=True):
        if i in pris_p or ref in pris_m:
            continue
        pris_p.add(i)
        pris_m.add(ref)
        plan[i]["rapprochement"] = {"reference": ref, "score": round(s, 2)}
