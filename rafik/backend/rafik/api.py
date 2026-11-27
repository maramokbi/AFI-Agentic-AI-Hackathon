"""API HTTP de Rafik (FastAPI) + service de l'interface web compilée.

Lancer :  uvicorn rafik.api:app --port 8010
Le rôle de démonstration est transmis par l'en-tête X-Rafik-Role (agent_marches, dg, admin_juridique).
"""
from __future__ import annotations

import datetime as dt
import json

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import select, text

from . import llm
from .agent.agent import repondre
from .config import RACINE, reglages
from .db import session
from .documents import pv_ouverture
from .droits import ROLES, peut, role_valide
from .models import Article, Echange, Evenement, Journal, Texte
from .moteur import calendrier, commissions, regles, seuils, stats
from .moteur import marches as M
from .moteur.evenements import NATURES, PHASES, PROCEDURES, TYPES
from .recherche import lire_article, rechercher

app = FastAPI(title="Rafik — agent IA des marchés publics de l'AFI", version="1.0")


def role(x_rafik_role: str | None = Header(default=None)) -> str:
    return role_valide(x_rafik_role)


def _ref(r: str) -> str:
    return r.replace("_", "/")


def _exiger(rl: str, droit: str) -> None:
    if not peut(rl, droit):
        raise HTTPException(403, f"Action non autorisée pour le rôle « {ROLES[rl]['libelle']} ».")


@app.exception_handler(regles.Refus)
def _refus(_req: Request, e: regles.Refus):
    return JSONResponse(status_code=e.code, content=jsonable_encoder({"detail": e.message, **e.details}))


# --------------------------------------------------------------------------- état général
@app.get("/api/sante")
def sante():
    with session() as s:
        n = {t: s.execute(text(f"SELECT count(*) FROM {t}")).scalar()
             for t in ("marche", "evenement", "article", "passage", "regle_delai")}
        n["passages_avec_vecteur"] = s.execute(text("SELECT count(*) FROM passage WHERE embedding IS NOT NULL")).scalar()
    r = reglages()
    return {"base": True, "moteurs": llm.disponible(), "comptes": n, "aujourd_hui": r.aujourd_hui(),
            "modele_llm": r.modele_llm, "modele_vecteurs": r.modele_vecteurs}


@app.get("/api/referentiels")
def referentiels():
    return {"roles": ROLES, "types_evenements": {k: {"ordre": v[0], "libelle": v[1], "libelle_ar": v[2], "phase": v[3]}
                                                 for k, v in TYPES.items()},
            "phases": PHASES, "natures": NATURES, "procedures": PROCEDURES, "etapes": commissions.ETAPES}


# --------------------------------------------------------------------------- marchés
def _ligne(s: dict) -> dict:
    return {"reference": s["reference"], "objet_ar": s["objet_ar"], "objet_fr": s["objet_fr"], "nature": s["nature"],
            "nature_libelle": s["nature_libelle"], "procedure": s["procedure"],
            "procedure_libelle": s["procedure_libelle"], "statut": s["statut"], "montant_total": s["montant_total"],
            "simule": s["simule"], "relance": s["relance"], "lots": len(s["lots"]),
            "alertes": sum(1 for e in s["echeances"] if e["statut"] in ("depasse", "echeance", "rappel")),
            "a_verifier": sum(1 for a in s["anomalies"] if a["gravite"] == "a_verifier"),
            "prochaine_echeance": next(({"date": e["date"], "regle": e["regle"]["intitule"], "statut": e["statut"]}
                                        for e in s["echeances"] if e["statut"] in ("rappel", "a_venir", "echeance")
                                        and e["date"]), None)}


@app.get("/api/marches")
def liste_marches():
    return [_ligne(s) for s in M.toutes_situations()]


@app.get("/api/marches/{ref}")
def detail_marche(ref: str):
    m = M.trouver(_ref(ref))
    if not m:
        raise HTTPException(404, "Marché introuvable")
    return M.situation(m)


class NouvelEvenement(BaseModel):
    type: str
    date: dt.date
    heure: str | None = None
    detail: str | None = Field(default=None, max_length=500)
    piece: str | None = Field(default=None, max_length=300)
    confirme: bool = False


