"""Admin de Dalila : http://localhost:8001/admin

    uvicorn admin.app:app --port 8001

* Tables : lister, chercher, modifier, supprimer (zones, lots, FAQ, pages web, codes…).
  Une ligne modifiée est « verrouillée » : la reconstruction depuis afi.sql ne l'écrase plus.
  Chaque modification est écrite dans le journal (avant / après).
* PDF & OCR : ajouter ou remplacer un PDF, lancer l'OCR, voir chaque page à côté de son texte,
  corriger le texte, refaire l'OCR d'une page.
* Après chaque modification, l'index de recherche est mis à jour en arrière-plan.
"""
from __future__ import annotations

import importlib.util
import inspect
import json
import os
import re
import shutil
import unicodedata
from pathlib import Path

from fastapi import FastAPI
from sqladmin import Admin, BaseView, ModelView, expose
from sqladmin.authentication import AuthenticationBackend
from sqlalchemy import create_engine
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import FileResponse, RedirectResponse, Response

from admin import taches
from admin.modeles import (Chunk, Code, Commodite, Connaissance, Document, Gouvernorat, Journal, Lot,
                           Page, RegleZone, ServiceProximite, SourceWeb, Zone)
from donnees.reglages import chemin, config, connexion, url_sqlalchemy

ICI = Path(__file__).parent
# PaddleOCR est dans le Python de l'admin, sinon dans un autre (ocr.python, ex. .venv-ocr en 3.11) :
# Paddle n'existe pas pour Python 3.14, où tourne le reste du projet.
OCR_LOCAL = importlib.util.find_spec("paddleocr") is not None
PYTHON_OCR = (ICI.parent / config()["ocr"].get("python", "")) if config()["ocr"].get("python") else None
OCR_DISPONIBLE = OCR_LOCAL or bool(PYTHON_OCR and PYTHON_OCR.is_file())


# ---------------------------------------------------------------- outils
def journaliser(table: str, ligne_id, action: str, avant=None, apres=None, auteur: str | None = None) -> None:
    def js(d):
        return json.dumps(d, ensure_ascii=False, default=str) if d is not None else None

    with connexion() as conn:
        conn.execute("INSERT INTO dalila.journal (auteur, table_nom, ligne_id, action, avant, apres) "
                     "VALUES (%s, %s, %s, %s, %s, %s)", (auteur, table, str(ligne_id), action, js(avant), js(apres)))


def instantane(modele) -> dict:
    return {c.key: getattr(modele, c.key, None) for c in modele.__table__.columns}


async def rendre(vue: BaseView, request: Request, gabarit: str, **contexte) -> Response:
    reponse = vue.templates.TemplateResponse(request, gabarit, contexte)
    return await reponse if inspect.isawaitable(reponse) else reponse


def nom_fichier(code_zone: str, nom: str) -> str:
    base = unicodedata.normalize("NFKD", Path(nom).stem).encode("ascii", "ignore").decode()
    base = re.sub(r"[^a-zA-Z0-9]+", "-", base).strip("-").lower() or "document"
    return f"{code_zone}__{base}.pdf" if code_zone else f"{base}.pdf"


# ---------------------------------------------------------------- authentification
class Authentification(AuthenticationBackend):
    async def login(self, request: Request) -> bool:
        form = await request.form()
        ok = (form.get("username") == os.environ.get("ADMIN_USER", "admin")
              and form.get("password") == os.environ.get("ADMIN_PASSWORD", "admin"))
        if ok:
            request.session["admin"] = form.get("username")
        return ok

    async def logout(self, request: Request) -> bool:
        request.session.clear()
        return True

    async def authenticate(self, request: Request) -> bool:
        return bool(request.session.get("admin"))


# ---------------------------------------------------------------- vues des tables
class VueSuivie(ModelView):
    """Journalise, verrouille la ligne modifiée et relance l'indexation."""
    page_size = 50
    page_size_options = [25, 50, 100, 500]
    can_export = True
    reindexer = True
    verrouiller = True
    form_excluded_columns = ["maj"]

    async def on_model_change(self, data, model, is_created, request):
        if self.verrouiller and "verrouille" in model.__table__.columns and not is_created:
            data["verrouille"] = True
        request.state.avant = None if is_created else instantane(model)

    async def after_model_change(self, data, model, is_created, request):
        journaliser(model.__tablename__, self.get_ligne_id(model), "creation" if is_created else "modification",
                    getattr(request.state, "avant", None), instantane(model), request.session.get("admin"))
        if self.reindexer:
            taches.demander_reindexation()

    async def on_model_delete(self, model, request):
        request.state.avant = instantane(model)

    async def after_model_delete(self, model, request):
        journaliser(model.__tablename__, self.get_ligne_id(model), "suppression",
                    getattr(request.state, "avant", None), None, request.session.get("admin"))
        if self.reindexer:
            taches.demander_reindexation()

    def get_ligne_id(self, model):
        return ",".join(str(getattr(model, c.key)) for c in model.__table__.primary_key.columns)


