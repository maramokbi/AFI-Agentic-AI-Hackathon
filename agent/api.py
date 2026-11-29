"""API de Dalila : POST /carte/chatbot (format de contracts.md).

Chaîne de la tâche I1 : normaliser() de P1 → agent (L3) → rediger() de P1.
Tant que les fichiers de P1 n'existent pas, les deux fonctions sont simulées par un
passage direct : la question et la réponse restent telles quelles.

Lancement : uvicorn agent.api:app --reload --port 8000
Test      : http://localhost:8000/docs
"""

import collections
import time
import contextlib
import itertools
import logging
import re
import threading
from typing import Any, Literal, Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from agent import agent, chrono

# Journal de l'API (préchauffage, durées) : visible dans la console d'uvicorn.
journal = logging.getLogger("dalila")
if not journal.handlers:
    _sortie = logging.StreamHandler()
    _sortie.setFormatter(logging.Formatter("%(asctime)s dalila %(levelname)s %(message)s", "%H:%M:%S"))
    journal.addHandler(_sortie)
    journal.setLevel(logging.INFO)
    journal.propagate = False

# Les 8 langues du cahier des charges (les mêmes que dans config.yaml).
Langue = Literal["tn", "fr", "en", "ar", "dz", "ly", "de", "tr"]

# --- Fonctions de P1 : les vraies si elles sont là, sinon une simulation -------------------

try:
    from langue.normaliser import normaliser, question_de_suite   # P1, tâche L1
    NORMALISER_SIMULE = False
except ImportError:
    NORMALISER_SIMULE = True

    def question_de_suite(message: str, historique: list) -> Optional[str]:
        return None

    def normaliser(texte: str, use_llm: bool = True) -> dict:
        """Simulation : la question est supposée déjà en français."""
        return {"lang": None, "ecriture": "latin", "question_fr": texte, "concepts": []}

try:
    from langue.rediger import choix_en_francais, rediger   # P1, tâche T1
    REDIGER_SIMULE = False
except ImportError:
    REDIGER_SIMULE = True

    def choix_en_francais(message: str) -> tuple[str, Optional[str]]:
        return message, None

    def rediger(message_fr: str, lang: str, ecriture: str) -> str:
        """Simulation : la réponse reste en français."""
        return message_fr


# --- Couche données de P2 : suivi des questions, si elle est installée ---------------------

try:
    from donnees.outils_agent import contexte_question   # signale à l'admin un visiteur perdu
except ImportError:
    contexte_question = None


class MessageHistorique(BaseModel):
    """Un message déjà échangé : qui parle (role) et ce qui est dit (content)."""

    role: str
    content: str


class Demande(BaseModel):
    """Ce que le widget envoie à l'agent."""

    message: str = Field(..., max_length=500)
    history: list[MessageHistorique] = Field(default_factory=list, max_length=20)
    lang: Langue = "fr"
    contexte: dict[str, Any] = Field(default_factory=dict)


class Reponse(BaseModel):
    """Ce que l'agent renvoie au widget."""

    message: str
    log_id: int
    source: str
    action: Optional[dict[str, Any]] = None
    lang: Langue


app = FastAPI(title="Dalila - Agent IA AFI", version="0.2.0")

# CORS : autorise le widget de P4, servi depuis une autre adresse, à appeler l'API.
app.add_middleware(
    CORSMiddleware,
    # Pages servies depuis ce poste seulement (site local, widget voix), quel que soit le port.
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_methods=["*"],
    allow_headers=["*"],
)

_numero_journal = itertools.count(1)

# Dernières réponses données (log_id → question, réponse, langue) : un avis « pas utile » envoyé
# par la page retrouve ainsi la question à laquelle il se rapporte (audit du 28/11 : l'admin
# recevait « Réponse n° 12 jugée pas utile », sans la question).
REPONSES_RECENTES: "collections.OrderedDict[int, dict]" = collections.OrderedDict()
REPONSES_GARDEES = 2000
_verrou_reponses = threading.Lock()


