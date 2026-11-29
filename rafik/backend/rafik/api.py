"""API HTTP de Rafik (FastAPI) + service de l'interface web compilée.

Lancer :  uvicorn rafik.api:app --port 8010
Le rôle de démonstration est transmis par l'en-tête X-Rafik-Role (agent_marches, dg, admin_juridique).
"""
from __future__ import annotations

import datetime as dt
import json
import re

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import select, text

from . import admin_acces, comptes, donnees, exports, llm, vues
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


def role(request: Request, x_rafik_role: str | None = Header(default=None)) -> str:
    """Rôle de travail : un des rôles attribués à l'utilisateur connecté (choisi par l'en-tête X-Rafik-Role).
    Un rôle non attribué n'est jamais accepté : le premier rôle de l'utilisateur est alors utilisé."""
    u = getattr(request.state, "utilisateur", None)
    if u is None:  # connexion désactivée (tests, démonstration hors réseau) : ancien comportement
        return role_valide(x_rafik_role)
    return x_rafik_role if x_rafik_role in u["roles"] else u["roles"][0]


# chemins accessibles sans session employé (les routes /api/admin ont leur propre accès)
_PUBLICS = ("/api/auth/", "/api/admin/")


@app.middleware("http")
async def _acces(request: Request, suivant):
    chemin = request.url.path
    if chemin.startswith("/api/") and not chemin.startswith(_PUBLICS) and reglages().auth_active:
        jeton = request.headers.get("x-rafik-jeton") or request.query_params.get("jeton")
        u = comptes.lire_jeton(jeton)
        if not u:
            return JSONResponse(status_code=401, content={"detail": "Session expirée ou absente : reconnectez-vous."})
        request.state.utilisateur = u
    return await suivant(request)


# --------------------------------------------------------------------------- comptes des employés
class Identifiants(BaseModel):
    nom: str = Field(max_length=80)
    mot_de_passe: str = Field(max_length=200)


class DemandeAcces(Identifiants):
    service: str | None = Field(default=None, max_length=120)
    motif: str | None = Field(default=None, max_length=300)


def _erreur_compte(e: comptes.ErreurCompte):
    raise HTTPException(e.code, str(e))


@app.get("/api/auth/etat")
def auth_etat():
    return {"connexion_obligatoire": reglages().auth_active,
            "roles": {k: {"libelle": v["libelle"], "libelle_ar": v["libelle_ar"], "description": v["description"],
                          "droits": {d: x for d, x in v.items() if isinstance(x, bool)}}
                      for k, v in ROLES.items()}}


@app.post("/api/auth/demande")
def auth_demande(d: DemandeAcces):
    try:
        u = comptes.demander_acces(d.nom, d.mot_de_passe, d.service, d.motif)
    except comptes.ErreurCompte as e:
        _erreur_compte(e)
    return {"statut": u["statut"], "nom": u["nom"]}


@app.post("/api/auth/connexion")
def auth_connexion(d: Identifiants, request: Request):
    try:
        return comptes.connecter(d.nom, d.mot_de_passe, request.client.host if request.client else "local")
    except comptes.ErreurCompte as e:
        _erreur_compte(e)


@app.get("/api/moi")
def moi(request: Request, rl: str = Depends(role)):
    u = getattr(request.state, "utilisateur", None)
    return {"utilisateur": u, "role_actif": rl,
            "droits": {k: v for k, v in ROLES[rl].items() if isinstance(v, bool)}}


class ChangementMdp(BaseModel):
    ancien: str = Field(max_length=200)
    nouveau: str = Field(max_length=200)


@app.post("/api/moi/mot-de-passe")
def moi_mdp(c: ChangementMdp, request: Request):
    u = getattr(request.state, "utilisateur", None)
    if not u:
        raise HTTPException(400, "Connexion désactivée.")
    try:
        comptes.changer_mdp(u["id"], c.ancien, c.nouveau)
    except comptes.ErreurCompte as e:
        _erreur_compte(e)
    return {"ok": True}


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
            "modele_llm": r.modele_llm, "modele_vecteurs": r.modele_vecteurs,
            "version_donnees": donnees.version_donnees(), "jeux": donnees.etat_public()}


@app.get("/api/version-donnees")
def version_des_donnees():
    """Interrogée régulièrement par l'interface : un changement signale un import ou une modification Admin."""
    return {"version_donnees": donnees.version_donnees(), "jeux": donnees.etat_public()}