class VueZone(VueSuivie, model=Zone):
    name, name_plural, icon, category = "Zone", "Zones", "fa-solid fa-industry", "Données AFI"
    column_list = [Zone.code_zone, Zone.nom_fr, Zone.nom_ar, Zone.gouvernorat, Zone.dev_regional,
                   Zone.superficie_totale_m2, Zone.prix_m2, Zone.visible_carte, Zone.verrouille]
    column_searchable_list = [Zone.nom_fr, Zone.nom_ar, Zone.code_zone]
    column_sortable_list = [Zone.code_zone, Zone.nom_fr, Zone.prix_m2, Zone.superficie_totale_m2]
    form_excluded_columns = ["maj"]


class VueLot(VueSuivie, model=Lot):
    name, name_plural, icon, category = "Lot", "Lots", "fa-solid fa-border-all", "Données AFI"
    column_list = [Lot.lot_id, Lot.code_zone, Lot.numero, Lot.superficie_m2, Lot.etat_code, Lot.etape_code,
                   Lot.attribue, Lot.verrouille]
    column_searchable_list = [Lot.numero, Lot.code_zone]
    column_sortable_list = [Lot.lot_id, Lot.code_zone, Lot.superficie_m2, Lot.etat_code]
    reindexer = False  # les lots sont lus en SQL par l'agent, pas par la recherche


class VueCode(VueSuivie, model=Code):
    name, name_plural, icon, category = "Code", "Codes (états, étapes…)", "fa-solid fa-key", "Données AFI"
    column_list = [Code.champ, Code.code, Code.libelle_fr, Code.disponible, Code.nb_lignes]
    column_sortable_list = [Code.champ, Code.code, Code.nb_lignes]
    column_searchable_list = [Code.champ, Code.libelle_fr]
    column_default_sort = [(Code.champ, False), (Code.nb_lignes, True)]
    form_excluded_columns = ["nb_lignes"]
    verrouiller = reindexer = False


class VueGouvernorat(VueSuivie, model=Gouvernorat):
    name, name_plural, icon, category = "Gouvernorat", "Gouvernorats", "fa-solid fa-map", "Données AFI"
    column_list = [Gouvernorat.id, Gouvernorat.nom_fr, Gouvernorat.nom_ar, Gouvernorat.a_verifier]
    column_default_sort = [(Gouvernorat.id, False)]
    verrouiller = False


class VueCommodite(VueSuivie, model=Commodite):
    name, name_plural, icon, category = "Commodité", "Commodités", "fa-solid fa-ship", "Données AFI"
    column_list = [Commodite.id, Commodite.code_zone, Commodite.libelle_fr, Commodite.distance, Commodite.unite]
    column_searchable_list = [Commodite.libelle_fr, Commodite.code_zone]


class VueService(VueSuivie, model=ServiceProximite):
    name, name_plural, icon, category = "Service", "Services de proximité", "fa-solid fa-hospital", "Données AFI"
    column_list = [ServiceProximite.code_zone, ServiceProximite.categorie, ServiceProximite.nom,
                   ServiceProximite.distance_km]
    column_searchable_list = [ServiceProximite.nom, ServiceProximite.categorie, ServiceProximite.code_zone]


class VueConnaissance(VueSuivie, model=Connaissance):
    name, name_plural, icon, category = "Connaissance", "FAQ / connaissances", "fa-solid fa-circle-question", "Contenus"
    column_list = [Connaissance.id, Connaissance.question, Connaissance.lang, Connaissance.actif, Connaissance.verrouille]
    column_searchable_list = [Connaissance.question, Connaissance.reponse, Connaissance.mots_cles]
    column_formatters = {Connaissance.question: lambda m, a: (m.question or "")[:120]}
    form_widget_args = {"reponse": {"rows": 14}}


