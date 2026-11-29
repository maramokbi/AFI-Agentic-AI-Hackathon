"""Situation des marchés : statut, échéances (avec le détail du calcul) et points à vérifier.

Tout est déterministe et recalculé à partir des événements datés. Les échéances distinguent les catégories de
délai (réglementaire, interne AFI, contractuel, indicatif) ; une règle inactive (note non versée, règle à vérifier)
est affichée verrouillée et ne déclenche aucune alerte.
"""
from __future__ import annotations

import datetime as dt
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from ..config import reglages
from ..db import session
from ..models import Marche, RegleDelai
from . import calendrier
from .evenements import NATURES, PHASES, PROCEDURES, TYPES, libelle
from .seuils import verifier as verifier_seuil

CATEGORIES = {
    "reglementaire": "Réglementaire", "interne": "Interne AFI", "contractuel": "Contractuel",
    "indicatif": "Indicatif", "qualite": "Qualité des données",
}


# --------------------------------------------------------------------------- chargement
def _ev(e) -> dict:
    return {"id": e.id, "type": e.type, "libelle": libelle(e.type), "libelle_ar": libelle(e.type, "ar"),
            "date": e.date, "heure": e.heure, "detail": e.detail, "source": e.source, "saisi_par": e.saisi_par,
            "valide_par": e.valide_par, "phase": TYPES.get(e.type, (0, "", "", "autre"))[3]}


def _m(m: Marche) -> dict:
    lots = [{"numero": l.numero, "titulaire": l.titulaire, "montant": float(l.montant) if l.montant is not None else None,
             "infructueux": l.infructueux} for l in m.lots]
    return {
        "id": m.id, "reference": m.reference, "objet_ar": m.objet_ar, "objet_fr": m.objet_fr, "nature": m.nature,
        "nature_libelle": NATURES.get(m.nature, (m.nature,))[0], "nature_deduite": m.nature_deduite,
        "procedure": m.procedure, "procedure_libelle": PROCEDURES.get(m.procedure, (m.procedure,))[0],
        "delai_execution_j": m.delai_execution_j,
        "montant_estime_ttc": float(m.montant_estime_ttc) if m.montant_estime_ttc is not None else None,
        "plan_statut": m.plan_statut, "numero_ca": m.numero_ca, "numero_cicm": m.numero_cicm,
        "observation_cicm": m.observation_cicm, "relance": m.relance, "source": m.source, "simule": m.simule,
        "donnees_excel": m.donnees_excel or {}, "lots": lots,
        "evenements": sorted((_ev(e) for e in m.evenements), key=lambda x: (x["date"], TYPES.get(x["type"], (0,))[0])),
    }


def charger_marches(reference: str | None = None) -> list[dict]:
    with session() as s:
        q = select(Marche).options(selectinload(Marche.lots), selectinload(Marche.evenements)).order_by(Marche.id)
        if reference:
            q = q.where(Marche.reference == reference)
        return [_m(m) for m in s.execute(q).scalars()]


def charger_regles() -> list[RegleDelai]:
    with session() as s:
        return list(s.execute(select(RegleDelai).order_by(RegleDelai.id)).scalars())


def trouver(reference: str) -> dict | None:
    ref = (reference or "").strip().upper().replace(" ", "")
    if not ref:
        return None
    tous = charger_marches()
    exact = [m for m in tous if m["reference"].upper() == ref]
    if exact:
        return exact[0]
    # « 6/2026 » → « 06/2026 » ; une référence courte ne doit jamais désigner un marché SIMULÉ par erreur
    if "/" in ref:
        num, an = ref.split("/", 1)
        if num.isdigit():
            ref2 = f"{int(num):02d}/{an}"
            exact = [m for m in tous if m["reference"].upper() == ref2]
            if exact:
                return exact[0]
    proches = [m for m in tous if m["reference"].upper().endswith(ref)]
    return proches[0] if len(proches) == 1 else None


# --------------------------------------------------------------------------- statut
def _dernier(m: dict, type_: str, avant: dt.date | None = None) -> dt.date | None:
    ds = [e["date"] for e in m["evenements"] if e["type"] == type_ and (avant is None or e["date"] <= avant)]
    return max(ds) if ds else None