def _retenir(log_id: int, question: str, reponse: "Reponse") -> None:
    with _verrou_reponses:
        REPONSES_RECENTES[log_id] = {"question": question, "reponse": reponse.message,
                                     "lang": reponse.lang, "source": reponse.source}
        while len(REPONSES_RECENTES) > REPONSES_GARDEES:
            REPONSES_RECENTES.popitem(last=False)


def reponse_retenue(log_id: Any) -> Optional[dict]:
    """Question et réponse d'un log_id récent, ou None (trop ancien, ou API redémarrée)."""
    try:
        return REPONSES_RECENTES.get(int(log_id))
    except (TypeError, ValueError):
        return None

# Un simple bonjour reçoit le message d'accueil, sans appeler le modèle.
_SALUTATION = re.compile(
    r"(?:bonjour|bonsoir|salut|coucou|hello|hi|hey|good (?:morning|evening)|salam|salem|"
    r"3?aslema|ahla|marhba|hallo|guten tag|merhaba|selam|مرحبا|أهلا|اهلا|عسلامة|السلام عليكم)"
    r"(?:\s+dalila)?[\s!.,؟?]*", re.I)


PRECHAUFFAGE = {"termine": False}


def _prechauffer() -> None:
    """Charge les noms de lieux, le modèle de recherche de P2 s'il est installé, puis Qwen :
    sans cela, la première question est lente. /health dit quand c'est terminé.

    La recherche passe avant Qwen : elle sert à la voie rapide, et sur un PC de 16 Go, charger
    bge-m3 quand Qwen occupe déjà la mémoire faisait planter l'API (vu le 28/11).
    """
    try:
        from donnees.entites import resoudre_lieux
        resoudre_lieux("préchauffage")
    except Exception as erreur:
        journal.warning("noms de lieux non chargés : %s", erreur)
    try:   # ontologie (rdflib) : 0,4 s de chargement et 0,25 s pour la première requête, une seule fois
        from ontologie import requetes
        requetes.graphe()
        requetes.secteur("Secteur:Peche")
    except Exception as erreur:
        journal.warning("ontologie non chargée : %s", erreur)
    if agent.RECHERCHE_DOCUMENTS:
        try:
            from donnees.recherche import prechauffer
            prechauffer()
        except Exception as erreur:
            journal.warning("préchauffage de la recherche dans les documents échoué : %s", erreur)
        try:   # vecteurs des exemples d'intentions (routeur sémantique), ~8 s une fois
            from agent.intentions import prechauffer as prechauffer_intentions
            prechauffer_intentions()
        except Exception as erreur:
            journal.warning("routeur sémantique indisponible : %s", erreur)
    if not agent.prechauffer():
        journal.warning("Ollama ne répond pas : les questions complexes passeront en mode dégradé.")
    PRECHAUFFAGE["termine"] = True
    journal.info("préchauffage terminé")


@app.on_event("startup")
def demarrage() -> None:
    if not agent.RECHERCHE_DOCUMENTS:
        journal.warning("RECHERCHE DANS LES DOCUMENTS DÉSACTIVÉE : sentence-transformers n'est pas installé "
                        "(pip install -r requirements.txt). Dalila ne citera ni la FAQ ni les cahiers des charges.")
    threading.Thread(target=_prechauffer, daemon=True).start()   # sans retarder le démarrage


def _base_joignable() -> bool:
    """SELECT 1 sur la base de P2 ; False si elle est arrêtée ou absente."""
    if not agent.SUR_BASE:
        return False
    try:
        return agent.outils._lignes("SELECT 1 AS ok")[0]["ok"] == 1
    except Exception:
        return False


class RequeteSparql(BaseModel):
    """Requête SPARQL de lecture (SELECT ou ASK) sur l'ontologie ; préfixes dal:, skos:... ajoutés."""

    requete: str = Field(..., max_length=4000)


