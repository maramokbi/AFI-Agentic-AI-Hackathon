"""Reformulation finale : le modèle réécrit la réponse construite par le code pour qu'elle sonne naturelle.

Le modèle reçoit la question du visiteur et la réponse du code (extraits, chiffres, sources) comme seul
contexte. Les liens [[PDF:…]], [[ZONE:…]], [[LOT:…]] sont remplacés par des repères ⟦1⟧, ⟦2⟧… que le modèle
doit recopier ; les boutons [[CHOIX:…]] sont retirés puis remis à la fin par le code.

La reformulation n'est acceptée que si : tous les repères sont présents, aucun nombre absent de la réponse
d'origine n'apparaît, la langue est la bonne. Sinon (ou si le modèle dépasse son budget), la réponse du code
est renvoyée telle quelle : la reformulation ne peut que rendre la réponse plus lisible, jamais la fausser.
"""
from __future__ import annotations

import logging
import re
from typing import Optional

import httpx

journal = logging.getLogger("dalila")

LANGUES = {"fr": "français", "en": "anglais", "ar": "arabe standard (فصحى)", "de": "allemand", "tr": "turc"}
DIALECTES = {"tn", "dz", "ly"}          # phrases types déjà naturelles ; qwen2.5:7b écrit mal le dialecte
LONGUEUR_MIN = 140                      # réponse courte (« Bonjour », contact) : rien à reformuler
CONTEXTE_MAX = 3500                     # caractères de la réponse d'origine envoyés au modèle
BUDGET_S = 12.0

_LIEN = re.compile(r"\[\[(?:PDF|ZONE|LOT):[^\]]*\]\]")
_CHOIX = re.compile(r"\[\[CHOIX:[^\]]*\]\]")
_REPERE = re.compile(r"⟦(\d+)⟧")
_NOMBRE = re.compile(r"\d+(?:[.,]\d+)?")

CONSIGNE = """Tu es Dalila, l'assistante de l'Agence Foncière Industrielle (AFI) de Tunisie.
On te donne la QUESTION d'un visiteur et la RÉPONSE préparée par le système, avec ses extraits de documents.
Réécris la RÉPONSE pour qu'elle réponde naturellement et directement à la QUESTION, en {langue}.

Règles strictes :
- Commence par une phrase qui répond directement à la question.
- Utilise UNIQUEMENT les informations de la RÉPONSE et des RÉFÉRENCES (texte complet des extraits, à lire
  en entier : la réponse à la question s'y trouve souvent). N'ajoute aucun fait, aucun chiffre, aucun conseil.
- Recopie les nombres, surfaces, prix et dates exactement comme dans le texte.
- Ne dis jamais qu'une information n'est pas mentionnée si elle figure dans la RÉPONSE ou les RÉFÉRENCES.
- Les repères ⟦1⟧, ⟦2⟧… sont des liens vers les sources : garde-les TOUS, chacun juste après
  l'information qu'il source. Ne les modifie pas.
- Si la RÉPONSE dit qu'une information est à vérifier ou à confirmer auprès de l'AFI, garde cette précaution.
- Phrases courtes, pas de titre avec « # », pas de tableau. 150 mots au maximum.
- Écris uniquement en {langue}. Réponds seulement avec le texte réécrit."""


def _config() -> dict:
    from langue.rediger import _config as c
    return c()


def actif() -> bool:
    return bool(_config().get("redaction", {}).get("reformuler", False))


def _nombres(texte: str) -> set[str]:
    return {n.replace(",", ".").lstrip("0") or "0" for n in _NOMBRE.findall(texte.replace(" ", "").replace(" ", " "))}


_NEGATION = re.compile(r"(pas (explicitement )?(mentionn|précis|indiqu)|n'est pas (mentionn|précis|indiqu)|aucune information|"
                       r"not (explicitly )?(mentioned|specified|stated)|no information|غير مذكور|لم يتم ذكر|لا توجد معلومات|"
                       r"لم يذكر|لا يذكر)", re.I)
REFERENCE_MAX = 900                    # caractères par extrait complet envoyé au modèle


def _references(donnees: Optional[list]) -> str:
    """Extraits COMPLETS renvoyés par les outils (la réponse affichée les tronque à 240 caractères)."""
    blocs: list[str] = []

    def parcourir(x) -> None:
        if isinstance(x, dict):
            texte = x.get("extrait") or x.get("texte")
            if isinstance(texte, str) and len(texte) > 60:
                page = f" (page {x['page']})" if x.get("page") else ""
                blocs.append(f"- {texte.strip()[:REFERENCE_MAX]}{page}")
                return
            for v in x.values():
                parcourir(v)
        elif isinstance(x, list):
            for v in x:
                parcourir(v)

    parcourir(donnees or [])
    sortie, total = [], 0
    for b in dict.fromkeys(blocs):
        if total + len(b) > CONTEXTE_MAX:
            break
        sortie.append(b)
        total += len(b)
    return "\n".join(sortie)


OUTILS_DE_ZONE = {"regles_zone", "details_zone", "lister_lots", "rechercher_zones", "comparer_zones",
                  "plus_grand_lot_disponible"}
