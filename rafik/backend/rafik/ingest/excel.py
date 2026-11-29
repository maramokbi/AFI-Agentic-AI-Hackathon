"""Import du tableau de suivi des marchés de l'AFI (« جدول متابعة إعداد وإعلان وإبرام طلبات العروض »).

Le fichier est lu sur place (dossier Input) ou importé par l'Admin des données (copie dans le dossier privé
data/prive/, jamais dans le dépôt). Chaque date du tableau devient un événement
daté ; les colonnes calculées par Excel (statuts en arabe, « jours restants ») ne sont pas reprises : Rafik
recalcule tout à partir des dates. Les valeurs calculées incohérentes sont gardées dans `donnees_excel` pour le
contrôle qualité.
"""
from __future__ import annotations

import datetime as dt
import re
from decimal import Decimal, InvalidOperation

from ..config import reglages

PREMIERE_LIGNE = 8

PROCEDURES = {"عادية": "ordinaire", "وفق الإجراءات المبسطة": "simplifiee", "إطارية": "cadre"}
ORDINAUX = {"الأول": 1, "الاول": 1, "الثاني": 2, "اثاني": 2, "الثالث": 3, "الرابع": 4, "الخامس": 5}
RELANCES = {"الثانية": 2, "الثالثة": 3, "الرابعة": 4, "الخامسة": 5}
INFRUCTUEUX = "غير مثمر"


def _date(v) -> tuple[dt.date | None, str | None]:
    if isinstance(v, dt.datetime):
        return v.date(), (v.strftime("%H:%M") if (v.hour or v.minute) else None)
    if isinstance(v, dt.date):
        return v, None
    if isinstance(v, str):
        m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})(?:\s+(\d{1,2}):(\d{2}))?", v)
        if m:
            d = dt.date(int(m[3]), int(m[2]), int(m[1]))
            return d, (f"{int(m[4]):02d}:{m[5]}" if m[4] else None)
    return None, None


def _montant(v) -> Decimal | None:
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return Decimal(str(v))
    s = str(v).strip().replace(" ", "")
    if not s or INFRUCTUEUX in s:
        return None
    try:
        return Decimal(s.replace(",", "."))
    except InvalidOperation:
        return None


def nature_depuis_objet(objet: str | None) -> str:
    """Nature de la commande déduite de l'intitulé arabe (à confirmer par le service des marchés)."""
    o = (objet or "").strip()
    # une mission de « direction, coordination et contrôle des travaux » est une étude, pas des travaux
    if o.startswith(("مهمة", "دراسة")) or "دراسة" in o[:30]:
        return "etudes"
    if "أشغال" in o:
        return "travaux"
    if "اعلامية" in o or "إعلامية" in o or "منظومات" in o:
        return "fournitures_info"
    if "مهمة" in o:
        return "etudes"
    if "اقتناء" in o or "إقتناء" in o:
        return "fournitures_autres"
    return "services_autres"  # formation, assurance…


def _reference(cellule: str) -> tuple[str, int | None]:
    """« القسط 2 04/2026 » → ('04/2026', 2) ; « 11/2026 القسط الأول » → ('11/2026', 1)."""
    s = str(cellule).strip()
    m = re.search(r"(\d{2}/\d{4})", s)
    ref = m.group(1) if m else s
    lot = None
    if "القسط" in s:
        n = re.search(r"القسط\s*(\d+)", s)
        if n:
            lot = int(n.group(1))
        else:
            for mot, k in ORDINAUX.items():
                if mot in s:
                    lot = k
    return ref, lot


def _entier(v) -> int | None:
    if isinstance(v, bool):
        return None
    if isinstance(v, int):
        return v
    if isinstance(v, float) and v.is_integer():
        return int(v)
    if isinstance(v, str) and re.fullmatch(r"\d{1,6}", v.strip()):
        return int(v.strip())
    return None


def lire(chemin=None) -> list[dict]:
    """Lit le classeur d'origine (chemin de la configuration par défaut)."""
    from pathlib import Path
    from .tableaux import lire_xlsx
    _, grilles = lire_xlsx("suivi", Path(chemin or reglages().excel_marches).read_bytes())
    return lire_grille(grilles["suivi"])


