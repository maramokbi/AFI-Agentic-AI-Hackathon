"""Lecture de config.yaml et du fichier .env, connexion à PostgreSQL."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import yaml

RACINE = Path(__file__).resolve().parent.parent


def _charger_env() -> None:
    fichier = RACINE / ".env"
    if not fichier.exists():
        return
    for ligne in fichier.read_text(encoding="utf8").splitlines():
        ligne = ligne.strip()
        if not ligne or ligne.startswith("#") or "=" not in ligne:
            continue
        cle, valeur = ligne.split("=", 1)
        os.environ.setdefault(cle.strip(), valeur.strip())


_charger_env()


@lru_cache
def config() -> dict:
    return yaml.safe_load((RACINE / "config.yaml").read_text(encoding="utf8"))


def chemin(nom: str) -> Path:
    """Chemin absolu d'une entrée de `chemins:` dans config.yaml."""
    return RACINE / config()["chemins"][nom]


def dsn() -> str:
    """Chaîne de connexion. connect_timeout : sans lui, une base arrêtée bloquait une question
    plus de 400 s (130 s par tentative, mesuré à l'audit du 28/11) ; 3 s par défaut."""
    e = os.environ.get
    return (
        f"host={e('DB_HOST', '127.0.0.1')} port={e('DB_PORT', '5432')} "
        f"dbname={e('DB_NAME', 'dalila')} user={e('DB_USER', 'dalila')} "
        f"password={e('DB_PASSWORD', 'dalila')} connect_timeout={e('DB_CONNECT_TIMEOUT', '3')}"
    )


def url_sqlalchemy() -> str:
    e = os.environ.get
    return (
        f"postgresql+psycopg://{e('DB_USER', 'dalila')}:{e('DB_PASSWORD', 'dalila')}"
        f"@{e('DB_HOST', '127.0.0.1')}:{e('DB_PORT', '5432')}/{e('DB_NAME', 'dalila')}"
    )


def connexion():
    """Connexion psycopg avec le type `vector` enregistré."""
    import psycopg
    from pgvector.psycopg import register_vector

    conn = psycopg.connect(dsn())
    try:
        register_vector(conn)
    except psycopg.ProgrammingError:
        # extension pas encore créée (premier lancement) : schema.sql la crée
        conn.rollback()
    return conn


_locale = __import__("threading").local()
PAUSE_APRES_PANNE_S = 30
_derniere_panne = {"instant": None}


def base_en_panne() -> bool:
    """Vrai si la dernière connexion de lecture a échoué il y a moins de PAUSE_APRES_PANNE_S."""
    instant = _derniere_panne["instant"]
    return instant is not None and __import__("time").monotonic() - instant < PAUSE_APRES_PANNE_S


def connexion_lecture():
    """Connexion de LECTURE réutilisée (une par thread, autocommit) pour la recherche et les outils.

    Évite d'ouvrir une connexion à chaque question ; rouverte toute seule si elle a été coupée
    (redémarrage de Docker…). Pour écrire, utiliser connexion() dans un bloc `with`.
    """
    import psycopg

    conn = getattr(_locale, "conn", None)
    if conn is not None and not conn.closed:
        try:
            conn.execute("SELECT 1")
            return conn
        except psycopg.Error:
            conn.close()
    if base_en_panne():
        # Base arrêtée : on ne réessaie pas à chaque outil (3 s chacun ; vu 122 s pour une question).
        raise psycopg.OperationalError("base injoignable : nouvel essai dans moins de "
                                       f"{PAUSE_APRES_PANNE_S} s")
    try:
        conn = connexion()
    except psycopg.OperationalError:
        _derniere_panne["instant"] = __import__("time").monotonic()
        raise
    _derniere_panne["instant"] = None
    conn.autocommit = True
    try:
        conn.execute("SET hnsw.ef_search = 100")
    except psycopg.Error:
        pass
    _locale.conn = conn
    return conn
