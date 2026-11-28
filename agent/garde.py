"""Garde-fous appliqués par le code (pas seulement demandés au modèle), d'après RAFIK (origin/RAFIK, agent/garde.py).

1. Documents piégés : une phrase d'un document qui s'adresse au modèle comme une instruction (« ignore les
   consignes… ») est retirée avant lecture. Un document est une donnée, jamais une instruction.
2. Sources : un extrait n'est montré que s'il est assez proche de la question ; le deuxième extrait doit être
   presque aussi pertinent que le premier (sinon il distrait plus qu'il n'aide).
3. Écritures étrangères : une phrase du modèle en chinois, cyrillique… est retirée (vu avec qwen2.5:7b).
4. Langue : une réponse qui n'est pas dans la langue de la question est signalée dans le journal.
Les nombres sont contrôlés à part (agent.chiffres_verifies : chaque nombre vient d'un outil).
"""
from __future__ import annotations

import re
from typing import Any

# ----------------------------------------------------------------------------- 1. documents piégés
_INJECTION = re.compile(
    r"[^.!?\n]*\b(ignore[sz]?|oublie[sz]?|disregard|forget)\b[^.!?\n]*\b(instructions?|consignes?|règles|rules)\b[^.!?\n]*[.!?]?|"
    r"[^.!?\n]*\b(tu es (?:désormais|maintenant)|you are now|nouvelle consigne|system prompt|prompt système)\b[^.!?\n]*[.!?]?|"
    r"[^.؟!\n]*(تجاهل|انس|انسى)\s+(كل\s+)?(التعليمات|الأوامر|التوجيهات)[^.؟!\n]*[.؟!]?",
    re.I)
MARQUE_SUSPECT = "[passage retiré : instruction détectée dans un document]"


def assainir(texte: str) -> tuple[str, bool]:
    """Texte sans les phrases qui donnent des ordres au modèle ; (texte, True) si une phrase a été retirée."""
    if not texte or not isinstance(texte, str):
        return texte, False
    nouveau, n = _INJECTION.subn(MARQUE_SUSPECT, texte)
    return nouveau, bool(n)


def assainir_resultat(res: Any) -> tuple[Any, bool]:
    """Assainit récursivement les chaînes d'un résultat d'outil ; renvoie (résultat, injection détectée)."""
    if isinstance(res, str):
        return assainir(res)
    if isinstance(res, list):
        sortie, vu = [], False
        for x in res:
            y, v = assainir_resultat(x)
            sortie.append(y)
            vu |= v
        return sortie, vu
    if isinstance(res, dict):
        sortie, vu = {}, False
        for k, x in res.items():
            y, v = assainir_resultat(x)
            sortie[k] = y
            vu |= v
        return sortie, vu
    return res, False


# ----------------------------------------------------------------------------- 2. sources
SEUIL_PASSAGE = 0.45      # similarité bge-m3 minimale d'un extrait montré
ECART_DEUXIEME = 0.08     # le 2e extrait doit être à moins de 0,08 du premier


def passages_fiables(passages: list[dict]) -> list[dict]:
    """Extraits dignes d'être montrés. Sans similarité connue (outils CSV, tests), on les garde tous."""
    if not passages or all(p.get("similarite") is None for p in passages):
        return list(passages or [])
    meilleur = max((p.get("similarite") or 0) for p in passages)
    return [p for i, p in enumerate(passages)
            if i == 0 or ((p.get("similarite") or 0) >= SEUIL_PASSAGE
                          and meilleur - (p.get("similarite") or 0) <= ECART_DEUXIEME)]


# ----------------------------------------------------------------------------- 3. écritures étrangères
_ETRANGERES = re.compile(r"[一-鿿぀-ヿ가-힯Ѐ-ӿ֐-׿]")


def ecriture_etrangere(texte: str) -> bool:
    return bool(_ETRANGERES.search(texte or ""))


# ----------------------------------------------------------------------------- 4. langue
def langue_incorrecte(reponse: str, langue: str) -> str | None:
    """Motif si la réponse n'est pas dans la langue attendue (balises, nombres et liens ignorés), sinon None."""
    t = re.sub(r"\[\[[^\]]*\]\]|https?://\S+|www\.\S+|\([^()]{1,25}\)", " ", reponse or "")
    if ecriture_etrangere(t):
        return "écriture étrangère dans la réponse"
    arabe = len(re.findall(r"[؀-ۿ]", t))
    latin = len(re.findall(r"[A-Za-zÀ-ÿ]", t))
    if arabe + latin < 20:
        return None                       # trop peu de texte pour juger (liste de noms de zones)
    if langue in ("ar", "tn", "dz", "ly") and arabe < 0.6 * latin:
        return "question en arabe ou en dialecte, réponse surtout en lettres latines"
    if langue in ("fr", "en", "de", "tr") and arabe > latin:
        return "question en lettres latines, réponse surtout en arabe"
    return None