def montant_total(m: dict) -> float | None:
    ms = [l["montant"] for l in m["lots"] if l["montant"] is not None]
    return round(sum(ms), 3) if ms else None


def statut(m: dict, aujourd_hui: dt.date) -> dict:
    lots = m["lots"]
    tous_infr = bool(lots) and all(l["infructueux"] for l in lots)
    passes = [e for e in m["evenements"] if e["date"] <= aujourd_hui]
    futurs = [e for e in m["evenements"] if e["date"] > aujourd_hui]
    dernier = max(passes, key=lambda e: (TYPES.get(e["type"], (0,))[0], e["date"])) if passes else None
    phase = dernier["phase"] if dernier else "programmation"
    prochaine = min(futurs, key=lambda e: e["date"]) if futurs else None
    if tous_infr:
        code, lib = "infructueux", "Infructueux"
    elif dernier is None:
        code, lib = "programme", "Programmé"
    else:
        code, lib = phase, PHASES.get(phase, (phase,))[0]
    return {
        "code": code, "libelle": lib, "phase": phase,
        "derniere_etape": {"type": dernier["type"], "libelle": dernier["libelle"], "date": dernier["date"]} if dernier else None,
        "prochaine_etape": {"type": prochaine["type"], "libelle": prochaine["libelle"], "date": prochaine["date"]} if prochaine else None,
        "infructueux": tous_infr,
        "partiellement_infructueux": any(l["infructueux"] for l in lots) and not tous_infr,
        "attribue": any(l["titulaire"] for l in lots),
        "signe": _dernier(m, "signature") is not None,
    }


# --------------------------------------------------------------------------- échéances
def _cond_ok(r: RegleDelai, m: dict) -> bool:
    c = r.condition or {}
    if c.get("procedure") and m["procedure"] != c["procedure"]:
        return False
    if c.get("nature") and m["nature"] != c["nature"]:
        return False
    if c.get("nature_pas") and m["nature"] == c["nature_pas"]:
        return False
    return True


def _regle_dict(r: RegleDelai) -> dict:
    return {"code": r.code, "intitule": r.intitule_fr, "intitule_ar": r.intitule_ar, "categorie": r.categorie,
            "categorie_libelle": CATEGORIES.get(r.categorie, r.categorie), "source": r.source_ref,
            "article": r.article_numero, "texte": r.texte_code, "actif": r.actif,
            "statut_validation": r.statut_validation, "note": r.note, "simule": r.simule,
            "unite": r.unite, "duree": r.duree, "sens": r.sens, "declencheur": r.declencheur, "cloture": r.cloture}