class VueSource(VueSuivie, model=SourceWeb):
    name, name_plural, icon, category = "Page web", "Pages web (TIA, SICAD…)", "fa-solid fa-globe", "Contenus"
    column_list = [SourceWeb.id, SourceWeb.source, SourceWeb.titre, SourceWeb.url, SourceWeb.actif]
    column_searchable_list = [SourceWeb.titre, SourceWeb.url, SourceWeb.contenu]
    form_widget_args = {"contenu": {"rows": 20}}


class VueRegle(VueSuivie, model=RegleZone):
    name, name_plural, icon, category = "Règle", "Règles des zones", "fa-solid fa-scale-balanced", "Contenus"
    column_list = [RegleZone.code_zone, RegleZone.regle, RegleZone.valeur, RegleZone.page, RegleZone.valide]
    column_searchable_list = [RegleZone.regle, RegleZone.valeur, RegleZone.code_zone]
    verrouiller = reindexer = False


class VueChunk(VueSuivie, model=Chunk):
    name, name_plural, icon, category = "Passage", "Index (passages)", "fa-solid fa-magnifying-glass", "Index"
    can_create = False
    column_list = [Chunk.id, Chunk.origine, Chunk.code_zone, Chunk.titre, Chunk.langue, Chunk.traduction_ok]
    column_searchable_list = [Chunk.titre, Chunk.texte, Chunk.texte_fr]
    column_sortable_list = [Chunk.id, Chunk.origine, Chunk.code_zone, Chunk.traduction_ok]
    form_columns = [Chunk.texte_fr]   # seule la traduction se corrige ici ; l'original se corrige à la source
    verrouiller = False

    async def after_model_change(self, data, model, is_created, request):
        with connexion() as conn:  # traduction corrigée : vecteur à recalculer
            conn.execute("UPDATE dalila.chunks SET embedding = NULL, traduction_ok = true WHERE id = %s", (model.id,))
        await super().after_model_change(data, model, is_created, request)


class VuePage(VueSuivie, model=Page):
    name, name_plural, icon, category = "Page OCR", "Pages OCR", "fa-solid fa-file-lines", "PDF & OCR"
    can_create = False
    column_list = [Page.document, Page.numero, Page.statut, Page.confiance, Page.langue]
    column_sortable_list = [Page.numero, Page.statut, Page.confiance]
    column_searchable_list = [Page.texte_ocr, Page.texte_corrige, Page.statut]
    form_columns = [Page.texte_corrige, Page.statut]
    verrouiller = False


class VueJournal(ModelView, model=Journal):
    name, name_plural, icon, category = "Journal", "Journal des modifications", "fa-solid fa-clock-rotate-left", "Index"
    can_create = can_edit = can_delete = False
    column_list = [Journal.quand, Journal.auteur, Journal.table_nom, Journal.ligne_id, Journal.action]
    column_default_sort = [(Journal.id, True)]
    column_searchable_list = [Journal.table_nom, Journal.ligne_id, Journal.action]


# ---------------------------------------------------------------- tableau de bord
ACTIONS = {
    "reconstruire": ("Reconstruire depuis afi.sql", ["import", "remplir"]),
    "documents": ("Inventaire des PDF", ["documents"]),
    "index": ("Mettre à jour l'index", ["decoupage", "traduction", "indexation"]),
    "verifier": ("Contrôles qualité", ["verifier"]),
}


