"""Moteurs OCR. Une page (image PNG) en entrée, un dict en sortie :

    {"texte": Markdown (tableaux inclus), "confiance": 0-1, "langue": "fr" | "ar" | "fr+ar",
     "moteur": nom, "duree_s": secondes}

Moteurs :
  * paddle-structure : PP-StructureV3 (mise en page + tableaux en Markdown). Le plus complet.
  * paddle-ocr       : PaddleOCR seul (lignes de texte). Plus rapide, tableaux aplatis.

Pour un document « fr+ar », la page passe dans les deux modèles : on garde le texte français
et on ajoute les lignes en écriture arabe trouvées par le modèle arabe.
"""
from __future__ import annotations

import re
import time
from functools import lru_cache

ARABE = re.compile(r"[؀-ۿݐ-ݿﭐ-﷿ﹰ-﻿]")
LETTRE = re.compile(r"[^\W\d_]")


def part_arabe(texte: str) -> float:
    lettres = LETTRE.findall(texte)
    return len(ARABE.findall(texte)) / len(lettres) if lettres else 0.0


def _appareil(appareil: str) -> str:
    return "gpu:0" if appareil.startswith("gpu") else "cpu"


@lru_cache(maxsize=4)
def _pipeline(moteur: str, lang: str, appareil: str):
    from paddleocr import PaddleOCR, PPStructureV3

    from donnees.reglages import config

    options = dict(lang=lang, device=_appareil(appareil),
                   use_doc_orientation_classify=bool(config()["ocr"].get("redresser", True)),
                   use_doc_unwarping=False)
    if moteur == "paddle-structure":
        # pas de formules, tampons ni graphiques dans les cahiers des charges :
        # ces modèles coûtent de la RAM et du temps sans améliorer le texte
        return PPStructureV3(use_formula_recognition=False, use_seal_recognition=False,
                             use_chart_recognition=False, **options)
    return PaddleOCR(use_textline_orientation=False, **options)


def _scores(resultat: dict) -> list[float]:
    """Scores de reconnaissance de chaque ligne, quel que soit le format de sortie."""
    r = resultat.get("res", resultat)
    if "overall_ocr_res" in r:
        r = r["overall_ocr_res"]
    return [float(s) for s in r.get("rec_scores", [])]


def _lire(moteur: str, image: str, lang: str, appareil: str) -> tuple[str, float]:
    pipeline = _pipeline(moteur, lang, appareil)
    textes, scores = [], []
    for res in pipeline.predict(image):
        donnees = res.json if isinstance(res.json, dict) else {}
        scores += _scores(donnees)
        if moteur == "paddle-structure":
            md = res.markdown
            textes.append(md.get("markdown_texts", "") if isinstance(md, dict) else str(md))
        else:
            r = donnees.get("res", donnees)
            textes.append("\n".join(r.get("rec_texts", [])))
    confiance = sum(scores) / len(scores) if scores else 0.0
    return "\n\n".join(t for t in textes if t).strip(), confiance


def lire_page(image: str, langues: str = "fr", moteur: str = "paddle-structure",
              appareil: str = "gpu") -> dict:
    debut = time.perf_counter()
    if langues == "ar":
        texte, confiance = _lire(moteur, image, "ar", appareil)
        langue = "ar"
    else:
        texte, confiance = _lire(moteur, image, "fr", appareil)
        langue = "fr"
        if "ar" in langues:
            texte_ar, conf_ar = _lire("paddle-ocr", image, "ar", appareil)
            lignes_ar = [l for l in texte_ar.splitlines() if part_arabe(l) > 0.6]
            if len(lignes_ar) >= 2:
                if part_arabe(texte) < 0.05 and len(texte) < 200:
                    texte, confiance, langue = texte_ar, conf_ar, "ar"
                else:
                    texte = texte + "\n\n<!-- arabe -->\n" + "\n".join(lignes_ar)
                    confiance = (confiance + conf_ar) / 2
                    langue = "fr+ar"
    return {"texte": texte, "confiance": round(confiance, 4), "langue": langue,
            "moteur": moteur, "duree_s": round(time.perf_counter() - debut, 2)}