def echeances(m: dict, aujourd_hui: dt.date, regles: list[RegleDelai] | None = None) -> list[dict]:
    regles = regles if regles is not None else charger_regles()
    st = statut(m, aujourd_hui)
    res = []
    for r in regles:
        if not _cond_ok(r, m) or r.statut_validation == "bloque_conflit":
            continue
        if not r.actif and r.simule:
            continue  # règle tirée d'un document simulé non validé : visible seulement dans le registre
        if st["infructueux"] and r.phase not in ("publicite",):
            continue
        cond = r.condition or {}
        duree = m["delai_execution_j"] if cond.get("duree_du_marche") else r.duree
        if not duree:
            continue
        decl = _dernier(m, r.declencheur)
        base = {"regle": _regle_dict(r), "marche": m["reference"], "simule": m["simule"] or r.simule}
        if decl is None:
            if r.code == "AVIS_CONTROLE_20J" and _dernier(m, "soumission_commission_controle") and not _dernier(
                    m, "avis_commission_controle"):
                res.append({**base, "statut": "attente_declencheur", "date": None, "jours_restants": None,
                            "declencheur": None, "cloture": None,
                            "calcul": ["Le délai de 20 jours ne court qu'à partir de la réception d'un dossier complet : "
                                       "complétude non encore constatée par un agent habilité."]})
            continue
        lignes = [f"Déclencheur : {libelle(r.declencheur)} le {decl:%d/%m/%Y}"]
        if r.sens == "avant":
            if decl <= aujourd_hui:
                continue  # étape passée : convocations non suivies dans le tableau AFI
            limite, l2 = calendrier.ajouter(decl, -duree, r.unite)
            clo = _dernier(m, r.cloture) if r.cloture else None
            lignes += l2 + [f"Date limite pour {r.intitule_fr.lower()} : {limite:%d/%m/%Y}"]
            if clo and clo <= limite:
                etat = "respecte"
            elif not r.actif:
                etat = "inactif"
            elif limite < aujourd_hui:
                etat = "non_renseigne"  # la convocation n'est pas suivie dans le tableau : pas d'alerte inventée
                lignes.append("Aucune convocation enregistrée dans Rafik : vérifier qu'elle a bien eu lieu.")
            else:
                etat = _etat(limite, aujourd_hui, r.rappel_j)
            res.append({**base, "statut": etat, "date": limite, "jours_restants": (limite - aujourd_hui).days,
                        "declencheur": {"type": r.declencheur, "date": decl},
                        "cloture": {"type": r.cloture, "date": clo} if clo else None, "calcul": lignes})
            continue
        if r.sens == "min":
            clo = _dernier(m, r.cloture) if r.cloture else None
            if not clo:
                continue
            ecart = calendrier.jours_entre(decl, clo)
            lignes.append(f"{libelle(r.cloture)} le {clo:%d/%m/%Y} : écart de {ecart} jours (minimum {duree})")
            res.append({**base, "statut": "conforme" if ecart >= duree else "non_conforme", "date": clo,
                        "jours_restants": None, "ecart": ecart, "declencheur": {"type": r.declencheur, "date": decl},
                        "cloture": {"type": r.cloture, "date": clo}, "calcul": lignes})
            continue
        depart = decl + dt.timedelta(days=1) if cond.get("lendemain") else decl
        if cond.get("lendemain"):
            lignes.append(f"Point de départ : lendemain, le {depart:%d/%m/%Y}")
        ech, l2 = calendrier.ajouter(depart, duree, r.unite)
        lignes += l2
        clos = [e["date"] for e in m["evenements"] if e["type"] == r.cloture and e["date"] >= decl]
        clo = min(clos) if clos else None
        if not r.actif:
            etat = "inactif"
            lignes.append("Règle non activée : ni alerte ni appréciation du respect du délai (voir le registre des règles).")
        elif clo and clo <= aujourd_hui:
            etat = "respecte" if clo <= ech else "regularise_en_retard"
            lignes.append(f"{libelle(r.cloture)} le {clo:%d/%m/%Y} : {'dans le délai' if clo <= ech else 'après l’échéance'}")
        else:
            etat = _etat(ech, aujourd_hui, r.rappel_j)
            if etat in ("depasse", "echeance", "rappel"):
                lignes.append(f"Aucun événement « {libelle(r.cloture)} » enregistré à ce jour.")
        res.append({**base, "statut": etat, "date": ech, "jours_restants": (ech - aujourd_hui).days,
                    "declencheur": {"type": r.declencheur, "date": decl},
                    "cloture": {"type": r.cloture, "date": clo} if clo else None, "calcul": lignes})
    return sorted(res, key=lambda x: (x["date"] or dt.date.max))


def _etat(ech: dt.date, auj: dt.date, rappel: int) -> str:
    j = (ech - auj).days
    if j < 0:
        return "depasse"
    if j == 0:
        return "echeance"
    if j <= rappel:
        return "rappel"
    return "a_venir"


