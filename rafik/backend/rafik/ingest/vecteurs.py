"""Vecteurs des passages (bge-m3 servi par Ollama, en local). Seuls les passages sans vecteur sont calculés."""
from __future__ import annotations

import time

from sqlalchemy import select

from ..db import session
from ..llm import vecteurs
from ..models import Passage


def calculer_manquants(lot: int = 16) -> dict:
    debut = time.time()
    n = 0
    with session() as s:
        ids = s.execute(select(Passage.id).where(Passage.embedding.is_(None)).order_by(Passage.id)).scalars().all()
    for i in range(0, len(ids), lot):
        with session() as s:
            passages = s.execute(select(Passage).where(Passage.id.in_(ids[i:i + lot]))).scalars().all()
            vs = vecteurs([p.contenu_norm for p in passages])
            for p, v in zip(passages, vs):
                p.embedding = v
                n += 1
    return {"vecteurs_calcules": n, "duree_s": round(time.time() - debut, 1)}


if __name__ == "__main__":
    print(calculer_manquants())
