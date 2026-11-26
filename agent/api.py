"""API de Dalila (M3 : version factice).

Le format suit contracts.md : POST /carte/chatbot.
Lancement : uvicorn agent.api:app --reload --port 8000
Test      : http://localhost:8000/docs
"""

from typing import Any, Literal, Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# Les 8 langues du cahier des charges (les mêmes que dans config.yaml).
Langue = Literal["tn", "fr", "en", "ar", "dz", "ly", "de", "tr"]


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


app = FastAPI(title="Dalila - Agent IA AFI", version="0.1.0")

# CORS : autorise le widget de P4, servi depuis une autre adresse, à appeler l'API.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict[str, str]:
    """Dit si le service répond."""
    return {"status": "ok"}


@app.post("/carte/chatbot", response_model=Reponse)
def chatbot(demande: Demande) -> Reponse:
    """Réponse figée : sert à P4 pour brancher le widget avant que l'agent existe."""
    return Reponse(
        message="Voici une zone adaptée : [[ZONE:931803:El Krib]]. [[CHOIX:Voir les pièces]]",
        log_id=1,
        source="sql",
        action=None,
        lang=demande.lang,
    )