@app.on_event("startup")
def _amorcer_jeux():
    try:
        donnees.amorcer()
    except Exception as e:  # noqa: BLE001 - l'API démarre même si un fichier de configuration manque
        print(f"[rafik] jeux de données non amorcés : {e}")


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


# --------------------------------------------------------------------------- vues de pilotage (données réelles)
@app.get("/api/tableau-afi")
def tableau_afi():
    return vues.tableau_afi()


@app.get("/api/plan")
def plan_previsionnel():
    return vues.plan_previsionnel()


@app.get("/api/analytique")
def analytique(simules: bool = False):
    return vues.analytique(simules)


# --------------------------------------------------------------------------- espace Admin des données
_ERREURS_DONNEES = (donnees.ErreurDonnees, donnees.ErreurFichier)


class Connexion(BaseModel):
    mot_de_passe: str = Field(max_length=200)
    nom: str = Field(default="", max_length=60)


@app.get("/api/admin/etat")
def admin_etat():
    return {"actif": admin_acces.actif()}


@app.post("/api/admin/connexion")
def admin_connexion(c: Connexion, request: Request):
    return admin_acces.connecter(c.mot_de_passe, c.nom, request.client.host if request.client else "local")


@app.get("/api/admin/jeux")
def admin_jeux(_: str = Depends(admin_acces.admin)):
    return donnees.liste()


@app.get("/api/admin/jeux/{code}/historique")
def admin_historique(code: str, _: str = Depends(admin_acces.admin)):
    return donnees.historique(code)


@app.post("/api/admin/jeux/{code}/analyser")
async def admin_analyser(code: str, request: Request, x_nom_fichier: str = Header(default="fichier.xlsx"),
                         _: str = Depends(admin_acces.admin)):
    """Corps de la requête = le fichier (.xlsx ou .csv). Rien n'est modifié : renvoie l'aperçu des écarts."""
    from urllib.parse import unquote
    try:
        return donnees.analyser(code, await request.body(), unquote(x_nom_fichier))
    except _ERREURS_DONNEES as e:
        raise HTTPException(422, str(e)) from e


class Application(BaseModel):
    jeton: str
    commentaire: str | None = Field(default=None, max_length=500)


@app.post("/api/admin/jeux/{code}/appliquer")
def admin_appliquer(code: str, a: Application, nom: str = Depends(admin_acces.admin)):
    try:
        return donnees.appliquer(a.jeton, nom, a.commentaire)
    except _ERREURS_DONNEES as e:
        raise HTTPException(422, str(e)) from e


@app.post("/api/admin/jeux/{code}/restaurer/{version}")
def admin_restaurer(code: str, version: int, nom: str = Depends(admin_acces.admin)):
    try:
        return donnees.restaurer(code, version, nom)
    except _ERREURS_DONNEES as e:
        raise HTTPException(422, str(e)) from e


@app.get("/api/admin/jeux/{code}/export")
def admin_export(code: str, format: str = "xlsx", version: int | None = None,  # noqa: A002
                 _: str = Depends(admin_acces.admin)):
    try:
        contenu, nom, type_ = donnees.exporter(code, "csv" if format == "csv" else "xlsx", version)
    except _ERREURS_DONNEES as e:
        raise HTTPException(422, str(e)) from e
    return Response(contenu, media_type=type_, headers={"Content-Disposition": f'attachment; filename="{nom}"'})


@app.get("/api/admin/jeux/{code}/lignes")
def admin_lignes(code: str, _: str = Depends(admin_acces.admin)):
    structure, grilles, version = donnees.structure_et_lignes(code)
    if not structure:
        raise HTTPException(404, "Aucune version active.")
    return {"version": version, "feuilles": structure["feuilles"],
            "lignes": {f: [{"ligne": r, "valeurs": v} for r, v in sorted(g.items())] for f, g in grilles.items()}}


class Modification(BaseModel):
    feuille: str
    valeurs: dict
    commentaire: str | None = Field(default=None, max_length=500)


@app.patch("/api/admin/jeux/{code}/lignes/{ligne}")
def admin_modifier(code: str, ligne: int, m: Modification, nom: str = Depends(admin_acces.admin)):
    try:
        return donnees.modifier_ligne(code, m.feuille, ligne, m.valeurs, nom, m.commentaire)
    except _ERREURS_DONNEES as e:
        raise HTTPException(422, str(e)) from e


