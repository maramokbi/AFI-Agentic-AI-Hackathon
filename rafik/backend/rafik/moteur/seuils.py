"""Éligibilité à la procédure simplifiée (article 50) : calcul déterministe, bornes incluses."""
from __future__ import annotations

from decimal import Decimal

from sqlalchemy import select

from ..db import session
from ..ingest.referentiel import CATEGORIE_ART50
from ..models import Seuil

ALIAS = {
    "travaux": "travaux", "أشغال": "travaux",
    "informatique": "info", "info": "info", "fournitures_info": "info", "etudes_info": "info",
    "fournitures": "fournitures_autres", "fournitures_autres": "fournitures_autres", "services": "fournitures_autres",
    "services_autres": "fournitures_autres",
    "etudes": "etudes_autres", "études": "etudes_autres", "etudes_autres": "etudes_autres",
}


def _fmt(x) -> str:
    return f"{Decimal(x):,.3f}".replace(",", " ").replace(".", ",") + " DT"


def categorie(nature: str) -> str | None:
    n = (nature or "").strip().lower()
    return ALIAS.get(n) or CATEGORIE_ART50.get(n)


def verifier(nature: str, montant_ttc: float | Decimal | str) -> dict:
    cat = categorie(nature)
    with session() as s:
        seuils = {x.categorie: x for x in s.execute(select(Seuil)).scalars()}
    if cat not in seuils:
        return {"ok": False, "erreur": f"Nature inconnue « {nature} ». Choisir : travaux, informatique "
                f"(études et fournitures TIC), fournitures (autres secteurs), études (autres secteurs).",
                "categories": [{"code": c, "libelle": x.libelle_fr} for c, x in seuils.items()]}
    s_ = seuils[cat]
    m = Decimal(str(montant_ttc).replace(" ", "").replace(",", "."))
    mn, mx = Decimal(s_.minimum), Decimal(s_.maximum)
    if m < mn:
        position, eligible = "dessous", False
        conclusion = (f"{_fmt(m)} est en dessous de la borne inférieure ({_fmt(mn)}) : la procédure simplifiée de "
                      f"l'article 50 ne s'applique pas ; les règles applicables aux montants inférieurs ne sont pas "
                      f"paramétrées dans Rafik (à confirmer par le service des marchés).")
    elif m > mx:
        position, eligible = "dessus", False
        conclusion = (f"{_fmt(m)} dépasse la borne supérieure ({_fmt(mx)}) : la procédure simplifiée n'est pas "
                      f"applicable ; l'appel d'offres (articles 52 et suivants) est à envisager.")
    else:
        position, eligible = "dans", True
        conclusion = (f"{_fmt(m)} est compris entre {_fmt(mn)} et {_fmt(mx)} (bornes incluses) : le marché entre dans "
                      f"le champ de la procédure simplifiée de l'article 50.")
    return {
        "ok": True, "eligible": eligible, "position": position, "categorie": cat,
        "categorie_libelle": s_.libelle_fr, "categorie_libelle_ar": s_.libelle_ar,
        "borne_min": float(mn), "borne_max": float(mx), "montant_ttc": float(m), "conclusion": conclusion,
        "source": {"texte": "D2014-1039", "article": 50, "libelle": "Art. 50 — Décret n° 2014-1039"},
        "categorie_regle": "reglementaire",
        "avertissements": [
            "Le seuil s'applique à la valeur ESTIMÉE de la commande, toutes taxes comprises (pas au montant du contrat).",
            "Rafik ne conclut jamais sur le seul intitulé du besoin ; le choix de la procédure reste une décision de "
            "l'acheteur public.",
            "Bornes reprises de la version disponible du décret : à vérifier sur la version consolidée applicable.",
        ],
    }
