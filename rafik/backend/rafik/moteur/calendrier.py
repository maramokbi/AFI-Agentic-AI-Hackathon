"""Calcul des dates : jours calendaires ou ouvrables, jours fériés. Chaque calcul renvoie son détail."""
from __future__ import annotations

import datetime as dt
from functools import lru_cache

from sqlalchemy import select

from ..db import session
from ..models import JourFerie

UN_JOUR = dt.timedelta(days=1)


@lru_cache(maxsize=1)
def _feries() -> dict[dt.date, tuple[str, bool]]:
    with session() as s:
        return {j.date: (j.libelle, j.previsionnel) for j in s.execute(select(JourFerie)).scalars()}


def vider_cache() -> None:
    _feries.cache_clear()


def ouvrable(d: dt.date) -> bool:
    return d.weekday() < 5 and d not in _feries()  # samedi et dimanche non ouvrables


def ajouter(depart: dt.date, n: int, unite: str) -> tuple[dt.date, list[str]]:
    """Ajoute n jours (n > 0 : après, n < 0 : avant). Renvoie la date et les lignes du calcul."""
    lignes: list[str] = []
    if unite == "ouvrables":
        pas = UN_JOUR if n >= 0 else -UN_JOUR
        d, compte, sautes = depart, 0, []
        while compte < abs(n):
            d += pas
            if ouvrable(d):
                compte += 1
            elif d.weekday() >= 5:
                continue
            else:
                lib, prev = _feries()[d]
                sautes.append(f"{d:%d/%m/%Y} ({lib}{', date prévisionnelle' if prev else ''})")
        lignes.append(f"{abs(n)} jours ouvrables {'après' if n >= 0 else 'avant'} le {depart:%d/%m/%Y} "
                      f"(samedis et dimanches exclus)")
        if sautes:
            lignes.append("Jours fériés exclus : " + ", ".join(sautes))
        return d, lignes
    d = depart + dt.timedelta(days=n)
    precision = "jours calendaires" if unite == "calendaires" else \
        "jours (le texte ne précise pas « ouvrables » : calcul en jours calendaires)"
    lignes.append(f"{depart:%d/%m/%Y} {'+' if n >= 0 else '−'} {abs(n)} {precision} = {d:%d/%m/%Y}")
    if d in _feries():
        lib, _ = _feries()[d]
        lignes.append(f"L'échéance tombe un jour férié ({lib}) : aucun report n'est appliqué, le texte ne le prévoit pas.")
    return d, lignes


def jours_entre(a: dt.date, b: dt.date) -> int:
    return (b - a).days


def ouvrables_entre(a: dt.date, b: dt.date) -> int:
    """Nombre de jours ouvrables après a jusqu'à b inclus."""
    n, d = 0, a
    while d < b:
        d += UN_JOUR
        if ouvrable(d):
            n += 1
    return n