@app.post("/api/marches/{ref}/evenements")
def ajouter_evenement(ref: str, ev: NouvelEvenement, rl: str = Depends(role)):
    _exiger(rl, "saisir_evenement")
    if not ev.confirme:
        raise HTTPException(422, "Confirmation explicite requise : aucun enregistrement sans validation humaine.")
    if ev.type not in TYPES:
        raise HTTPException(422, f"Type d'événement inconnu : {ev.type}")
    from .models import Marche
    with session() as s:
        m = s.execute(select(Marche).where(Marche.reference == _ref(ref))).scalar_one_or_none()
        if not m:
            raise HTTPException(404, "Marché introuvable")
        e = Evenement(marche_id=m.id, type=ev.type, date=ev.date, heure=ev.heure, detail=ev.detail, piece=ev.piece,
                      source="saisie", saisi_par=ROLES[rl]["libelle"], valide_par=ROLES[rl]["libelle"])
        s.add(e)
        s.add(Journal(role=rl, action="evenement_enregistre", objet=m.reference,
                      details={"type": ev.type, "date": ev.date.isoformat(), "detail": ev.detail, "piece": ev.piece}))
    return M.situation(M.trouver(_ref(ref)))


# --------------------------------------------------------------------------- tableau de bord, alertes
@app.get("/api/tableau-de-bord")
def tdb(simules: bool = False):
    tb = stats.tableau_de_bord(inclure_simules=simules)
    tb["alertes"] = [a for a in M.alertes() if simules or not a["simule"]][:12]
    tb["points"] = [{**a, "objet": s["objet_fr"] or s["objet_ar"]} for s in M.toutes_situations()
                    if simules or not s["simule"] for a in s["anomalies"] if a["gravite"] == "a_verifier"]
    return tb


@app.get("/api/alertes")
def liste_alertes(horizon: int = 30):
    return M.alertes(horizon_j=horizon)


# --------------------------------------------------------------------------- règles et outils déterministes
@app.get("/api/regles")
def liste_regles():
    return regles.lister()


class Action(BaseModel):
    justification: str | None = Field(default=None, max_length=500)


@app.post("/api/regles/{code}/activer")
def activer(code: str, a: Action, rl: str = Depends(role)):
    return regles.basculer(code, True, rl, a.justification)


@app.post("/api/regles/{code}/desactiver")
def desactiver(code: str, a: Action, rl: str = Depends(role)):
    return regles.basculer(code, False, rl, a.justification)


@app.post("/api/textes/{code}/valider")
def valider(code: str, a: Action, rl: str = Depends(role)):
    return regles.valider_texte(code, rl, a.justification)


class DemandeSeuil(BaseModel):
    nature: str
    montant_ttc: float


@app.post("/api/outils/seuil")
def outil_seuil(d: DemandeSeuil):
    return seuils.verifier(d.nature, d.montant_ttc)


@app.get("/api/outils/commission")
def outil_commission(procedure: str, etape: str):
    return commissions.competente(procedure, etape)


@app.get("/api/outils/delai")
def outil_delai(depart: dt.date, duree: int, unite: str = "jours"):
    d, lignes = calendrier.ajouter(depart, duree, "ouvrables" if unite.startswith("ouvr") else "jours")
    return {"echeance": d, "calcul": lignes}


# --------------------------------------------------------------------------- référentiel juridique
@app.get("/api/textes")
def textes(rl: str = Depends(role)):
    voir = peut(rl, "voir_non_valides")
    with session() as s:
        ts = s.execute(select(Texte).order_by(Texte.rang.desc(), Texte.date_publication)).scalars().all()
        out = []
        for t in ts:
            if t.statut_validation != "valide" and not voir:
                continue
            n = s.execute(text("SELECT count(DISTINCT numero) FROM article WHERE texte_id = :i"), {"i": t.id}).scalar()
            out.append({"code": t.code, "titre": t.titre_fr, "titre_ar": t.titre_ar, "nature": t.nature, "rang": t.rang,
                        "organisme": t.organisme, "date_publication": t.date_publication, "date_effet": t.date_effet,
                        "statut": t.statut, "statut_validation": t.statut_validation, "url": t.url,
                        "reference_source": t.reference_source, "simule": t.simule, "articles": n,
                        "confidentialite": t.confidentialite, "valide_par": t.valide_par, "valide_le": t.valide_le})
    return out


@app.get("/api/textes/{code}/articles")
def sommaire(code: str, date: dt.date | None = None, rl: str = Depends(role)):
    d = date or reglages().aujourd_hui()
    with session() as s:
        t = s.execute(select(Texte).where(Texte.code == code)).scalar_one_or_none()
        if not t or (t.statut_validation != "valide" and not peut(rl, "voir_non_valides")):
            raise HTTPException(404, "Texte introuvable")
        arts = s.execute(select(Article).where(Article.texte_id == t.id).order_by(Article.numero, Article.valide_du)).scalars()
        res = {}
        for a in arts:
            if a.valide_du and a.valide_du > d:
                continue
            if a.valide_au and a.valide_au <= d:
                continue
            res[a.numero] = {"numero": a.numero, "libelle": a.libelle, "section": a.section_fr, "version": a.version,
                             "modifie": a.version != "initiale", "apercu": (a.contenu_fr or a.contenu_ar or "")[:140]}
    return {"texte": code, "date": d, "articles": list(res.values())}


