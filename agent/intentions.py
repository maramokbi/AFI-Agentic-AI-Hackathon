"""Intentions du visiteur reconnues par le sens (bge-m3), quelle que soit la langue ou l'orthographe.

Routeur sémantique : chaque intention a des exemples en français, anglais, arabe, tunisien (lettres arabes et
arabizi), allemand et turc. La question est comparée aux exemples (similarité cosinus des vecteurs bge-m3, le
modèle déjà chargé pour la recherche dans les documents) : l'intention la plus proche est retenue si elle est
nettement au-dessus des autres. Aucun appel au LLM, environ 0,2 s sur un PC sans carte graphique.

Ce routeur ne sert que lorsque les règles (mots-clés, concepts du lexique, lieux) n'ont rien décidé : les
questions claires restent instantanées. Sans sentence-transformers, il ne répond rien (None).

    from agent.intentions import classer
    classer("chkoun rbe7 el match lbere7")  →  Intention(nom="hors_sujet", score=0.71, marge=0.12)
"""
from __future__ import annotations

import threading
from dataclasses import dataclass
from functools import lru_cache
from typing import Optional

SEUIL = 0.62     # similarité minimale avec l'exemple le plus proche
MARGE = 0.025    # écart minimal avec la deuxième intention : sinon, la question est ambiguë

EXEMPLES: dict[str, list[str]] = {
    "service_hypotheque": [
        "pour obtenir un crédit, la banque veut une attestation", "attestation d'insertion d'hypothèque",
        "the bank needs a paper before giving me credit", "mortgage certificate for the bank",
        "المصرف يريد شهادة قبل منحي التمويل", "البانكة حبت شهادة باش تمدلي الفلوس",
        "el banka t7eb wra9a bech ta3tini credit", "die Bank braucht eine Bescheinigung für das Darlehen",
        "banka kredi vermeden önce bir belge istiyor",
    ],
    "service_mainlevee": [
        "attestation de mainlevée", "lever l'hypothèque sur mon terrain", "release of mortgage certificate",
        "كيف أرفع الرهن عن عقاري", "kifech na3mel bech nna7i el rahn", "Löschung der Hypothek",
    ],
    "service_copie_conforme": [
        "copie conforme du contrat de vente", "certified copy of my sale contract", "أريد نسخة رسمية من عقد الشراء",
        "n7eb nos5a mte3 el contrat", "beglaubigte Kopie des Kaufvertrags",
    ],
    "service_situation_fonciere": [
        "attestation de situation foncière", "certificat de situation foncière du lot", "land status certificate",
        "شهادة في الوضعية العقارية",
    ],
    "service_acte_precision": [
        "acte de précision ou contrat final", "titre foncier indépendant pour mon lot", "contrat définitif du lot",
        "عقد التدقيق أو العقد النهائي",
    ],
    "service_leasing": [
        "autorisation de vente pour une société de leasing", "leasing sale authorisation", "ترخيص في البيع لشركة إيجار مالي",
    ],
    "encheres": [
        "déroulement d'une adjudication publique de terrains", "participer à une enchère de lots", "public auction of industrial lots",
        "البيع بالمزاد العلني للمقاسم", "kifech nechri fel mazad", "Versteigerung von Grundstücken", "açık artırma",
    ],
    "documents_achat": [
        "liste des pièces du dossier d'acquisition", "pièces à fournir pour l'acquisition d'un terrain",
        "ce qu il faut remplir comme conditions avant l achat", "étapes pour acquérir un lot",
        "which papers are needed to purchase land", "how to buy an industrial lot",
        "ما الملف الذي يجب تقديمه لاقتناء مقسم", "شنية الوثائق اللي لازمني باش نشري أرض",
        "chnowa el wra9 elli lazmin bech nechri lot", "Welche Unterlagen brauche ich für den Kauf",
        "arsa satın almak için hangi belgeler",
    ],
    "contact": [
        "je veux parler à un conseiller de l'agence", "numéro de téléphone de l'agence", "adresse du siège de l'AFI",
        "phone number of the agency", "how can I reach the agency", "كيف أتصل بالوكالة", "رقم هاتف الوكالة",
        "kifech nkallem l'AFI", "Telefonnummer der AFI", "AFI iletişim",
    ],
    "recherche_zones": [
        "je cherche un terrain industriel", "quelles zones industrielles avez-vous", "lots disponibles dans la région",
        "où installer mon usine", "I am looking for industrial land", "where can I build a factory",
        "نحب قطعة أرض صناعية", "أين توجد المناطق الصناعية", "n7eb 9at3a ardh l'usine", "win nal9a terrain",
        "Ich suche ein Grundstück für eine Fabrik", "fabrika için arsa arıyorum",
    ],
    "prix": [
        "combien coûte le mètre carré", "quel est le prix d'un lot", "prix du terrain industriel",
        "what is the price per square meter", "قداش السوم متاع المتر", "كم سعر المتر المربع",
        "9adech soum el metre", "Wie viel kostet der Quadratmeter", "metrekare fiyatı ne kadar",
    ],
    "incitations": [
        "exonérations d'impôts pour un projet industriel", "incitations à l'investissement industriel", "subventions de l'État",
        "primes pour les zones de développement régional", "tax incentives for industrial investment",
        "ما هي الحوافز والامتيازات الجبائية", "شنوة الدعم اللي تعطيه الدولة", "chnowa el avantages mte3 el investissement",
        "Steuervorteile für Investitionen", "yatırım teşvikleri",
    ],
    "regles_construction": [
        "hauteur maximale des constructions", "règles de construction sur le lot", "coefficient d'occupation du sol",
        "combien d'étages je peux construire", "retrait par rapport à la clôture", "building height limit",
        "ما هو أقصى ارتفاع للبناء", "9addech men tabe9 najjem nbni", "قداش نجم نبني", "maximale Bauhöhe",
    ],
    "obligations_delais": [
        "dans combien de temps dois-je terminer les travaux", "obligations de l'acquéreur d'un lot", "ai-je le droit de céder mon lot à un autre",
        "que se passe-t-il si je ne construis pas", "deadline to finish building on my land", "can I sell my plot",
        "ما هي آجال البناء", "najjem nbadel el terrain l'ghiri", "Frist für den Baubeginn",
    ],
    "salutation": [
        "bonjour", "bonsoir", "salut Dalila", "hello", "hi there", "مرحبا", "السلام عليكم", "3aslema", "ahla",
        "merci beaucoup", "thank you", "شكرا", "y3aychek", "yaatik saha", "Guten Tag", "merhaba",
    ],
    "hors_sujet": [
        "quel temps fait-il demain", "qui a gagné le match hier", "donne-moi une recette de cuisine",
        "raconte-moi une blague", "quelle est la population du Japon", "will it rain tomorrow",
        "who won the football game", "شكون ربح الماتش البارح", "كيفاش نطيب الكسكسي", "chkoun lab el match l'ekher",
        "kifech na3mel couscous", "wie ist das Wetter", "maçı kim kazandı",
    ],
}


