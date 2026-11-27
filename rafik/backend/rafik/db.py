"""Connexion à PostgreSQL (pgvector)."""
from __future__ import annotations

from contextlib import contextmanager

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from .config import reglages

_moteur = None
_fabrique = None


def moteur():
    global _moteur, _fabrique
    if _moteur is None:
        _moteur = create_engine(reglages().db_url, pool_pre_ping=True, future=True)
        _fabrique = sessionmaker(bind=_moteur, expire_on_commit=False)
    return _moteur


@contextmanager
def session() -> Session:
    moteur()
    s = _fabrique()
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()


def creer_schema() -> None:
    """Crée l'extension vector, les tables et les index (idempotent)."""
    from . import models  # noqa: F401  (enregistre les tables)

    m = moteur()
    with m.begin() as c:
        c.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    models.Base.metadata.create_all(m)
    with m.begin() as c:
        for sql in models.INDEX_SQL:
            c.execute(text(sql))
