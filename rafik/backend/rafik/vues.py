"""Vues de pilotage construites sur les données réelles de la version active.

- tableau_afi : le tableau de suivi tel que les agents de l'AFI le connaissent (mêmes colonnes, mêmes groupes, même
  ordre de lignes), enrichi d'une colonne « Suivi Rafik » (statut recalculé, alertes, points à vérifier).
- plan_previsionnel : les lignes du plan, leur calendrier et leur rapprochement avec le tableau de suivi.
- analytique : séries des graphiques du tableau de bord (échéances par semaine, prévu / réalisé par mois…).
Aucune valeur n'est inventée : une série vide reste vide.
"""
from __future__ import annotations

import datetime as dt
from collections import Counter, defaultdict

from .config import reglages
from .donnees import structure_et_lignes
from .ingest import excel, plan, tableaux
from .moteur import marches as M

MOIS_FR = ["", "janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]
MOIS_AR = ["", "جانفي", "فيفري", "مارس", "أفريل", "ماي", "جوان", "جويلية", "أوت", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]


def _type_colonne(titre: str, valeurs: list) -> str:
    t = tableaux.cle_titre(titre)
    if "montant" in t:
        return "montant"
    vs = [v for v in valeurs if v not in (None, "")]
    if not vs:
        return "texte"
    dates = sum(1 for v in vs if tableaux.en_date(v) is not None)
    nombres = sum(1 for v in vs if isinstance(v, (int, float)) and not isinstance(v, bool))
    if dates >= 0.6 * len(vs):
        return "date"
    if nombres >= 0.6 * len(vs):
        return "nombre"
    return "texte"


def _valeur(ligne: dict, col: dict):
    vs = [ligne.get(l) for l in col["lettres"] if ligne.get(l) not in (None, "")]
    return vs[0] if len(vs) == 1 else (" · ".join(str(v) for v in vs) if vs else None)


def _resume_situation(s: dict) -> dict:
    return {"reference": s["reference"], "statut": s["statut"]["code"], "statut_libelle": s["statut"]["libelle"],
            "alertes": sum(1 for e in s["echeances"] if e["statut"] in ("depasse", "echeance", "rappel")),
            "depasses": sum(1 for e in s["echeances"] if e["statut"] == "depasse"),
            "a_verifier": sum(1 for a in s["anomalies"] if a["gravite"] == "a_verifier"),
            "prochaine_echeance": next(({"date": e["date"], "regle": e["regle"]["intitule"], "statut": e["statut"],
                                         "jours": e["jours_restants"]}
                                        for e in s["echeances"] if e["statut"] in ("echeance", "rappel", "a_venir")
                                        and e["date"]), None),
            "montant_total": s["montant_total"], "signe": s["statut"]["signe"]}


def tableau_afi() -> dict:
    structure, grilles, version = structure_et_lignes("suivi")
    if not structure:
        return {"version": None, "colonnes": [], "lignes": []}
    f = structure["feuilles"][0]
    g = grilles.get("suivi", {})
    sits = {s["reference"]: s for s in M.toutes_situations() if not s["simule"]}
    auj = reglages().aujourd_hui()
    colonnes = []
    for c in f["colonnes"]:
        if c.get("doublon"):
            continue
        colonnes.append({**c, "type": _type_colonne(c["titre"], [_valeur(v, c) for v in g.values()])})
    lignes, ref_courante, n_courant = [], None, None
    for r in sorted(g):
        v = g[r]
        ref = lot = None
        if v.get("C"):
            ref, lot = excel._reference(v["C"])
        if v.get("B") not in (None, ""):
            n_courant = v.get("B")
            ref_courante = ref
        elif ref is None:
            ref = ref_courante
        s = sits.get(ref) if ref else None
        lignes.append({
            "ligne": r, "reference": ref, "lot": lot, "numero": n_courant,
            "continuation": v.get("B") in (None, "") and bool(v.get("C")),  # lot d'une consultation à plusieurs lots
            "valeurs": {c["cle"]: _valeur(v, c) for c in colonnes},
            "rafik": _resume_situation(s) if s else {"statut": "non_lance" if not ref else "inconnu",
                                                      "statut_libelle": "Pas encore lancé" if not ref else "—"},
        })
    filtres = {c["cle"]: sorted({str(l["valeurs"].get(c["cle"])) for l in lignes if l["valeurs"].get(c["cle"])})
               for c in colonnes if tableaux.cle_titre(c["titre"]) in (tableaux.cle_titre("Nature d'AO"),
                                                                         tableaux.cle_titre("Observations du CM  /  CSM"),
                                                                         tableaux.cle_titre("Observation"))}
    return {"version": version, "titre": f.get("titre"), "feuille": f["nom"], "aujourd_hui": auj,
            "colonnes": colonnes, "lignes": lignes, "filtres": filtres}


def plan_previsionnel() -> dict:
    structure, grilles, version = structure_et_lignes("plan")
    if not structure:
        return {"version": None, "lignes": [], "feuilles": [], "synthese": {}}
    ls = plan.lignes(structure, grilles)
    sits = [s for s in M.toutes_situations() if not s["simule"]]
    plan.rapprocher([l for l in ls if l["feuille"] == "ao"], sits)
    for l in ls:
        l.setdefault("rapprochement", None)
    par_ref = {s["reference"]: s for s in sits}
    auj = reglages().aujourd_hui()
    for l in ls:
        r = l["rapprochement"]
        s = par_ref.get(r["reference"]) if r else None
        ouv = next((e["date"] for e in s["evenements"] if e["type"] == "ouverture_plis"), None) if s else None
        prevu = l["ouverture_prevue"]
        ecart = None
        if ouv and prevu:
            ecart = (ouv.year - prevu["annee"]) * 12 + ouv.month - prevu["mois"]
        en_retard = bool(not s and prevu and (prevu["annee"], prevu["mois"]) < (auj.year, auj.month))
        l["realisation"] = {"lance": bool(s), "ouverture_reelle": ouv, "ecart_mois": ecart,
                            "statut": s["statut"]["libelle"] if s else None,
                            "statut_code": s["statut"]["code"] if s else None,
                            "ouverture_prevue_depassee": en_retard}
    ao = [l for l in ls if l["feuille"] == "ao"]
    synthese = {
        "lignes": len(ls), "appels_offres": len(ao), "consultations": len(ls) - len(ao),
        "cout_total_kdt": round(sum(l["cout_kdt"] or 0 for l in ls), 3),
        "lances": sum(1 for l in ao if l["realisation"]["lance"]),
        "ouverture_prevue_depassee_sans_lancement": sum(1 for l in ao if l["realisation"]["ouverture_prevue_depassee"]),
        "par_financement": dict(Counter((l["financement"] or "—").strip() for l in ls)),
        "cout_par_financement_kdt": {k: round(sum(l["cout_kdt"] or 0 for l in ls if (l["financement"] or "—").strip() == k), 3)
                                     for k in {(l["financement"] or "—").strip() for l in ls}},
    }
    return {"version": version, "aujourd_hui": auj,
            "feuilles": [{"code": f["code"], "libelle": f["libelle"], "nom": f["nom"], "titre": f.get("titre"),
                          "colonnes": f["colonnes"]} for f in structure["feuilles"]],
            "lignes": ls, "synthese": synthese}


# --------------------------------------------------------------------------- séries des graphiques
def analytique(inclure_simules: bool = False) -> dict:
    auj = reglages().aujourd_hui()
    sits = [s for s in M.toutes_situations(auj) if inclure_simules or not s["simule"]]
    # échéances actives : en retard, puis 8 semaines à venir (lundi → dimanche)
    lundi = auj - dt.timedelta(days=auj.weekday())
    semaines = [{"debut": lundi + dt.timedelta(weeks=i), "depasse": 0, "echeance": 0, "rappel": 0, "a_venir": 0}
                for i in range(8)]
    retard = Counter()
    for s in sits:
        for e in s["echeances"]:
            if not e["date"] or e["statut"] not in ("depasse", "echeance", "rappel", "a_venir"):
                continue
            if e["statut"] == "depasse":
                retard[e["regle"]["categorie"]] += 1
                continue
            i = (e["date"] - lundi).days // 7
            if 0 <= i < 8:
                semaines[i][e["statut"]] += 1
    # prévu (plan) / réalisé (ouvertures réelles) par mois de l'année de référence
    p = plan_previsionnel()
    an = auj.year
    prevu = Counter((l["ouverture_prevue"]["mois"]) for l in p["lignes"]
                    if l["feuille"] == "ao" and l["ouverture_prevue"] and l["ouverture_prevue"]["annee"] == an)
    reel = Counter(e["date"].month for s in sits for e in s["evenements"]
                   if e["type"] == "ouverture_plis" and e["date"].year == an and not s["simule"])
    mois = [{"mois": m, "libelle": MOIS_FR[m], "libelle_ar": MOIS_AR[m], "prevu": prevu.get(m, 0),
             "realise": reel.get(m, 0)} for m in range(1, 13)]
    # étapes : durée médiane et dispersion (jours calendaires) entre deux étapes datées
    def duree(s, a, b):
        da = [e["date"] for e in s["evenements"] if e["type"] == a]
        db = [e["date"] for e in s["evenements"] if e["type"] == b]
        return (max(db) - max(da)).days if da and db and max(db) >= max(da) else None

    etapes = []
    for code, a, b, lib, lib_ar in [
        ("publication", "publication_tuneps", "ouverture_plis", "Publication → ouverture", "الإشهار ← فتح العروض"),
        ("evaluation", "envoi_evaluation", "rapport_evaluation", "Évaluation des offres", "تقييم العروض"),
        ("controle", "rapport_evaluation", "soumission_commission_controle", "Rapport → commission",
         "التقرير ← لجنة المراقبة"),
        ("decision", "soumission_commission_controle", "decision_ca", "Commission → décision CA",
         "اللجنة ← مجلس الإدارة"),
        ("signature", "decision_ca", "signature", "Décision CA → signature", "مجلس الإدارة ← الإمضاء"),
    ]:
        vals = sorted((d, s["reference"]) for s in sits if (d := duree(s, a, b)) is not None)
        if vals:
            ds = [d for d, _ in vals]
            etapes.append({"code": code, "libelle": lib, "libelle_ar": lib_ar, "n": len(ds),
                           "mediane": ds[len(ds) // 2] if len(ds) % 2 else (ds[len(ds) // 2 - 1] + ds[len(ds) // 2]) / 2,
                           "min": ds[0], "max": ds[-1], "points": [{"jours": d, "reference": r} for d, r in vals]})
    lots = [l for s in sits for l in s["lots"]]
    natures = defaultdict(lambda: {"nombre": 0, "montant": 0.0})
    for s in sits:
        natures[s["nature_libelle"]]["nombre"] += 1
        natures[s["nature_libelle"]]["montant"] += s["montant_total"] or 0
    return {
        "aujourd_hui": auj,
        "semaines": [{**w, "debut": w["debut"], "libelle": f"{w['debut']:%d/%m}"} for w in semaines],
        "en_retard": dict(retard), "en_retard_total": sum(retard.values()),
        "prevu_realise": {"annee": an, "mois": mois, "prevu_total": sum(prevu.values()),
                          "realise_total": sum(reel.values())},
        "durees_etapes": etapes,
        "lots": {"total": len(lots), "attribues": sum(1 for l in lots if l["titulaire"]),
                 "infructueux": sum(1 for l in lots if l["infructueux"]),
                 "en_cours": sum(1 for l in lots if not l["titulaire"] and not l["infructueux"])},
        "par_nature": [{"nature": k, **{x: round(y, 3) if isinstance(y, float) else y for x, y in v.items()}}
                       for k, v in sorted(natures.items(), key=lambda kv: -kv[1]["montant"])],
        "par_procedure": [{"procedure": k, "nombre": v} for k, v in
                          Counter(s["procedure_libelle"] for s in sits).most_common()],
    }