@dataclass(frozen=True)
class Intention:
    nom: str
    score: float      # similarité avec l'exemple le plus proche
    marge: float      # écart avec la deuxième intention


_VERROU = threading.Lock()


def _encodeur():
    """Fonction texte(s) → vecteurs normalisés (bge-m3 de la recherche) ; None si indisponible."""
    try:
        from donnees.indexation import vecteurs
        return vecteurs
    except Exception:   # sentence-transformers absent : pas de routeur sémantique
        return None


@lru_cache(maxsize=1)
def _exemples_vectorises():
    """(noms, matrice des vecteurs des exemples) ; calculé une fois (environ 8 s au préchauffage)."""
    encoder = _encodeur()
    if encoder is None:
        return None
    noms = [nom for nom, ex in EXEMPLES.items() for _ in ex]
    with _VERROU:
        matrice = encoder([e for ex in EXEMPLES.values() for e in ex])
    return noms, matrice


def prechauffer() -> bool:
    return _exemples_vectorises() is not None


def classer(question: str, vecteur=None) -> Optional[Intention]:
    """Intention de la question, ou None (routeur indisponible, question ambiguë ou trop éloignée des exemples).

    vecteur : vecteur bge-m3 de la question s'il est déjà calculé (évite un second calcul).
    """
    if not (question or "").strip():
        return None
    base = _exemples_vectorises()
    if base is None:
        return None
    noms, matrice = base
    if vecteur is None:
        encoder = _encodeur()
        vecteur = encoder([question])[0]
    sims = matrice @ vecteur
    meilleurs: dict[str, float] = {}
    for nom, s in zip(noms, sims):
        if float(s) > meilleurs.get(nom, -1.0):
            meilleurs[nom] = float(s)
    classement = sorted(meilleurs.items(), key=lambda x: x[1], reverse=True)
    (premier, score), (_, second) = classement[0], classement[1]
    if score < SEUIL or score - second < MARGE:
        return None
    return Intention(premier, round(score, 3), round(score - second, 3))
