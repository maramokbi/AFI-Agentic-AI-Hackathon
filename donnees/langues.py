"""Détection simple de la langue d'un passage : fr, ar ou en (les documents n'ont pas de dialecte)."""
from __future__ import annotations

import re

ARABE = re.compile(r"[؀-ۿݐ-ݿﭐ-﷿ﹰ-﻿]")
LETTRE = re.compile(r"[^\W\d_]")
MOT = re.compile(r"[a-zàâäçéèêëîïôöùûüœ']+", re.I)

FR = set("le la les des du de un une et est sont pour par dans sur au aux ce cette qui que avec "
         "être doit zone lot article industrielle terrain ne pas ou".split())
EN = set("the of and to in is are for by with this that be on as an or which from it industrial "
         "investment land".split())


def detecter_langue(texte: str) -> str:
    lettres = LETTRE.findall(texte)
    if not lettres:
        return "fr"
    if len(ARABE.findall(texte)) / len(lettres) > 0.4:
        return "ar"
    mots = [m.lower() for m in MOT.findall(texte)]
    fr = sum(m in FR for m in mots)
    en = sum(m in EN for m in mots)
    return "en" if en > fr * 1.5 and en >= 3 else "fr"
