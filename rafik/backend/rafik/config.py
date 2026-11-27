"""Réglages de Rafik. Aucune valeur secrète ici : tout vient de l'environnement ou du fichier rafik/.env."""
from __future__ import annotations

import datetime as dt
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

RACINE = Path(__file__).resolve().parents[2]  # dossier rafik/


class Reglages(BaseSettings):
    model_config = SettingsConfigDict(env_file=RACINE / ".env", env_prefix="RAFIK_", extra="ignore")

    # Base PostgreSQL + pgvector (mot de passe dans .env, jamais dans Git)
    db_url: str = "postgresql+psycopg://rafik:rafik@localhost:5433/rafik"

    # Moteurs locaux (Ollama) : modèle de dialogue et modèle de vecteurs
    ollama_url: str = "http://127.0.0.1:11434"
    modele_llm: str = "qwen2.5:7b"
    modele_vecteurs: str = "bge-m3"
    dimension: int = 1024
    llm_temperature: float = 0.1
    llm_timeout_s: float = 180.0

    # Données de l'AFI (lues sur place, jamais copiées dans le dépôt)
    excel_marches: Path = Path(
        "/mnt/c/Users/karim/Documents/Karim/Projects/Hackathon_AFI/Input/Hackathon Agentic/use cas 2/- version 1.1.xlsx"
    )
    dossier_cache: Path = RACINE / "data" / "cache"
    dossier_corpus: Path = RACINE / "data" / "corpus"

    # Date de référence (« aujourd'hui ») : vide = date du jour ; fixée pour une démonstration reproductible
    date_reference: dt.date | None = None

    # Recherche
    resultats: int = 6
    k_rrf: int = 60
    # poids du plein texte dans la fusion RRF, choisi par mesure (mesures/eval_recherche.md) : à 0,1 l'hybride égale
    # les vecteurs seuls (19/22) tout en gardant le plein texte pour les numéros d'articles et le mode dégradé
    poids_plein_texte: float = 0.1
    taille_passage: int = 1400

    def aujourd_hui(self) -> dt.date:
        return self.date_reference or dt.date.today()


@lru_cache
def reglages() -> Reglages:
    return Reglages()