@app.get("/ontologie")
def ontologie():
    """L'ontologie de Dalila en Turtle (OWL/RDF) : concepts, formes en 8 langues, zones, services."""
    from fastapi.responses import FileResponse, PlainTextResponse

    from ontologie.generer import FICHIER
    if not FICHIER.exists():
        return PlainTextResponse("Ontologie non générée : python -m ontologie.generer", status_code=404)
    return FileResponse(FICHIER, media_type="text/turtle; charset=utf-8", filename="dalila.ttl")


@app.post("/ontologie/sparql")
def ontologie_sparql(demande: RequeteSparql) -> dict[str, Any]:
    """Résultats d'une requête SELECT/ASK (500 lignes au plus). Toute écriture est refusée."""
    from fastapi import HTTPException

    from ontologie.requetes import sparql
    try:
        return {"resultats": sparql(demande.requete)}
    except ValueError as erreur:
        raise HTTPException(status_code=400, detail=str(erreur))
    except Exception as erreur:   # requête mal écrite
        raise HTTPException(status_code=400, detail=f"Requête invalide : {str(erreur)[:300]}")


@app.get("/health")
def health() -> dict[str, Any]:
    """Dit si le service répond, quelles parties sont simulées, et l'état des données."""
    return {
        "status": "ok",
        "simule": {"normaliser": NORMALISER_SIMULE, "rediger": REDIGER_SIMULE},
        "donnees": {
            "base": agent.SUR_BASE,
            "recherche_documents": agent.RECHERCHE_DOCUMENTS,
            "base_joignable": _base_joignable(),
            "prechauffage_termine": PRECHAUFFAGE["termine"],
        },
    }


@app.post("/carte/chatbot", response_model=Reponse)
def chatbot(demande: Demande) -> Reponse:
    """normaliser() → agent → rediger(), avec la durée de chaque étape dans le journal."""
    with chrono.question() as etapes:
        try:
            reponse = _chatbot(demande)
        except Exception:
            # Base arrêtée, outil en erreur... : un message honnête, jamais une erreur 500.
            journal.exception("question en échec : « %s »", demande.message[:60])
            reponse = _reponse_de_secours(demande)
    _retenir(reponse.log_id, demande.message, reponse)
    journal.info("durées « %s » (source %s) : %s", demande.message[:60], reponse.source, chrono.resume(etapes))
    return reponse


def _reponse_de_secours(demande: Demande) -> Reponse:
    """Réponse quand la chaîne a échoué : message fixe dans la langue de la question si possible."""
    lang, ecriture = demande.lang, "arabe" if demande.lang == "ar" else "latin"
    with contextlib.suppress(Exception):
        compris = normaliser(demande.message, use_llm=False)
        lang, ecriture = compris.get("lang") or lang, compris.get("ecriture", ecriture)
    message = agent.MESSAGE_INDISPONIBLE
    with contextlib.suppress(Exception):
        message = rediger(message, lang, ecriture)
    return Reponse(message=message, log_id=next(_numero_journal), source="regle", action=None, lang=lang)


_ICI = re.compile(r"(\bici\b|cette zone|la zone affich|\bhere\b|this zone|هنا|هذه المنطقة|المنطقة هذي|المنطقة هاذي|"
                  r"\bhna\b|\bhne\b|zone hedhi|el zone hethi|lmant9a hedhi|mant9a hedhi)", re.I)


def _avec_zone_affichee(message: str, contexte: dict) -> str:
    """Zone ouverte sur la carte (contexte.zone_id) + question qui la désigne (« ici », « هنا », « hna ») :
    le nom de la zone est ajouté à la question, pour que les outils sachent de quelle zone il s'agit."""
    zone_id = (contexte or {}).get("zone_id")
    if not zone_id or not _ICI.search(message or ""):
        return message
    try:
        from donnees.reglages import connexion
        with connexion() as conn:
            ligne = conn.execute("SELECT nom_fr, nom_ar FROM dalila.zones WHERE code_zone = %s", (int(zone_id),)).fetchone()
    except Exception:
        return message
    if not ligne:
        return message
    nom = ligne[1] if re.search(r"[؀-ۿ]", message) and ligne[1] else ligne[0]
    return f"{message} ({'منطقة' if re.search(r'[؀-ۿ]', message) else 'zone'} {nom})"


