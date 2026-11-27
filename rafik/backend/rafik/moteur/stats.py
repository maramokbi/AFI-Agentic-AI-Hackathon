"""Indicateurs du tableau de bord de la Direction générale : chaque chiffre est défini et recalculable."""
from __future__ import annotations

import datetime as dt
from collections import Counter
from statistics import median

from ..config import reglages
from .evenements import PHASES
from .marches import toutes_situations


def _duree(s: dict, a: str, b: str) -> int | None:
    da = [e["date"] for e in s["evenements"] if e["type"] == a]
    db = [e["date"] for e in s["evenements"] if e["type"] == b]
    return (max(db) - max(da)).days if da and db else None


def tableau_de_bord(aujourd_hui: dt.date | None = None, inclure_simules: bool = False) -> dict:
    auj = aujourd_hui or reglages().aujourd_hui()
    tout = toutes_situations(auj)
    sits = [s for s in tout if inclure_simules or not s["simule"]]
    phases = Counter(s["statut"]["code"] for s in sits)
    attribues = [s for s in sits if s["montant_total"]]
    alertes = [e for s in sits for e in s["echeances"] if e["statut"] in ("depasse", "echeance", "rappel")]
    points = [a for s in sits for a in s["anomalies"] if a["gravite"] == "a_verifier"]
    durees = {
        "publication_ouverture": [d for s in sits if (d := _duree(s, "publication_tuneps", "ouverture_plis")) is not None],
        "evaluation": [d for s in sits if (d := _duree(s, "envoi_evaluation", "rapport_evaluation")) is not None],
        "ouverture_decision_ca": [d for s in sits if (d := _duree(s, "ouverture_plis", "decision_ca")) is not None],
    }
    return {
        "aujourd_hui": auj,
        "perimetre": "Marchés du tableau de suivi AFI" + (" + marchés SIMULÉS" if inclure_simules else ""),
        "indicateurs": {
            "marches": {"valeur": len(sits), "definition": "Consultations distinctes (référence AO/CS)"},
            "lots": {"valeur": sum(len(s["lots"]) for s in sits), "definition": "Lots (القسط) toutes consultations"},
            "montant_attribue": {"valeur": round(sum(s["montant_total"] for s in attribues), 3),
                                 "definition": "Somme des montants de contrat des lots attribués (DT)"},
            "infructueux": {"valeur": sum(1 for s in sits if s["statut"]["infructueux"]),
                            "definition": "Consultations dont tous les lots sont infructueux"},
            "lots_infructueux": {"valeur": sum(1 for s in sits for l in s["lots"] if l["infructueux"]),
                                 "definition": "Lots déclarés infructueux (« غير مثمر »)"},
            "relances": {"valeur": sum(1 for s in sits if s["relance"] >= 2),
                         "definition": "Consultations relancées (2e tentative ou plus, d'après l'intitulé)"},
            "alertes": {"valeur": len(alertes), "definition": "Échéances actives dépassées, du jour ou en rappel"},
            "points_a_verifier": {"valeur": len(points), "definition": "Points signalés « à vérifier » par le moteur"},
            "duree_mediane_evaluation": {"valeur": median(durees["evaluation"]) if durees["evaluation"] else None,
                                         "definition": "Médiane (jours) entre l'envoi pour évaluation et le rapport"},
            "duree_mediane_ouverture_ca": {"valeur": median(durees["ouverture_decision_ca"])
                                           if durees["ouverture_decision_ca"] else None,
                                           "definition": "Médiane (jours) entre l'ouverture des offres et la décision du CA"},
        },
        "par_phase": [{"code": k, "libelle": PHASES.get(k, (k.capitalize(),))[0] if k in PHASES
                       else {"infructueux": "Infructueux", "programme": "Programmé"}.get(k, k), "nombre": v}
                      for k, v in phases.most_common()],
        "par_procedure": dict(Counter(s["procedure"] for s in sits)),
        "par_nature": dict(Counter(s["nature"] for s in sits)),
        "montant_par_nature": {k: round(sum(s["montant_total"] for s in attribues if s["nature"] == k), 3)
                               for k in {s["nature"] for s in attribues}},
        "durees": durees,
        "anomalies_par_code": dict(Counter(a["code"] for s in sits for a in s["anomalies"])),
    }
