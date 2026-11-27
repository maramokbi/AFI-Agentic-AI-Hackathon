"""Commission compétente selon la procédure et l'étape (table de décision, avec le fondement de chaque réponse)."""
from __future__ import annotations

from sqlalchemy import select

from ..db import session
from ..models import Commission

ETAPES = {
    "ouverture": "Ouverture des offres",
    "evaluation": "Évaluation des offres",
    "controle": "Contrôle (avis sur le rapport d'évaluation, avenants, règlement définitif)",
    "avenant": "Examen des avenants",
    "litige": "Problèmes et litiges",
    "decision": "Décision après avis des commissions de contrôle",
}


def _table(procedure: str, etape: str) -> list[str]:
    simplifiee = procedure == "simplifiee"
    if etape in ("ouverture", "evaluation"):
        return ["achats_specifique"] if simplifiee else (["ouverture"] if etape == "ouverture" else ["evaluation"])
    if etape in ("avenant", "litige"):
        return ["achats_specifique", "controle_interne"] if simplifiee else ["controle_interne"]
    if etape == "controle":
        return ["controle_interne"]
    if etape == "decision":
        return ["conseil_administration"]
    return []


def competente(procedure: str, etape: str) -> dict:
    procedure = (procedure or "").lower()
    procedure = "simplifiee" if procedure.startswith("simpl") else ("cadre" if procedure.startswith("cadre") else "ordinaire")
    if etape not in ETAPES:
        return {"ok": False, "erreur": f"Étape inconnue. Choisir parmi : {', '.join(ETAPES)}"}
    codes = _table(procedure, etape)
    with session() as s:
        cs = {c.code: c for c in s.execute(select(Commission)).scalars()}
    res = [{"code": c, "nom": cs[c].nom_fr, "nom_ar": cs[c].nom_ar, "role": cs[c].role_fr, "fondement": cs[c].base,
            "precaution": cs[c].precaution} for c in codes if c in cs]
    remarque = None
    if procedure == "simplifiee" and etape in ("ouverture", "evaluation"):
        remarque = ("En procédure simplifiée, une seule commission (commission d'achats spécifique) assure l'ouverture "
                    "ET l'évaluation : ne pas la confondre avec la commission d'ouverture ni avec la commission "
                    "d'évaluation de la procédure ordinaire.")
    elif etape == "ouverture":
        remarque = "La commission d'ouverture n'évalue pas les offres : l'évaluation relève de la commission d'évaluation (art. 63)."
    return {"ok": True, "procedure": procedure, "etape": etape, "etape_libelle": ETAPES[etape], "commissions": res,
            "remarque": remarque, "categorie_regle": "reglementaire",
            "avertissement": "Rafik identifie l'organe compétent ; il ne prend aucune décision à sa place."}