def _chatbot(demande: Demande) -> Reponse:
    """normaliser() → agent → rediger().

    Voie rapide : P1 repère la langue et les critères sans le modèle (0 s). Si la demande est
    claire (zone citée, lieu, surface, service...), les outils répondent tout de suite.
    Sinon, voie complète : normaliser() avec le modèle, puis l'agent.
    """
    historique = [{"role": h.role, "content": h.content} for h in demande.history]
    agent.DEBUT_QUESTION.set(time.perf_counter())   # budget de 35 s du modèle (BNF2), compté d'ici

    # Base de P2 arrêtée : sans données, ni les outils ni le modèle ne peuvent répondre juste.
    # Message honnête tout de suite (audit du 28/11 : une question attendait plus de 400 s).
    if agent.SUR_BASE and not _base_joignable():
        journal.warning("base injoignable : réponse de secours pour « %s »", demande.message[:60])
        return _reponse_de_secours(demande)

    # Bouton traduit (« Contact the AFI ») : l'agent reçoit le libellé français, la réponse
    # garde la langue du bouton.
    libelle_fr, lang_bouton = choix_en_francais(demande.message)
    if lang_bouton:
        demande = demande.model_copy(update={"message": libelle_fr})

    # « quelles règles ici ? » avec une zone ouverte sur la carte : la zone est nommée dans la question
    avec_zone = _avec_zone_affichee(demande.message, demande.contexte)
    if avec_zone != demande.message:
        demande = demande.model_copy(update={"message": avec_zone})

    # « et gaseline ? » après « des zones à Bizerte ? » : la question complète est reconstruite.
    question = question_de_suite(demande.message, historique) or demande.message

    with chrono.mesurer("normaliser"):
        compris = normaliser(question, use_llm=False) | {"question_posee": question}
    resultat = None
    if compris.get("perimetre") == "suspect":
        resultat = agent.reponse_fixe(agent.MESSAGE_SUSPECT)
    elif _SALUTATION.fullmatch(demande.message.strip()):
        resultat = agent.reponse_fixe(agent.MESSAGE_ACCUEIL)
    elif agent.reglages_agent()["filets_d_abord"]:
        resultat = _demander_a_l_agent(demande, compris, historique, direct=True)

    if resultat is None:
        with chrono.mesurer("normaliser avec le modèle"):
            compris = normaliser(question) | {"question_posee": question}
        # P1 classe la question : « suspect » = tentative de modifier les consignes,
        # « hors_sujet » = sans rapport avec l'AFI. Réponse fixe, sans appeler le modèle.
        # Le classement « hors_sujet » se trompe parfois (vu : « Compare les zones El Krib et Thyna ») :
        # on ne le suit que si le message ne contient ni concept, ni mot du domaine, ni nom de zone.
        perimetre = compris.get("perimetre")
        hors_sujet = (perimetre == "hors_sujet"
                      and not [c for c in compris.get("concepts") or [] if not c.startswith("Lieu:")]
                      and len(question.split()) >= 3       # « Merci beaucoup » reste à l'agent
                      and not agent.dans_le_domaine(demande.message)
                      and not agent.dans_le_domaine(compris.get("question_fr") or ""))
        if perimetre == "suspect":
            resultat = agent.reponse_fixe(agent.MESSAGE_SUSPECT)
        elif hors_sujet:
            resultat = agent.reponse_fixe(agent.MESSAGE_HORS_SUJET, avec_contact=True)
        else:
            resultat = _demander_a_l_agent(demande, compris, historique)

    lang, ecriture = langue_de_la_reponse(compris, historique, lang_bouton, demande.lang)
    with chrono.mesurer("rediger"):
        message = rediger(resultat["message"], lang, ecriture)
    # Reformulation naturelle par le modèle (question + réponse et références en contexte), contrôlée :
    # liens, nombres et langue vérifiés, sinon la réponse du code reste (langue/reformuler.py).
    with chrono.mesurer("reformuler"):
        from langue.reformuler import reformuler
        message = reformuler(demande.message, message, lang, resultat.get("source"), resultat.get("donnees"),
                             resultat.get("outils"))
    # Estimation indicative du prix des lots proposés (surface × prix catalogue), calculée par le code
    from langue.estimation import ajouter_estimation
    message = ajouter_estimation(message, resultat.get("donnees"), lang)
    # Questions de suite cliquables (2 ou 3 boutons [[CHOIX:…]]), écrites par le code (langue/suites.py)
    from langue.suites import ajouter_suites
    message = ajouter_suites(demande.message, message, lang, resultat.get("outils"), resultat.get("source"))
    ecart = agent.garde.langue_incorrecte(message, lang)
    if ecart:   # suivi : la réponse n'est pas dans la langue de la question (voir mesures/)
        journal.warning("langue de la réponse : %s (« %s », langue %s)", ecart, demande.message[:60], lang)
    return Reponse(
        message=message,
        log_id=next(_numero_journal),
        source=resultat["source"],
        action=resultat["action"],
        lang=lang,
    )


