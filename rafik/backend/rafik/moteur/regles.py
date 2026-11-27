"""Registre des règles : validation des notes internes, activation, détection des contradictions (annexe 3).

- Une règle interne ne devient applicable qu'après validation de la note qui la fonde, par l'administrateur juridique.
- Si une note interne contredit une règle réglementaire sur le même sujet, la note est bloquée : Rafik présente les
  deux sources et ne tranche pas.
"""
from __future__ import annotations

import datetime as dt

from sqlalchemy import select

from ..db import session
from ..droits import ROLES
from ..ingest.simule import DOCUMENTS
from ..models import Journal, RegleDelai, Texte

REGLE_DU_TEXTE = {d["code"]: d["regle_liee"] for d in DOCUMENTS if d.get("regle_liee")}


class Refus(Exception):
    def __init__(self, message: str, details: dict | None = None, code: int = 409):
        super().__init__(message)
        self.message, self.details, self.code = message, details or {}, code


def _regle(r: RegleDelai) -> dict:
    return {"code": r.code, "intitule": r.intitule_fr, "intitule_ar": r.intitule_ar, "phase": r.phase,
            "categorie": r.categorie, "source": r.source_ref, "article": r.article_numero, "texte": r.texte_code,
            "declencheur": r.declencheur, "cloture": r.cloture, "sens": r.sens, "duree": r.duree, "unite": r.unite,
            "condition": r.condition, "sujet": r.sujet, "rappel_j": r.rappel_j, "actif": r.actif,
            "statut_validation": r.statut_validation, "note": r.note, "simule": r.simule,
            "valide_par": r.valide_par, "valide_le": r.valide_le}


def _conflit(s, r: RegleDelai) -> RegleDelai | None:
    if r.categorie == "reglementaire":
        return None
    autres = s.execute(select(RegleDelai).where(RegleDelai.sujet == r.sujet, RegleDelai.id != r.id,
                                                RegleDelai.categorie == "reglementaire")).scalars().all()
    for o in autres:
        if o.duree != r.duree or o.unite != r.unite or o.declencheur != r.declencheur:
            return o
    return None


def lister() -> dict:
    with session() as s:
        regles = list(s.execute(select(RegleDelai).order_by(RegleDelai.phase, RegleDelai.id)).scalars())
        conflits = []
        for r in regles:
            o = _conflit(s, r)
            if o:
                conflits.append({"regle": r.code, "source": r.source_ref, "duree": f"{r.duree} {r.unite}",
                                 "declencheur": r.declencheur, "contredit": o.code, "source_superieure": o.source_ref,
                                 "duree_superieure": f"{o.duree} {o.unite}", "declencheur_superieur": o.declencheur,
                                 "statut": r.statut_validation})
        return {"regles": [_regle(r) for r in regles], "conflits": conflits}


def valider_texte(code: str, role: str, justification: str | None = None) -> dict:
    if not ROLES[role]["activer_regle"]:
        raise Refus("Seul l'administrateur juridique peut valider une note interne.", code=403)
    erreur: Refus | None = None
    with session() as s:
        t = s.execute(select(Texte).where(Texte.code == code)).scalar_one_or_none()
        if not t:
            raise Refus(f"Texte {code} introuvable.", code=404)
        regles = list(s.execute(select(RegleDelai).where(RegleDelai.texte_code == code)).scalars())
        lie = REGLE_DU_TEXTE.get(code)
        if lie:
            regles += list(s.execute(select(RegleDelai).where(RegleDelai.code == lie)).scalars())
        for r in regles:
            o = _conflit(s, r)
            if o:
                # le blocage et sa trace sont enregistrés AVANT de répondre (pas d'annulation de la transaction)
                r.statut_validation, r.actif = "bloque_conflit", False
                s.add(Journal(role=role, action="conflit_detecte", objet=code,
                              details={"regle": r.code, "contredit": o.code, "source_superieure": o.source_ref}))
                erreur = Refus(
                    f"Contradiction détectée : « {t.titre_fr} » fixe {r.duree} {r.unite} à compter de "
                    f"« {r.declencheur} », alors que {o.source_ref} fixe {o.duree} {o.unite} à compter de "
                    f"« {o.declencheur} ». Le texte réglementaire prévaut ; la note ne peut pas être présentée comme "
                    f"règle applicable. Validation humaine requise : corriger ou retirer la note.",
                    {"note": code, "regle_note": _regle(r), "regle_superieure": _regle(o)})
                break
        actives: list[str] = []
        if erreur is None:
            actives = _valider(s, t, regles, role, code, justification)
    if erreur:
        raise erreur
    return {"texte": code, "statut": "valide", "regles_activees": actives}


def _valider(s, t: Texte, regles: list[RegleDelai], role: str, code: str, justification: str | None) -> list[str]:
    """Valide la note et active les règles qu'elle fonde (aucune contradiction trouvée)."""
    maintenant = dt.datetime.now()
    t.statut_validation, t.statut = "valide", "en_vigueur"
    t.valide_par, t.valide_le = ROLES[role]["libelle"], maintenant
    actives = []
    for r in regles:
        r.statut_validation, r.actif = "valide", True
        r.valide_par, r.valide_le = ROLES[role]["libelle"], maintenant
        if r.categorie == "interne":
            r.source_ref = f"{t.titre_fr} — {code} du {t.date_publication:%d/%m/%Y}"
        actives.append(r.code)
    s.add(Journal(role=role, action="note_validee", objet=code,
                  details={"regles_activees": actives, "justification": justification}))
    return actives


def basculer(code: str, actif: bool, role: str, justification: str | None = None) -> dict:
    if not ROLES[role]["activer_regle"]:
        raise Refus("Seul l'administrateur juridique peut activer ou désactiver une règle.", code=403)
    with session() as s:
        r = s.execute(select(RegleDelai).where(RegleDelai.code == code)).scalar_one_or_none()
        if not r:
            raise Refus(f"Règle {code} introuvable.", code=404)
        if actif:
            if r.statut_validation == "en_attente_note":
                raise Refus("Cette règle repose sur une note interne non encore validée : valider d'abord la note "
                            "(registre des textes).", {"regle": _regle(r)})
            if r.statut_validation == "bloque_conflit":
                raise Refus("Règle bloquée : elle contredit un texte réglementaire.", {"regle": _regle(r)})
            if r.statut_validation == "a_verifier" and not (justification or "").strip():
                raise Refus("Règle « à vérifier » : indiquer la référence du texte qui la fonde (justification).",
                            {"regle": _regle(r)}, code=422)
            o = _conflit(s, r)
            if o:
                r.statut_validation, r.actif = "bloque_conflit", False
                s.add(Journal(role=role, action="conflit_detecte", objet=code,
                              details={"contredit": o.code, "source_superieure": o.source_ref}))
                conflit = Refus(f"Contradiction avec {o.source_ref} ({o.duree} {o.unite}) : règle bloquée.",
                                {"regle": _regle(r), "regle_superieure": _regle(o)})
                s.commit()
                raise conflit
            if r.statut_validation == "a_verifier":
                r.statut_validation = "valide"
                r.note = (r.note or "") + f"\nVérifiée par l'administrateur juridique : {justification}"
        r.actif = actif
        r.valide_par, r.valide_le = ROLES[role]["libelle"], dt.datetime.now()
        s.add(Journal(role=role, action="regle_activee" if actif else "regle_desactivee", objet=code,
                      details={"justification": justification}))
        return _regle(r)