class VuePilotage(BaseView):
    name, icon = "Pilotage", "fa-solid fa-gauge"

    @expose("/pilotage", methods=["GET", "POST"])
    async def pilotage(self, request: Request):
        from donnees import pipeline

        if request.method == "POST":
            action = (await request.form()).get("action")
            if action in ACTIONS:
                titre, etapes = ACTIONS[action]
                taches.lancer(titre, lambda: [pipeline.ETAPES[e]() for e in etapes])
            return RedirectResponse("/admin/pilotage", status_code=303)
        with connexion() as conn, conn.cursor() as cur:
            cur.execute("""SELECT
                (SELECT count(*) FROM dalila.zones), (SELECT count(*) FROM dalila.lots),
                (SELECT count(*) FROM dalila.connaissances WHERE actif),
                (SELECT count(*) FROM dalila.documents WHERE statut = 'pret'),
                (SELECT count(*) FROM dalila.documents WHERE statut <> 'fichier_absent'),
                (SELECT count(*) FROM dalila.pages WHERE statut IN ('a_verifier', 'erreur')),
                (SELECT count(*) FROM dalila.chunks), (SELECT count(*) FROM dalila.chunks WHERE embedding IS NULL),
                (SELECT count(*) FROM dalila.chunks WHERE traduction_ok = false),
                (SELECT count(*) FROM dalila.codes WHERE champ = 'lot_etape' AND disponible IS NULL AND libelle_fr IS NULL),
                (SELECT count(*) FROM dalila.signalement_groupes WHERE statut IN ('alerte', 'rouvert') AND type <> 'hors_perimetre'),
                (SELECT count(*) FROM dalila.signalement_groupes WHERE statut IN ('nouveau', 'en_cours') AND type <> 'hors_perimetre')""")
            v = cur.fetchone()
        chiffres = dict(zip(["zones", "lots", "faq", "docs_prets", "docs", "pages_a_verifier", "chunks",
                             "sans_vecteur", "traductions_douteuses", "codes_inconnus", "questions_alertes",
                             "questions_nouvelles"], v))
        return await rendre(self, request, "pilotage.html", chiffres=chiffres, actions=ACTIONS,
                            taches=taches.historique, ocr_disponible=OCR_DISPONIBLE)

    @expose("/recherche", methods=["GET"])
    async def recherche(self, request: Request):
        """Tester la recherche comme le fera l'agent."""
        q = request.query_params
        resultats, erreur = [], None
        if q.get("fr"):
            try:
                from donnees.recherche import rechercher_documents

                zone = int(q["zone"]) if q.get("zone") else None
                resultats = rechercher_documents(q["fr"], q.get("orig") or None, zone)
            except Exception as exc:
                erreur = f"{type(exc).__name__}: {exc}"
        return await rendre(self, request, "recherche.html", q=q, resultats=resultats, erreur=erreur)


# ---------------------------------------------------------------- PDF & OCR
def lancer_ocr(document_id: int, pages: list[int] | None = None, forcer: bool = False):
    def travail():
        if OCR_LOCAL:
            from donnees.ocr.ocr_pdf import traiter_document

            with connexion() as conn:
                traiter_document(conn, document_id, pages, forcer)
        else:
            import subprocess

            cmd = [str(PYTHON_OCR), "-m", "donnees.ocr.ocr_pdf", "base", "--doc", str(document_id)]
            cmd += (["--pages", *map(str, pages)] if pages else []) + (["--forcer"] if forcer else [])
            env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1"}
            with subprocess.Popen(cmd, cwd=ICI.parent, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  text=True, encoding="utf-8", errors="replace", env=env) as proc:
                for ligne in proc.stdout:
                    print(ligne.rstrip())
            if proc.returncode:
                raise RuntimeError(f"OCR échoué (code {proc.returncode})")
        taches.actualiser_index()

    return taches.lancer(f"OCR document {document_id}" + (f" pages {pages}" if pages else ""), travail)


# ---------------------------------------------------------------- questions que Dalila n'a pas su traiter
TYPES_LIBELLES = {
    "information_absente": ("Information absente", "bg-orange", "ajouter une connaissance, un synonyme ou une source"),
    "document_manquant": ("Document manquant", "bg-red", "ajouter le PDF de la zone"),
    "demande_non_satisfaite": ("Demande non satisfaite", "bg-azure", "besoin à remonter à l'AFI (la donnée existe)"),
    "incompris": ("Visiteur perdu", "bg-yellow", "reformulation, synonyme ou réponse plus claire"),
    "avis_negatif": ("Avis négatif", "bg-pink", "relire la réponse donnée"),
    "hors_perimetre": ("Hors périmètre", "bg-secondary", "rien à faire (maths, météo…)"),
}
STATUTS_A_TRAITER = ("alerte", "rouvert", "nouveau", "en_cours")