# --------------------------------------------------------------------------- points à vérifier
def anomalies(m: dict, aujourd_hui: dt.date) -> list[dict]:
    """Points à vérifier : Rafik signale, il ne conclut pas."""
    out: list[dict] = []
    st = statut(m, aujourd_hui)

    def ajoute(code, gravite, categorie, titre, message, base):
        out.append({"code": code, "gravite": gravite, "categorie": categorie,
                    "categorie_libelle": CATEGORIES.get(categorie, categorie), "titre": titre, "message": message,
                    "base": base, "marche": m["reference"], "simule": m["simule"]})

    total = montant_total(m)
    # 1. Procédure simplifiée hors des bornes de l'article 50
    if m["procedure"] == "simplifiee" and (m["montant_estime_ttc"] or total):
        mt = m["montant_estime_ttc"] or total
        v = verifier_seuil(m["nature"], mt)
        if v.get("ok") and not v["eligible"]:
            quoi = "valeur estimée" if m["montant_estime_ttc"] else "montant attribué (faute de valeur estimée)"
            ajoute("SEUIL_ART50", "a_verifier", "reglementaire", "Procédure simplifiée hors des bornes de l'article 50",
                   f"{quoi.capitalize()} : {mt:,.3f} DT ; bornes pour « {v['categorie_libelle']} » : "
                   f"{v['borne_min']:,.0f} à {v['borne_max']:,.0f} DT. La borne s'applique à la valeur estimée TTC "
                   f"au lancement : à vérifier dans le dossier (nature déduite de l'intitulé"
                   f"{', à confirmer' if m['nature_deduite'] else ''}).".replace(",", " "),
                   "Art. 50 — Décret 2014-1039")
    # 2. Validité des offres (paramètre contractuel J120) et décision / signature
    ouv = _dernier(m, "ouverture_plis")
    if ouv and st["attribue"] and not st["infructueux"]:
        fin = ouv + dt.timedelta(days=121)
        ca = _dernier(m, "decision_ca")
        signe = _dernier(m, "signature")
        if ca and ca > fin and not signe:
            ajoute("VALIDITE_AVANT_CA", "a_verifier", "contractuel",
                   "Validité des offres expirée avant la décision du conseil d'administration",
                   f"Validité J120 (paramètre du tableau AFI) : fin le {fin:%d/%m/%Y} ; décision du CA le {ca:%d/%m/%Y} ; "
                   f"aucune date de signature renseignée. À vérifier : prorogation de la validité par le titulaire, ou "
                   f"signature non saisie dans le tableau.", "Cahier des charges du marché (validité des offres) ; art. 76")
        elif not signe and fin < aujourd_hui:
            ajoute("VALIDITE_EXPIREE", "a_verifier", "contractuel", "Validité des offres expirée sans signature enregistrée",
                   f"Validité J120 (paramètre du tableau AFI) : fin le {fin:%d/%m/%Y} ; aucune date de signature. "
                   f"À vérifier : prorogation ou signature non saisie.", "Cahier des charges du marché (validité des offres)")
    # 3. Programmation
    plan, pub = _dernier(m, "inscription_plan"), _dernier(m, "publication_tuneps")
    if plan and pub and pub < plan:
        ajoute("PUBLICATION_AVANT_PLAN", "a_verifier", "interne", "Publication antérieure à l'inscription au plan",
               f"Publication sur TUNEPS le {pub:%d/%m/%Y}, inscription au plan prévisionnel le {plan:%d/%m/%Y} "
               f"({(plan - pub).days} jours plus tard). À vérifier : date d'inscription ou mise à jour du plan.",
               "Programmation annuelle (phase 1 du cahier des charges)")
    if m["plan_statut"] == "non_programme":
        ajoute("NON_PROGRAMME", "a_verifier", "interne", "Marché marqué « non programmé »",
               "Le tableau indique « غير مبرمج » (non programmé) pour l'inscription au plan prévisionnel.",
               "Programmation annuelle")
    elif m["plan_statut"] == "non_renseigne" and pub and not m["simule"]:
        ajoute("PLAN_NON_RENSEIGNE", "info", "qualite", "Date d'inscription au plan non renseignée",
               "La colonne du plan prévisionnel est vide ou contient « / ».", "Tableau de suivi AFI")
    # 4. Délai de publication (art. 53) en procédure ordinaire
    if m["procedure"] == "ordinaire" and pub and ouv:
        ecart = (ouv - pub).days
        if ecart < 30:
            ajoute("PUBLICATION_ART53", "a_verifier", "reglementaire", "Délai de publication inférieur à 30 jours",
                   f"Publication le {pub:%d/%m/%Y}, ouverture le {ouv:%d/%m/%Y} : {ecart} jours. Minimum 30 jours, "
                   f"15 en cas d'urgence dûment justifiée.", "Art. 53 — Décret 2014-1039")
    # 5. Durée d'évaluation (paramètre interne non activé)
    env, rap = _dernier(m, "envoi_evaluation"), _dernier(m, "rapport_evaluation")
    if env and rap and (rap - env).days > 15:
        ajoute("EVALUATION_LONGUE", "info", "interne", "Évaluation plus longue que le paramètre de 15 jours",
               f"Envoi le {env:%d/%m/%Y}, rapport reçu le {rap:%d/%m/%Y} : {(rap - env).days} jours calendaires. "
               f"Le tableau AFI exige alors une autorisation de la Direction générale ; la règle interne correspondante "
               f"n'est pas activée dans Rafik tant que la note de la DG n'est pas versée.",
               "Paramètre du tableau AFI (règle interne EVAL_15J, inactive)")
    # 6. Relances et lots infructueux
    if m["relance"] >= 2:
        ajoute("RELANCE", "info", "indicatif", f"{m['relance']}e tentative",
               f"L'intitulé indique une relance (« للمرة … ») : {m['relance']}e lancement de cette consultation"
               f"{' — de nouveau infructueux' if st['infructueux'] else ''}.", "Intitulé du marché")
    if st["partiellement_infructueux"]:
        n = sum(1 for l in m["lots"] if l["infructueux"])
        ajoute("LOTS_INFRUCTUEUX", "info", "indicatif", f"{n} lot(s) infructueux sur {len(m['lots'])}",
               "Certains lots n'ont pas été attribués (« غير مثمر »).", "Tableau de suivi AFI")
    # 7. Qualité des valeurs calculées par Excel (ignorées par Rafik)
    dx = m["donnees_excel"]
    dd = dx.get("duree_depouillement_excel")
    if isinstance(dd, (int, float)) and dd > 3650:
        ajoute("EXCEL_DUREE", "info", "qualite", "Valeur Excel incohérente ignorée",
               f"Le tableau affiche une durée de dépouillement de {int(dd)} jours (date d'envoi vide). "
               f"Rafik recalcule à partir des dates.", "Tableau de suivi AFI (colonne calculée)")
    if m["observation_cicm"] and _dernier(m, "avis_commission_controle"):
        ajoute("AVIS_SANS_DATE", "info", "qualite", "Date de l'avis de la commission de contrôle non renseignée",
               "Le tableau donne l'avis (« Approuvé ») mais pas sa date : la date de soumission est reprise, le "
               "respect du délai de 20 jours (art. 72) ne peut pas être vérifié.", "Art. 72 — Décret 2014-1039")
    return out


