"""API de Dalila : POST /carte/chatbot (format de contracts.md).

Chaîne de la tâche I1 : normaliser() de P1 → agent (L3) → rediger() de P1.
Tant que les fichiers de P1 n'existent pas, les deux fonctions sont simulées par un
passage direct : la question et la réponse restent telles quelles.

Lancement : uvicorn agent.api:app --reload --port 8000
Test      : http://localhost:8000/docs
"""

import itertools
from typing import Any, Literal, Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from agent import agent

# Les 8 langues du cahier des charges (les mêmes que dans config.yaml).
Langue = Literal["tn", "fr", "en", "ar", "dz", "ly", "de", "tr"]

# --- Fonctions de P1 : les vraies si elles sont là, sinon une simulation -------------------

try:
    from langue.normaliser import normaliser          # P1, tâche L1
    NORMALISER_SIMULE = False
except ImportError:
    NORMALISER_SIMULE = True

    def normaliser(texte: str) -> dict:
        """Simulation : la question est supposée déjà en français."""
        return {"lang": None, "ecriture": "latin", "question_fr": texte, "concepts": []}

try:
    from langue.rediger import rediger                # P1, tâche T1
    REDIGER_SIMULE = False
except ImportError:
    REDIGER_SIMULE = True

    def rediger(message_fr: str, lang: str, ecriture: str) -> str:
        """Simulation : la réponse reste en français."""
        return message_fr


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
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

_numero_journal = itertools.count(1)


@app.get("/health")
def health() -> dict[str, Any]:
    """Dit si le service répond, et quelles parties sont encore simulées."""
    return {
        "status": "ok",
        "simule": {"normaliser": NORMALISER_SIMULE, "rediger": REDIGER_SIMULE},
    }


@app.post("/carte/chatbot", response_model=Reponse)
def chatbot(demande: Demande) -> Reponse:
    """normaliser() → agent → rediger()."""
    compris = normaliser(demande.message)
    lang = compris.get("lang") or demande.lang

    resultat = agent.repondre(
        compris["question_fr"],
        [{"role": h.role, "content": h.content} for h in demande.history],
    )

    return Reponse(
        message=rediger(resultat["message"], lang, compris.get("ecriture", "latin")),
        log_id=next(_numero_journal),
        source=resultat["source"],
        action=resultat["action"],
        lang=lang,
    )
