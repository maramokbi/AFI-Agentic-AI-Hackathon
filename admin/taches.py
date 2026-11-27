"""Tâches longues lancées depuis l'admin (OCR, ré-indexation…), une à la fois, dans un thread.

Une tâche déjà en attente n'est pas ajoutée une deuxième fois : dix modifications de suite
ne déclenchent qu'une ré-indexation.
"""
from __future__ import annotations

import contextlib
import io
import queue
import threading
import traceback
from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable


@dataclass
class Tache:
    nom: str
    fonction: Callable[[], object]
    etat: str = "en attente"          # en attente, en cours, terminée, échec
    debut: datetime | None = None
    fin: datetime | None = None
    sortie: list[str] = field(default_factory=list)


class _Ecrivain(io.TextIOBase):
    def __init__(self, tache: Tache):
        self.tache = tache

    def write(self, s: str) -> int:
        for ligne in s.splitlines():
            if ligne.strip():
                self.tache.sortie.append(ligne)
                del self.tache.sortie[:-300]
        return len(s)


_file: "queue.Queue[Tache]" = queue.Queue()
historique: list[Tache] = []
_verrou = threading.Lock()


def lancer(nom: str, fonction: Callable[[], object]) -> Tache:
    with _verrou:
        for t in historique:
            if t.nom == nom and t.etat == "en attente":
                return t
        tache = Tache(nom, fonction)
        historique.insert(0, tache)
        del historique[30:]
    _file.put(tache)
    return tache


def _travailleur() -> None:
    while True:
        tache = _file.get()
        tache.etat, tache.debut = "en cours", datetime.now()
        try:
            with contextlib.redirect_stdout(_Ecrivain(tache)):
                tache.fonction()
            tache.etat = "terminée"
        except Exception:
            tache.sortie += traceback.format_exc().splitlines()
            tache.etat = "échec"
        tache.fin = datetime.now()


threading.Thread(target=_travailleur, daemon=True, name="taches-admin").start()


# ---------------------------------------------------------------- tâches courantes
def actualiser_index() -> None:
    """Re-découpe ce qui a changé, traduit, calcule les vecteurs manquants."""
    from donnees import pipeline

    pipeline.decoupage()
    pipeline.traduction()
    pipeline.indexation()


def demander_reindexation() -> Tache:
    return lancer("Mise à jour de l'index", actualiser_index)