# --------------------------------------------------------------------------- vue complète
def situation(m: dict, aujourd_hui: dt.date | None = None, regles=None) -> dict:
    auj = aujourd_hui or reglages().aujourd_hui()
    return {**m, "statut": statut(m, auj), "montant_total": montant_total(m),
            "echeances": echeances(m, auj, regles), "anomalies": anomalies(m, auj), "aujourd_hui": auj}


def toutes_situations(aujourd_hui: dt.date | None = None) -> list[dict]:
    auj = aujourd_hui or reglages().aujourd_hui()
    regles = charger_regles()
    return [situation(m, auj, regles) for m in charger_marches()]


def alertes(aujourd_hui: dt.date | None = None, horizon_j: int = 30) -> list[dict]:
    """Échéances actives dépassées, du jour, en rappel ou dans l'horizon, triées par urgence."""
    auj = aujourd_hui or reglages().aujourd_hui()
    res = []
    for s in toutes_situations(auj):
        for e in s["echeances"]:
            if e["statut"] in ("depasse", "echeance", "rappel") or (
                    e["statut"] == "a_venir" and e["jours_restants"] is not None and e["jours_restants"] <= horizon_j):
                res.append({**e, "objet": s["objet_fr"] or s["objet_ar"], "procedure": s["procedure"]})
    ordre = {"depasse": 0, "echeance": 1, "rappel": 2, "a_venir": 3}
    return sorted(res, key=lambda e: (ordre.get(e["statut"], 9), e["date"] or dt.date.max))


def decimal_ou_none(x) -> Decimal | None:
    return Decimal(str(x)) if x is not None else None