def lire_grille(grille: dict[int, dict]) -> list[dict]:
    """Grille {ligne: {colonne: valeur}} du tableau de suivi → marchés, lots et étapes datées.

    Une ligne sans « Référence AO/CS » (consultation inscrite mais pas encore lancée) n'est pas un marché : elle
    reste visible dans la vue « Tableau de suivi AFI » et dans le plan prévisionnel.
    """
    g = lambda r, c: grille.get(r, {}).get(c)  # noqa: E731

    marches: dict[str, dict] = {}
    for r in sorted(grille):
        if r < PREMIERE_LIGNE:
            continue
        brut = g(r, "C")
        if not brut:
            continue
        ref, lot = _reference(brut)
        m = marches.get(ref)
        if m is None:
            objet = (str(g(r, "D") or "")).strip() or None
            plan_brut = g(r, "L")
            plan, _ = _date(plan_brut)
            if plan:
                plan_statut = "programme"
            elif isinstance(plan_brut, str) and "غير مبرمج" in plan_brut:
                plan_statut = "non_programme"
            else:
                plan_statut = "non_renseigne"
            relance = 1
            for mot, k in RELANCES.items():
                if objet and f"للمرة {mot}" in objet:
                    relance = k
            m = {
                "reference": ref, "objet_ar": objet, "nature": nature_depuis_objet(objet),
                "procedure": PROCEDURES.get(str(g(r, "F") or "").strip(), "ordinaire"),
                "delai_execution_j": _entier(g(r, "G")),
                "plan_statut": plan_statut, "relance": relance, "source": f"excel:ligne {r}",
                "numero_cicm": str(g(r, "AA")) if g(r, "AA") else None,
                "observation_cicm": str(g(r, "AC")).strip() if g(r, "AC") else None,
                "numero_ca": str(g(r, "AE")) if g(r, "AE") else None,
                "evenements": [], "lots": [],
                "donnees_excel": {
                    "duree_depouillement_excel": g(r, "T"),
                    "autorisation_dg_excel": g(r, "U"),
                    "ecart_plan_tuneps_excel": g(r, "M"),
                    "validite_j120_excel": str(g(r, "Y")) if g(r, "Y") else None,
                    "colonne_statut_excel": str(g(r, "K") or "")[:200] or None,
                },
            }
            ev = m["evenements"]

            def ajoute(type_, valeur, detail=None):
                d, h = _date(valeur)
                if d and d.year > 2000:
                    ev.append({"type": type_, "date": d, "heure": h, "detail": detail})

            ajoute("inscription_plan", plan_brut, "Date d'insertion sur le plan prévisionnel annuel")
            ajoute("publication_tuneps", g(r, "N"), "Insertion réelle sur TUNEPS")
            ajoute("ouverture_plis", g(r, "O"), "Ouverture des offres sur TUNEPS")
            ajoute("envoi_evaluation", g(r, "Q"), "Envoi du dossier pour évaluation")
            ajoute("rapport_evaluation", g(r, "S"), "Réception du rapport d'évaluation")
            ajoute("soumission_commission_controle", g(r, "AB"),
                   f"Soumission à la commission interne de contrôle des marchés (n° {m['numero_cicm']})"
                   if m["numero_cicm"] else "Soumission à la commission interne de contrôle des marchés")
            if m["observation_cicm"] and g(r, "AB"):
                ajoute("avis_commission_controle", g(r, "AB"),
                       f"Avis : {m['observation_cicm']} (date de l'avis non renseignée : date de soumission reprise)")
            ajoute("decision_ca", g(r, "AF"), f"Conseil d'administration n° {m['numero_ca']} : {g(r, 'AG') or ''}".strip())
            ajoute("signature", g(r, "AH"), "Signature du PDG")
            ajoute("enregistrement", g(r, "AI"), "Enregistrement à la recette des finances")
            marches[ref] = m

        titulaire = g(r, "AD")
        titulaire = str(titulaire).strip() if titulaire else None
        m.setdefault("lignes", []).append(r)
        infructueux = bool(titulaire and INFRUCTUEUX in titulaire) or (
            isinstance(g(r, "AJ"), str) and INFRUCTUEUX in g(r, "AJ"))
        m["lots"].append({
            "numero": lot or 1,
            "titulaire": None if infructueux else titulaire,
            "montant": _montant(g(r, "AJ")),
            "infructueux": infructueux,
        })
    # un marché sans lot nommé n'a qu'un « lot 1 » : on garde la structure uniforme
    return list(marches.values())


if __name__ == "__main__":
    ms = lire()
    print(len(ms), "marchés,", sum(len(m["lots"]) for m in ms), "lots")
    for m in ms:
        print(m["reference"], m["procedure"], m["nature"], m["plan_statut"], "relance", m["relance"],
              [(e["type"], str(e["date"])) for e in m["evenements"]][:3], "…",
              [(l["numero"], l["titulaire"], str(l["montant"])) for l in m["lots"]][:2])