def langue_de_la_reponse(compris: dict, historique: list[dict], lang_bouton: Optional[str],
                         lang_page: str) -> tuple[str, str]:
    """(langue, écriture) de la réponse : celle de la question du visiteur.

    Bouton traduit cliqué : sa langue. Question sans mot propre à une langue (« Sfax ? ») : la
    langue de la dernière question de la conversation qui en avait une. Sinon, langue de la page.
    """
    if lang_bouton:
        return lang_bouton, "arabe" if lang_bouton == "ar" else "latin"
    if compris.get("lang_sure", True) or not historique:
        return compris.get("lang") or lang_page, compris.get("ecriture", "latin")
    for h in reversed(historique):
        if h.get("role") == "user" and (h.get("content") or "").strip():
            avant = normaliser(h["content"], use_llm=False)
            if avant.get("lang_sure"):
                return avant.get("lang") or lang_page, avant.get("ecriture", "latin")
    return compris.get("lang") or lang_page, compris.get("ecriture", "latin")


def _demander_a_l_agent(demande: Demande, compris: dict, historique: list[dict],
                        direct: bool = False) -> Optional[dict]:
    """Appelle l'agent, avec le suivi des questions de P2 quand il est installé.

    direct=True : seulement les outils, sans le modèle ; None si la demande n'est pas assez claire.
    """
    question = compris.get("question_posee") or demande.message
    question_fr = compris.get("question_fr") or question
    with contextlib.ExitStack() as pile:
        if contexte_question is not None:
            try:   # un souci de suivi ne doit jamais empêcher de répondre
                pile.enter_context(contexte_question(
                    demande.message, question_fr, compris.get("lang") or demande.lang,
                    demande.contexte.get("session_id"), historique))
            except Exception:
                pass
        if direct:
            # Le message d'origine garde les mots utiles (« lots », nom de zone) ; les concepts
            # de P1 portent le lieu, la surface et la commodité, quelle que soit la langue.
            return agent.reponse_par_les_outils(question, compris.get("concepts"))
        # contexte : zone ou lot affiché sur la carte ; concepts : repérés par P1 dans le message
        # d'origine (lieu, surface, commodité), utilisés si le modèle n'appelle aucun outil.
        return agent.repondre(question_fr, historique, contexte=demande.contexte,
                              concepts=compris.get("concepts"), question_originale=demande.message)