@app.post("/api/admin/jeux/{code}/lignes")
def admin_ajouter(code: str, m: Modification, nom: str = Depends(admin_acces.admin)):
    try:
        return donnees.ajouter_ligne(code, m.feuille, m.valeurs, nom, m.commentaire)
    except _ERREURS_DONNEES as e:
        raise HTTPException(422, str(e)) from e


@app.delete("/api/admin/jeux/{code}/lignes/{ligne}")
def admin_supprimer(code: str, ligne: int, feuille: str, nom: str = Depends(admin_acces.admin)):
    try:
        return donnees.supprimer_ligne(code, feuille, ligne, nom)
    except _ERREURS_DONNEES as e:
        raise HTTPException(422, str(e)) from e


class Decision(BaseModel):
    roles: list[str] = []
    note: str | None = Field(default=None, max_length=300)
    mot_de_passe: str | None = Field(default=None, max_length=200)


class NouveauCompte(DemandeAcces):
    roles: list[str]


@app.get("/api/admin/utilisateurs")
def admin_utilisateurs(_: str = Depends(admin_acces.admin)):
    return {"utilisateurs": comptes.lister(),
            "roles": {k: {"libelle": v["libelle"], "libelle_ar": v["libelle_ar"], "description": v["description"]}
                      for k, v in ROLES.items()}}


@app.post("/api/admin/utilisateurs")
def admin_creer_utilisateur(d: NouveauCompte, nom: str = Depends(admin_acces.admin)):
    try:
        return comptes.creer_par_admin(d.nom, d.mot_de_passe, d.roles, nom, d.service)
    except comptes.ErreurCompte as e:
        _erreur_compte(e)


@app.post("/api/admin/utilisateurs/{uid}/{action}")
def admin_decider(uid: int, action: str, d: Decision, nom: str = Depends(admin_acces.admin)):
    try:
        return comptes.decider(uid, action, nom, d.roles, d.note, d.mot_de_passe)
    except comptes.ErreurCompte as e:
        _erreur_compte(e)


@app.get("/api/admin/journal")
def admin_journal(_: str = Depends(admin_acces.admin), limite: int = 100):
    with session() as s:
        js = s.execute(select(Journal).where(Journal.action.like("donnees_%") | Journal.action.like("acces_%"))
                       .order_by(Journal.id.desc())
                       .limit(limite)).scalars().all()
        return [{"id": j.id, "horodatage": j.horodatage, "action": j.action, "objet": j.objet, "details": j.details}
                for j in js]


# --------------------------------------------------------------------------- documents
@app.get("/api/documents/pv_ouverture/{ref}/word")
def doc_pv_word(ref: str):
    """Projet de PV au format Word (.docx), modifiable par la commission ; toujours marqué « PROJET À VALIDER »."""
    m = M.trouver(_ref(ref))
    if not m:
        raise HTTPException(404, "Marché introuvable")
    nom = f"PROJET_PV_ouverture_{m['reference'].replace('/', '-')}.docx"
    return Response(exports.pv_ouverture_docx(M.situation(m)), headers={"Content-Disposition": f'attachment; filename="{nom}"'},
                    media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document")


class DemandeExport(BaseModel):
    titre: str = Field(max_length=120)
    colonnes: list[str] = Field(max_length=80)
    lignes: list[list] = Field(max_length=20000)
    filtre: str | None = Field(default=None, max_length=500)


@app.post("/api/export/xlsx")
def export_excel(d: DemandeExport, request: Request):
    """Exporte en Excel la vue affichée (colonnes, lignes filtrées, triées, sélectionnées) envoyée par l'interface."""
    u = getattr(request.state, "utilisateur", None)
    contenu = exports.export_xlsx(d.titre, d.colonnes, d.lignes, d.filtre, u["nom"] if u else None)
    import unicodedata
    from urllib.parse import quote
    base = re.sub(r"[^\w-]+", "_", d.titre)[:60] + f"_{dt.date.today():%Y%m%d}.xlsx"
    ascii_ = unicodedata.normalize("NFKD", base).encode("ascii", "ignore").decode() or "export.xlsx"
    return Response(contenu, headers={"Content-Disposition": f"attachment; filename=\"{ascii_}\"; filename*=UTF-8''{quote(base)}"},
                    media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@app.get("/api/notifications")
def liste_notifications(rl: str = Depends(role)):
    return exports.notifications(rl)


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