@app.get("/api/articles/{numero}")
def article(numero: int, texte: str = "D2014-1039", date: dt.date | None = None, rl: str = Depends(role)):
    a = lire_article(numero, date, texte, rl)
    if not a:
        raise HTTPException(404, "Article introuvable")
    return a


@app.get("/api/recherche")
def recherche(q: str = Query(min_length=2, max_length=500), date: dt.date | None = None, rl: str = Depends(role)):
    return rechercher(q, date, rl, k=8)


# --------------------------------------------------------------------------- journal et traçabilité
@app.get("/api/journal")
def journal(rl: str = Depends(role), limite: int = 100):
    _exiger(rl, "voir_journal")
    with session() as s:
        js = s.execute(select(Journal).order_by(Journal.id.desc()).limit(limite)).scalars().all()
        es = s.execute(select(Echange).order_by(Echange.id.desc()).limit(limite)).scalars().all()
        return {
            "actions": [{"id": j.id, "horodatage": j.horodatage, "role": j.role, "action": j.action, "objet": j.objet,
                         "details": j.details} for j in js],
            "echanges": [{"id": e.id, "horodatage": e.horodatage, "role": e.role, "langue": e.langue,
                          "question": e.question, "reponse": e.reponse, "outils": e.outils, "sources": e.sources,
                          "controles": e.controles, "duree_ms": e.duree_ms, "signalement": e.signalement} for e in es],
        }


class Signalement(BaseModel):
    commentaire: str = Field(max_length=1000)


@app.post("/api/echanges/{eid}/signalement")
def signaler(eid: int, sg: Signalement, rl: str = Depends(role)):
    with session() as s:
        e = s.get(Echange, eid)
        if not e:
            raise HTTPException(404, "Échange introuvable")
        e.signalement = sg.commentaire
        s.add(Journal(role=rl, action="reponse_signalee", objet=f"échange {eid}", details={"commentaire": sg.commentaire}))
    return {"ok": True}


@app.post("/api/demo/reinitialiser")
def reinitialiser(rl: str = Depends(role)):
    """Remet règles, notes simulées et étapes saisies dans leur état initial (répétitions de démonstration)."""
    _exiger(rl, "activer_regle")
    from .ingest.charger import reinitialiser_demo
    return reinitialiser_demo()


# --------------------------------------------------------------------------- documents
@app.get("/api/documents/pv_ouverture/{ref}", response_class=HTMLResponse)
def doc_pv(ref: str):
    m = M.trouver(_ref(ref))
    if not m:
        raise HTTPException(404, "Marché introuvable")
    return pv_ouverture(M.situation(m))


# --------------------------------------------------------------------------- conversation (flux SSE)
class Message(BaseModel):
    role: str
    content: str


class Demande(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    historique: list[Message] = []
    contexte: dict = {}
    session_id: str | None = None


@app.post("/api/chat")
def chat(d: Demande, rl: str = Depends(role)):
    def flux():
        for evt in repondre(d.message, [h.model_dump() for h in d.historique], rl, d.contexte, d.session_id):
            if evt["type"] == "reponse":
                # le texte vérifié est envoyé par morceaux pour un affichage fluide, puis l'événement final complet
                t = evt["texte"]
                for i in range(0, len(t), 24):
                    yield f"data: {json.dumps({'type': 'delta', 'texte': t[i:i + 24]}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps(jsonable_encoder(evt), ensure_ascii=False)}\n\n"
        yield "data: {\"type\": \"fin\"}\n\n"

    return StreamingResponse(flux(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# --------------------------------------------------------------------------- interface web compilée
_DIST = RACINE / "frontend" / "dist"
if (_DIST / "assets").exists():
    app.mount("/assets", StaticFiles(directory=_DIST / "assets"), name="assets")


@app.get("/{chemin:path}", include_in_schema=False)
def interface(chemin: str):
    f = _DIST / chemin
    if chemin and f.is_file() and _DIST in f.resolve().parents:
        return FileResponse(f)
    index = _DIST / "index.html"
    if index.exists():
        return FileResponse(index)
    return HTMLResponse("<h1>Rafik</h1><p>Interface non compilée : lancer <code>npm run build</code> dans "
                        "rafik/frontend.</p><p>API : <a href='/docs'>/docs</a></p>")