class VueQuestions(BaseView):
    name, icon = "Questions à traiter", "fa-solid fa-circle-exclamation"

    @expose("/questions", methods=["GET"])
    async def liste(self, request: Request):
        vue = request.query_params.get("vue", "a_traiter")
        conditions = {"a_traiter": "statut IN ('alerte', 'rouvert', 'nouveau', 'en_cours') AND type <> 'hors_perimetre'",
                      "resolues": "statut IN ('resolu', 'ignore')",
                      "hors_perimetre": "type = 'hors_perimetre'"}.get(vue, "TRUE")
        with connexion() as conn, conn.cursor() as cur:
            cur.execute(f"""SELECT id, type, sujet, code_zone, gouvernorat, exemple, nb_questions, nb_personnes, statut,
                                   derniere, resolution FROM dalila.signalement_groupes WHERE {conditions}
                            ORDER BY (statut IN ('alerte', 'rouvert')) DESC, nb_personnes DESC, derniere DESC LIMIT 300""")
            noms = [c.name for c in cur.description]
            groupes = [dict(zip(noms, l)) for l in cur.fetchall()]
        from donnees.signalements import a_traiter

        return await rendre(self, request, "questions_liste.html", groupes=groupes, onglet=vue,
                            types=TYPES_LIBELLES, compteurs=a_traiter())

    @expose("/questions/{groupe_id:int}", methods=["GET", "POST"])
    async def groupe(self, request: Request):
        from donnees import signalements, synonymes

        gid = int(request.path_params["groupe_id"])
        message, replay = None, None
        auteur = request.session.get("admin")
        if request.method == "POST":
            form = await request.form()
            action = form.get("action")
            if action == "connaissance" and form.get("question") and form.get("reponse"):
                with connexion() as conn, conn.cursor() as cur:
                    cur.execute("SELECT greatest(100000, coalesce(max(id), 0) + 1) FROM dalila.connaissances")
                    (nouvel_id,) = cur.fetchone()
                    cur.execute("""INSERT INTO dalila.connaissances (id, question, reponse, mots_cles, lang, actif, verrouille)
                                   VALUES (%s, %s, %s, %s, 'fr', true, true)""",
                                (nouvel_id, form["question"], form["reponse"], form.get("mots_cles") or None))
                    cur.execute("UPDATE dalila.signalement_groupes SET statut = 'en_cours', resolution = %s WHERE id = %s",
                                (f"connaissance #{nouvel_id} ajoutée", gid))
                journaliser("connaissances", nouvel_id, "creation", apres=dict(form), auteur=auteur)
                taches.demander_reindexation()
                message = (f"Connaissance #{nouvel_id} ajoutée. L'index se met à jour (voir Pilotage) ; "
                           "rejouez ensuite les questions pour vérifier.")
            elif action == "synonyme" and form.get("forme") and form.get("terme"):
                synonymes.ajouter(form["forme"], form["terme"], form.get("concept") or None, form.get("langue") or None)
                with connexion() as conn:
                    conn.execute("UPDATE dalila.signalement_groupes SET statut = 'en_cours', resolution = %s WHERE id = %s",
                                 (f"synonyme « {form['forme']} » → « {form['terme']} »", gid))
                journaliser("synonymes", form["forme"], "creation", apres=dict(form), auteur=auteur)
                message = f"Synonyme « {form['forme']} » → « {form['terme']} » ajouté. Rejouez les questions pour vérifier."
            elif action == "rejouer":
                replay = await run_in_threadpool(signalements.rejouer, gid)
                ok = sum(r["verdict"] == "pertinent" for r in replay)
                message = f"{ok} question(s) sur {len(replay)} trouvent maintenant une source pertinente."
            elif action == "resolu":
                ids = [int(x) for x in form.getlist("attendu") if str(x).isdigit()]
                signalements.resoudre(gid, form.get("resolution") or "résolu dans l'admin",
                                      attendu={"chunk_ids": ids} if ids else None)
                journaliser("signalement_groupes", gid, "resolution", apres=dict(form), auteur=auteur)
                message = "Groupe résolu." + (" Ses questions sont ajoutées aux tests de non-régression." if ids else "")
            elif action in ("ignorer", "hors_perimetre"):
                with connexion() as conn:
                    if action == "hors_perimetre":
                        conn.execute("UPDATE dalila.signalement_groupes SET type = 'hors_perimetre' WHERE id = %s", (gid,))
                signalements.resoudre(gid, form.get("resolution") or ("hors périmètre" if action == "hors_perimetre" else "ignoré"),
                                      statut="ignore")
                journaliser("signalement_groupes", gid, action, auteur=auteur)
                message = "Groupe classé."
            elif action == "rouvrir":
                with connexion() as conn:
                    conn.execute("UPDATE dalila.signalement_groupes SET statut = 'nouveau', resolu_le = NULL WHERE id = %s", (gid,))
                message = "Groupe rouvert."
        with connexion() as conn, conn.cursor() as cur:
            cur.execute("""SELECT id, type, sujet, code_zone, gouvernorat, exemple, nb_questions, nb_personnes, statut,
                                  resolution, premiere, derniere FROM dalila.signalement_groupes WHERE id = %s""", (gid,))
            ligne = cur.fetchone()
            if ligne is None:
                return RedirectResponse("/admin/questions", status_code=303)
            g = dict(zip([c.name for c in cur.description], ligne))
            cur.execute("""SELECT question, question_fr, lang, confiance, passages, details, cree
                           FROM dalila.signalements WHERE groupe_id = %s ORDER BY cree DESC LIMIT 100""", (gid,))
            questions = [dict(zip([c.name for c in cur.description], l)) for l in cur.fetchall()]
            ids = sorted({p["id"] for q in questions for p in (q["passages"] or []) if p.get("id")})
            cur.execute("""SELECT id, origine, origine_id, page_debut, titre FROM dalila.chunks WHERE id = ANY(%s)""", (ids,))
            liens = {}
            for cid, origine, oid, page, titre in cur.fetchall():
                if origine == "cahier_charges":
                    liens[cid] = f"/admin/pdf/{oid}/page/{page}"
                elif origine == "connaissance":
                    liens[cid] = f"/admin/connaissance/edit/{oid}"
            cur.execute("""SELECT id, nom_original, fichier FROM dalila.documents
                           WHERE code_zone = %s AND statut = 'fichier_absent'""", (g["code_zone"],))
            absents = [dict(zip(["id", "nom", "fichier"], l)) for l in cur.fetchall()]
        return await rendre(self, request, "question_groupe.html", g=g, questions=questions, liens=liens,
                            absents=absents, types=TYPES_LIBELLES, message=message, replay=replay)


