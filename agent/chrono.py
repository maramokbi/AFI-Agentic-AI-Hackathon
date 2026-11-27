"""Chronomètre d'une question : durée de normaliser, de chaque tour du modèle, de chaque outil
et de rediger, écrite dans le journal de l'API (exigence BNF2 : réponse en moins de 35 s).

    with chrono.question() as etapes:
        with chrono.mesurer("normaliser"):
            ...
    journal.info(chrono.resume(etapes))
    → « normaliser 0.02 s | llm tour 1 14.80 s | outil rechercher_zones 0.10 s | rediger 0.00 s | total 14.92 s »

En dehors de question(), mesurer() ne fait rien : les tests et les scripts n'ont rien à préparer.
"""
from __future__ import annotations

import contextlib
import contextvars
import time

_ETAPES: contextvars.ContextVar[list | None] = contextvars.ContextVar("etapes_dalila", default=None)


@contextlib.contextmanager
def question():
    """Ouvre le chronomètre d'une question ; renvoie la liste des (étape, durée en s)."""
    etapes: list[tuple[str, float]] = []
    jeton = _ETAPES.set(etapes)
    debut = time.perf_counter()
    try:
        yield etapes
    finally:
        etapes.append(("total", time.perf_counter() - debut))
        _ETAPES.reset(jeton)


@contextlib.contextmanager
def mesurer(etape: str):
    """Ajoute la durée du bloc à la question en cours, même si le bloc lève une erreur."""
    debut = time.perf_counter()
    try:
        yield
    finally:
        etapes = _ETAPES.get()
        if etapes is not None:
            etapes.append((etape, time.perf_counter() - debut))


def resume(etapes: list[tuple[str, float]]) -> str:
    return " | ".join(f"{nom} {duree:.2f} s" for nom, duree in etapes)
