"""Rôles et habilitations (section X du cahier des charges, regroupés en trois rôles pour le MVP).

L'agent hérite exactement des droits de la personne qui l'utilise. Aucun rôle ne peut faire décider Rafik.
Démonstration : le rôle est choisi dans l'interface (en-tête X-Rafik-Role) ; en production, il viendrait de
l'authentification de l'AFI.
"""
from __future__ import annotations

ROLES = {
    "agent_marches": {
        "libelle": "Agent des marchés", "libelle_ar": "عون الصفقات",
        "description": "Service des marchés / acheteur public, suivi technique et financier (cas 1 à 12)",
        "saisir_evenement": True, "voir_non_valides": False, "activer_regle": False, "voir_journal": False,
        "preparer_documents": True,
    },
    "dg": {
        "libelle": "Direction générale", "libelle_ar": "الإدارة العامة",
        "description": "Vue consolidée, alertes escaladées, journal (cas 13)",
        "saisir_evenement": False, "voir_non_valides": False, "activer_regle": False, "voir_journal": True,
        "preparer_documents": False,
    },
    "admin_juridique": {
        "libelle": "Administrateur juridique", "libelle_ar": "المشرف القانوني",
        "description": "Référentiel juridique, activation des règles et des notes internes (cas 14)",
        "saisir_evenement": False, "voir_non_valides": True, "activer_regle": True, "voir_journal": True,
        "preparer_documents": False,
    },
}

ROLE_DEFAUT = "agent_marches"


def role_valide(role: str | None) -> str:
    return role if role in ROLES else ROLE_DEFAUT


def peut(role: str, droit: str) -> bool:
    return bool(ROLES.get(role_valide(role), {}).get(droit))