class VuePdf(BaseView):
    name, icon = "PDF & OCR", "fa-solid fa-file-pdf"

    @expose("/pdf", methods=["GET", "POST"])
    async def liste(self, request: Request):
        message = None
        if request.method == "POST":
            message = await self._televerser(request)
        with connexion() as conn, conn.cursor() as cur:
            cur.execute("""SELECT d.id, d.code_zone, z.nom_fr, d.type, d.nom_original, d.nb_pages, d.langues_ocr,
                                  d.statut, d.actif, count(p.id) FILTER (WHERE p.statut IN ('fait','corrige')),
                                  count(p.id) FILTER (WHERE p.statut IN ('a_verifier','erreur')),
                                  round(avg(p.confiance)::numeric, 3)
                           FROM dalila.documents d LEFT JOIN dalila.zones z ON z.code_zone = d.code_zone
                           LEFT JOIN dalila.pages p ON p.document_id = d.id
                           GROUP BY d.id, z.nom_fr ORDER BY (d.statut = 'fichier_absent'), d.code_zone""")
            noms = ["id", "code_zone", "zone", "type", "nom", "nb_pages", "langues", "statut", "actif",
                    "pages_ok", "pages_douteuses", "confiance"]
            docs = [dict(zip(noms, l)) for l in cur.fetchall()]
        return await rendre(self, request, "pdf_liste.html", docs=docs, message=message,
                            ocr_disponible=OCR_DISPONIBLE)

    async def _televerser(self, request: Request) -> str:
        from donnees.documents import enregistrer

        form = await request.form()
        fichier = form.get("fichier")
        if not fichier or not getattr(fichier, "filename", ""):
            return "Aucun fichier choisi."
        if not fichier.filename.lower().endswith(".pdf"):
            return "Seuls les PDF sont acceptés."
        type_doc = form.get("type") or "cahier_charges"
        remplace = form.get("remplace")
        with connexion() as conn, conn.cursor() as cur:
            if remplace:
                cur.execute("SELECT fichier FROM dalila.documents WHERE id = %s", (int(remplace),))
                relatif = cur.fetchone()[0]
            else:
                relatif = f"{type_doc}/{nom_fichier(form.get('code_zone', ''), fichier.filename)}"
            cible = chemin("pdf") / relatif
            cible.parent.mkdir(parents=True, exist_ok=True)
            with cible.open("wb") as f:
                shutil.copyfileobj(fichier.file, f)
            doc_id = enregistrer(cible, cur, type_doc, fichier.filename)
            if form.get("code_zone"):
                cur.execute("UPDATE dalila.documents SET code_zone = %s WHERE id = %s",
                            (int(form["code_zone"]), doc_id))
            if form.get("langues"):
                cur.execute("UPDATE dalila.documents SET langues_ocr = %s WHERE id = %s", (form["langues"], doc_id))
        journaliser("documents", doc_id, "remplacement" if remplace else "creation",
                    apres={"fichier": relatif, "nom": fichier.filename}, auteur=request.session.get("admin"))
        if OCR_DISPONIBLE and form.get("ocr"):
            lancer_ocr(doc_id)
            return f"Document {doc_id} enregistré, OCR lancé."
        return f"Document {doc_id} enregistré."

    @expose("/pdf/{doc_id:int}", methods=["GET", "POST"])
    async def document(self, request: Request):
        doc_id = request.path_params["doc_id"]
        if request.method == "POST":
            form = await request.form()
            action = form.get("action")
            with connexion() as conn:
                if action == "ocr":
                    lancer_ocr(doc_id)
                elif action == "ocr_tout":
                    lancer_ocr(doc_id, forcer=True)
                elif action == "langues":
                    conn.execute("UPDATE dalila.documents SET langues_ocr = %s WHERE id = %s",
                                 (form.get("langues"), doc_id))
                elif action == "basculer":
                    conn.execute("UPDATE dalila.documents SET actif = NOT actif WHERE id = %s", (doc_id,))
                    taches.demander_reindexation()
                elif action == "supprimer":
                    return self._supprimer(conn, doc_id, request)
            journaliser("documents", doc_id, action or "?", apres=dict(form), auteur=request.session.get("admin"))
            return RedirectResponse(f"/admin/pdf/{doc_id}", status_code=303)
        with connexion() as conn, conn.cursor() as cur:
            cur.execute("SELECT id, code_zone, type, fichier, nom_original, nb_pages, langues_ocr, statut, actif, "
                        "url_publique FROM dalila.documents WHERE id = %s", (doc_id,))
            noms = [c.name for c in cur.description]
            doc = dict(zip(noms, cur.fetchone()))
            cur.execute("SELECT numero, statut, confiance, langue, image, length(coalesce(texte_corrige, texte_ocr)) "
                        "FROM dalila.pages WHERE document_id = %s ORDER BY numero", (doc_id,))
            pages = {n: dict(statut=s, confiance=c, langue=l, image=i, longueur=lg)
                     for n, s, c, l, i, lg in cur.fetchall()}
            cur.execute("SELECT regle, valeur, page, valide FROM dalila.regles_zone WHERE document_id = %s", (doc_id,))
            regles = cur.fetchall()
        return await rendre(self, request, "pdf_document.html", doc=doc, pages=pages, regles=regles,
                            ocr_disponible=OCR_DISPONIBLE, seuil=config()["ocr"]["seuil_confiance"])

    def _supprimer(self, conn, doc_id: int, request: Request):
        """Supprime le document de la base ; le PDF part dans donnees/pdf/_corbeille (récupérable)."""
        cur = conn.execute("SELECT fichier FROM dalila.documents WHERE id = %s", (doc_id,))
        (relatif,) = cur.fetchone()
        source = chemin("pdf") / relatif
        if source.exists():
            corbeille = chemin("pdf") / "_corbeille"
            corbeille.mkdir(exist_ok=True)
            shutil.move(str(source), corbeille / source.name)
        conn.execute("DELETE FROM dalila.chunks WHERE origine = 'cahier_charges' AND origine_id = %s", (doc_id,))
        conn.execute("DELETE FROM dalila.documents WHERE id = %s", (doc_id,))
        conn.commit()
        journaliser("documents", doc_id, "suppression", avant={"fichier": relatif}, auteur=request.session.get("admin"))
        return RedirectResponse("/admin/pdf", status_code=303)

    @expose("/pdf/{doc_id:int}/page/{numero:int}", methods=["GET", "POST"])
    async def page(self, request: Request):
        doc_id, numero = request.path_params["doc_id"], request.path_params["numero"]
        message = None
        if request.method == "POST":
            form = await request.form()
            if form.get("action") == "enregistrer":
                with connexion() as conn:
                    avant = conn.execute("SELECT texte_corrige, texte_ocr FROM dalila.pages WHERE document_id = %s "
                                         "AND numero = %s", (doc_id, numero)).fetchone()
                    # la page peut ne jamais être passée à l'OCR : on la crée (saisie manuelle)
                    conn.execute("""INSERT INTO dalila.pages (document_id, numero, texte_corrige, statut, moteur)
                                    VALUES (%s, %s, %s, 'corrige', 'manuel')
                                    ON CONFLICT (document_id, numero) DO UPDATE SET
                                      texte_corrige = excluded.texte_corrige, statut = 'corrige', maj = now()""",
                                 (doc_id, numero, form.get("texte")))
                journaliser("pages", f"{doc_id}:{numero}", "correction",
                            {"texte": avant[0] or avant[1]} if avant else None, {"texte": form.get("texte")},
                            request.session.get("admin"))
                with connexion() as conn:
                    from donnees.ocr.ocr_pdf import maj_statut_document

                    maj_statut_document(conn.cursor(), doc_id)
                taches.demander_reindexation()
                message = "Texte enregistré. L'index se met à jour en arrière-plan."
            elif form.get("action") == "annuler_correction":
                with connexion() as conn:
                    conn.execute("UPDATE dalila.pages SET texte_corrige = NULL, statut = CASE WHEN confiance >= %s "
                                 "THEN 'fait' ELSE 'a_verifier' END WHERE document_id = %s AND numero = %s",
                                 (config()["ocr"]["seuil_confiance"], doc_id, numero))
                taches.demander_reindexation()
                message = "Correction annulée : retour au texte OCR."
            elif form.get("action") == "refaire" and OCR_DISPONIBLE:
                lancer_ocr(doc_id, [numero], forcer=True)
                message = "OCR de la page relancé (voir Pilotage)."
            elif form.get("action") == "valider":
                with connexion() as conn:
                    conn.execute("UPDATE dalila.pages SET statut = 'fait' WHERE document_id = %s AND numero = %s",
                                 (doc_id, numero))
                    from donnees.ocr.ocr_pdf import maj_statut_document

                    maj_statut_document(conn.cursor(), doc_id)
                message = "Page validée."
        with connexion() as conn, conn.cursor() as cur:
            cur.execute("SELECT nb_pages, nom_original, sha256, fichier FROM dalila.documents WHERE id = %s",
                        (doc_id,))
            nb_pages, nom, sha, relatif = cur.fetchone()
            cur.execute("SELECT texte_ocr, texte_corrige, confiance, statut, langue, moteur, erreur, image "
                        "FROM dalila.pages WHERE document_id = %s AND numero = %s", (doc_id, numero))
            ligne = cur.fetchone()
        noms = ["texte_ocr", "texte_corrige", "confiance", "statut", "langue", "moteur", "erreur", "image"]
        page = dict(zip(noms, ligne)) if ligne else {}
        image_absente = not page.get("image") or not (chemin("ocr") / page["image"]).exists()
        if image_absente and sha and (chemin("pdf") / relatif).exists():
            # page jamais passée à l'OCR : on affiche quand même son image
            from donnees.ocr.ocr_pdf import dossier_ocr, rendre_page

            image = rendre_page(chemin("pdf") / relatif, numero, sha, config()["ocr"]["dpi"])
            page["image"] = image.relative_to(dossier_ocr()).as_posix()
        return await rendre(self, request, "pdf_page.html", doc_id=doc_id, numero=numero, nb_pages=nb_pages,
                            nom=nom, page=page, message=message, ocr_disponible=OCR_DISPONIBLE)

    @expose("/fichiers/{genre:str}/{chemin_fichier:path}", methods=["GET"])
    async def fichier(self, request: Request):
        """Images des pages et PDF, servis seulement aux admins connectés."""
        racine = {"ocr": chemin("ocr"), "pdf": chemin("pdf")}.get(request.path_params["genre"])
        if racine is None:
            return Response(status_code=404)
        cible = (racine / request.path_params["chemin_fichier"]).resolve()
        if not cible.is_file() or racine.resolve() not in cible.parents:
            return Response(status_code=404)
        return FileResponse(cible)


# ---------------------------------------------------------------- application
app = FastAPI(title="Dalila · Admin")
moteur_sql = create_engine(url_sqlalchemy(), pool_pre_ping=True)
admin = Admin(app, moteur_sql, title="Dalila · Admin", base_url="/admin", templates_dir=str(ICI / "gabarits"),
              authentication_backend=Authentification(secret_key=os.environ.get("ADMIN_SECRET", "a-changer")))

for vue in (VuePilotage, VueQuestions, VuePdf, VueZone, VueLot, VueCode, VueGouvernorat, VueCommodite, VueService,
            VueConnaissance, VueSource, VueRegle, VuePage, VueChunk, VueJournal):
    admin.add_view(vue)


@app.get("/")
def accueil():
    return RedirectResponse("/admin/pilotage")