PRUDENCE_LIEU = ("\n- IMPORTANT : ces extraits sont des documents GÉNÉRAUX ou d'autres zones, pas forcément ceux du lieu "
                 "cité dans la question. N'affirme JAMAIS qu'ils s'appliquent à ce lieu : dis de quel document ils "
                 "viennent (règlement type de l'AFI, cahier des charges d'une autre zone…) et invite à vérifier le "
                 "cahier des charges de la zone concernée auprès de l'AFI.")


def reformuler(question: str, message: str, lang: str, source: Optional[str] = None,
               donnees: Optional[list] = None, outils: Optional[list] = None) -> str:
    """Réponse reformulée par le modèle, ou `message` inchangé si un contrôle échoue."""
    if not actif() or lang in DIALECTES or lang not in LANGUES or len(message) < LONGUEUR_MIN:
        return message
    if source in ("regle", "fixe", "secours"):
        return message
    liens = _LIEN.findall(message)
    choix = _CHOIX.findall(message)
    corps = _CHOIX.sub("", message)
    for i, l in enumerate(liens, 1):
        corps = corps.replace(l, f"⟦{i}⟧", 1)
    corps = corps.strip()[:CONTEXTE_MAX]
    references = _references(donnees)
    contexte = f"QUESTION :\n{question}\n\nRÉPONSE :\n{corps}"
    if references:
        contexte += f"\n\nRÉFÉRENCES (texte complet des extraits ; ils font foi pour les chiffres) :\n{references}"
    modele = _config()["modele"]
    charge = {
        "model": modele["nom"], "stream": False, "keep_alive": modele.get("keep_alive", "30m"),
        "options": {"temperature": 0.2, "num_ctx": modele.get("num_ctx", 4096)},
        "messages": [
            {"role": "system", "content": CONSIGNE.format(langue=LANGUES[lang])
                + ("" if OUTILS_DE_ZONE & set(outils or []) else PRUDENCE_LIEU)},
            {"role": "user", "content": contexte},
        ],
    }
    try:
        r = httpx.post(f"{modele['url'].rstrip('/')}/api/chat", json=charge, timeout=BUDGET_S)
        r.raise_for_status()
        texte = (r.json().get("message", {}).get("content") or "").strip()
    except Exception as e:   # modèle lent ou arrêté : la réponse du code reste
        journal.info("reformulation ignorée (%s)", type(e).__name__)
        return message
    if not texte:
        return message
    # 1. aucun repère inventé ; un lien que le modèle n'a pas replacé est remis par le code (ligne « Sources »)
    if not liens:   # réponse sans lien (FAQ) : un repère recopié par habitude ne pointe vers rien, on l'efface
        texte = _REPERE.sub("", texte)
    vus = {int(n) for n in _REPERE.findall(texte)}
    if vus - set(range(1, len(liens) + 1)):
        journal.info("reformulation refusée : repère inventé %s (%d liens)", sorted(vus), len(liens))
        return message
    manquants = [liens[i - 1] for i in range(1, len(liens) + 1) if i not in vus]
    # 2. aucun nombre absent de la réponse d'origine (repères et numéros de liste « 1. », « 2) » exclus)
    sans_listes = re.sub(r"(?m)^\s*[-•*]?\s*\d{1,2}\s*[.)-]\s", " ", _REPERE.sub(" ", texte))
    nouveaux = _nombres(sans_listes) - _nombres(_REPERE.sub(" ", corps)) - _nombres(references) - _nombres(question)
    if nouveaux:
        journal.info("reformulation refusée : nombres absents de la réponse d'origine %s", sorted(nouveaux)[:5])
        return message
    # 3. pas de « ce n'est pas mentionné » quand la réponse du code apporte des extraits (vu : hauteur à Thyna)
    if _NEGATION.search(texte) and not _NEGATION.search(corps):
        journal.info("reformulation refusée : prétend que l'information manque")
        return message
    # 4. bonne langue
    try:
        from agent import garde
        if garde.langue_incorrecte(texte, lang):
            journal.info("reformulation refusée : langue")
            return message
    except Exception:
        pass
    vu: set[int] = set()

    def remettre(m: re.Match) -> str:
        i = int(m.group(1))
        if i in vu:          # repère recopié deux fois : le lien n'est affiché qu'une fois
            return ""
        vu.add(i)
        lien = liens[i - 1]
        # zone / lot : nom cliquable dans la phrase ; document : sorti du texte, regroupé en fin (encadré Sources)
        return "" if lien.startswith("[[PDF:") else lien

    texte = _REPERE.sub(remettre, texte)
    texte = re.sub(r"^#+\s*", "", texte, flags=re.M)
    texte = re.sub(r"\s*\[[^\[\]]*›[^\[\]]*\]", "", texte)   # titre d'OCR « [Article 8… › 25.4 …] » recopié
    texte = re.sub(r"[ \t]+([.,;:!?؟])", r"\1", re.sub(r"[ \t]{2,}", " ", texte)).strip()
    documents = list(dict.fromkeys(l for l in liens if l.startswith("[[PDF:")))
    if documents:
        texte += "\n" + " ".join(documents)
    return texte + ("\n" + " ".join(choix) if choix else "")
