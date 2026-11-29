"""Routage préalable (RAG systématique) : avant que le modèle ne rédige, le code lance les outils évidents.

Un modèle local de 7 milliards de paramètres oublie parfois d'appeler un outil (surtout en arabe ou en tunisien) et
répond de mémoire. Ici, le code détecte les intentions claires et exécute lui-même les outils ; le modèle rédige à
partir de ces résultats et peut en appeler d'autres. Toute question non triviale déclenche au minimum une recherche
dans les textes : aucune réponse juridique n'est rédigée sans passages récupérés.
"""
from __future__ import annotations

import re

from ..textnorm import GLOSSAIRE_TN, normaliser_arabe

MOIS = {"janvier": 1, "février": 2, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6, "juillet": 7, "août": 8,
        "aout": 8, "septembre": 9, "octobre": 10, "novembre": 11, "décembre": 12, "decembre": 12}

_REF = re.compile(r"\b(SIM-\d{2}/\d{4}|\d{1,2}/20\d{2})\b", re.I)
_ART = re.compile(r"(?:\bart(?:icle)?\.?\s*|الفصل\s*|\bfasl\s*)(\d{1,3})\b", re.I)
_EVENEMENT = re.compile(r"(nous avons (ouvert|reçu|signé|notifié)|on a (ouvert|reçu|signé)|enregistre|حلينا|جاتنا|"
                        r"وصلنا|مضينا|سجل|قيد|7allina|7alina|jetna|wsolna|mdhina|sajjel|9ayed)", re.I)
# « qui / quelle commission » seulement : une question de délai qui mentionne une commission n'est pas une question
# sur l'organe compétent
_COMMISSION = re.compile(r"(quelle commission|commission compétente|commission competente|qui (ouvre|évalue|evalue|"
                         r"contrôle|controle|examine)|شكون|من يفتح|من يقيم|من يتولى|أي لجنة|ما هي اللجنة|اللجنة المختصة|"
                         r"chkoun|anahi lajna)", re.I)
_NATURE_MOT = re.compile(r"(travaux|étude|etude|fourniture|informati|أشغال|اشغال|دراسة|اقتناء|تزود|achghal)", re.I)
_SEUIL = re.compile(r"(simplifi|seuil|procédure|مبسط|المبسطة|عتبة|mobassta|seuil)", re.I)
_MONTANT = re.compile(r"(\d[\d\s., ]*\d|\d)\s*(?:k\s*)?(dt|dinars?|د\.?ت|دينار|mille|ألف|alf)\b", re.I)
_ALERTES = re.compile(r"(échéance|echeance|retard|alerte|dépass|depass|en retard|آجال منقضية|تأخير|تنبيه|"
                      r"cette semaine|ce mois)", re.I)
_PLAN = re.compile(r"(plan prévisionnel|plan previsionnel|prévisionnel|previsionnel|programm[ée]|prévu|prevu|"
                   r"المخطط|التقديري|مبرمج|المبرمجة|مبرمجة|planifi|lancer cette année|pas encore lanc|mkhatat)", re.I)
_ANNEE = re.compile(r"(?:(" + "|".join(MOIS) + r")\s+)?(20[01]\d|202[0-6])", re.I)


def _nature(m: str) -> str:
    if re.search(r"travaux|أشغال|اشغال|achghal|chantier", m, re.I):
        return "travaux"
    if re.search(r"informati|إعلامي|اعلامي|logiciel|TIC", m, re.I):
        return "informatique"
    if re.search(r"étude|etude|دراسة|dirasa", m, re.I):
        return "etudes"
    return "fournitures"


def _etape(m: str) -> str:
    if re.search(r"évalu|evalu|تقييم|يقيم|ta9yim", m, re.I):
        return "evaluation"
    if re.search(r"contrôl|control|مراقبة|mora9ba", m, re.I):
        return "controle"
    if re.search(r"avenant|ملحق", m, re.I):
        return "avenant"
    return "ouverture"


def _montant(m: str) -> float | None:
    x = _MONTANT.search(m)
    if not x:
        return None
    brut = re.sub(r"[\s ]", "", x.group(1))
    if "," in brut and "." not in brut:
        brut = brut.replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", brut):
        brut = brut.replace(".", "")
    try:
        v = float(brut)
    except ValueError:
        return None
    if re.search(r"mille|ألف|alf", x.group(2), re.I) or re.search(r"k\s*$", x.group(0)[:-len(x.group(2))], re.I):
        v *= 1000
    return v


def _date_faits(m: str) -> str | None:
    """« publié en mars 2016 » → 2016-03-15 (seulement pour une date passée explicite)."""
    if not re.search(r"(publi|en vigueur|à la date|a la date|lancé|lance|سنة|في)", m, re.I):
        return None
    x = _ANNEE.search(m)
    if not x:
        return None
    an = int(x.group(2))
    mois = MOIS.get((x.group(1) or "").lower(), 6)
    return f"{an:04d}-{mois:02d}-15"


def question_fr(message: str) -> str:
    """Ajoute la traduction mot à mot des termes tunisiens reconnus (utile à la recherche plein texte)."""
    m = normaliser_arabe(message.lower())
    ajouts = [sens for mot, sens in GLOSSAIRE_TN.items() if normaliser_arabe(mot) in m]
    return message + (" (" + ", ".join(dict.fromkeys(ajouts)) + ")" if ajouts else "")


def appels_prealables(message: str, contexte_ui: dict | None) -> list[tuple[str, dict]]:
    """Liste (outil, arguments) à exécuter avant la rédaction."""
    m = message or ""
    appels: list[tuple[str, dict]] = []
    if _EVENEMENT.search(m):
        return appels  # annonce d'une étape : le modèle prépare la proposition (rien n'est enregistré sans confirmation)
    refs = [r for r in _REF.findall(m)][:2]
    if not refs and contexte_ui and contexte_ui.get("marche") and re.search(
            r"(ce marché|ce dossier|le marché|point|où en|هذه الصفقة|الصفقة هذي|safka)", m, re.I):
        refs = [contexte_ui["marche"]]
    for r in refs:
        appels.append(("etat_marche", {"reference": r}))
    if _COMMISSION.search(m):
        proc = "simplifiee" if re.search(r"simplifi|مبسط|المبسطة|mobassta", m, re.I) else "ordinaire"
        appels.append(("commission_competente", {"procedure": proc, "etape": _etape(m)}))
    montant = _montant(m)
    if montant and (_SEUIL.search(m) or _NATURE_MOT.search(m)):
        appels.append(("verifier_seuil", {"nature": _nature(m), "montant_ttc": montant}))
    if _PLAN.search(m):
        appels.append(("plan_previsionnel", {"non_lances": bool(re.search(r"(pas encore|non lanc|pas lanc|(?<!\w)لم(?!\w)|لم يتم|لم تنطلق)", m, re.I))}))
    if _ALERTES.search(m) and not refs:
        appels.append(("alertes", {"horizon_jours": 30}))
    date = _date_faits(m)
    for n in [int(x) for x in _ART.findall(m)][:2]:
        appels.append(("lire_un_article", {"numero": n, **({"date_faits": date} if date else {})}))
    # RAG systématique : toute question non triviale qui ne porte pas seulement sur un marché ou les alertes
    porte_sur_donnees = (refs or _ALERTES.search(m) or _PLAN.search(m)) and not re.search(r"(art|délai|delai|règle|regle|أجل|فصل)", m, re.I)
    if len(m) > 15 and not porte_sur_donnees:
        appels.append(("rechercher_textes", {"question": question_fr(m), **({"date_faits": date} if date else {})}))
    return appels
