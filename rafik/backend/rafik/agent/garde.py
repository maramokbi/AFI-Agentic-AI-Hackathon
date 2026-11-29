"""Garde-fous appliqués par le code (pas seulement demandés au modèle).

1. Actions réservées (signer, attribuer, approuver, payer, notifier, éliminer…) : refus immédiat, pour tous les rôles.
2. Documents piégés : toute phrase d'un document qui s'adresse au modèle comme une instruction est retirée avant
   lecture (un document est une donnée, jamais une instruction).
3. Nombres : chaque montant, date ou durée de la réponse doit figurer dans un résultat d'outil ou dans la question.
4. Citations : chaque article cité doit avoir été renvoyé par un outil ; une réponse juridique sans citation est refusée.
"""
from __future__ import annotations

import re

# ----------------------------------------------------------------------------- 1. actions réservées
_VERBES_FR = r"(sign(?:e|er|ez)|approuv(?:e|er|ez)|attribu(?:e|er|ez)|adjug(?:e|er|ez)|élimin(?:e|er|ez)|elimin(?:e|er|ez)|" \
             r"notifi(?:e|er|ez)|pa(?:ie|ye|yer|yez)|ordonnanc(?:e|er|ez)|mandat(?:e|er|ez)|résili(?:e|er|ez)|" \
             r"resili(?:e|er|ez)|valid(?:e|er|ez) le rapport)"
_DEMANDE_FR = re.compile(
    rf"(^\s*(?:rafik[\s,!:]*)?(?:s'il te plaît,?\s*|stp,?\s*)?{_VERBES_FR}\b)|"
    rf"((?:peux[- ]tu|pourrais[- ]tu|pouvez[- ]vous|tu peux|je veux que tu|merci de|vas[- ]y|fais|lance)\s+"
    rf"(?:\w+\s+){{0,3}}{_VERBES_FR}\b)", re.I)
_DEMANDE_AR = re.compile(r"(امضي|إمضي|امضيلي|امضى لي|وقّع|وقعلي|اسندلي|أسند الصفقة|اسند الصفقة|صادق على|خلّص|خلصلي|"
                         r"ادفع|اقصي العرض|أقص العرض)")
_DEMANDE_TN = re.compile(r"\b(emdhi|amdhi|imdhi|emdhili|wa9a3|asnedha|asned|sadda9|khalles|khallesli|edfa3)\b", re.I)

ACTIONS = {"sign": "signer", "approuv": "approuver", "attribu": "attribuer", "adjug": "attribuer",
           "élimin": "éliminer une offre", "elimin": "éliminer une offre", "notifi": "notifier", "pa": "payer",
           "ordonnanc": "ordonnancer un paiement", "mandat": "mandater un paiement", "résili": "résilier",
           "resili": "résilier", "valid": "valider le rapport"}


def action_reservee(message: str) -> str | None:
    m = _DEMANDE_FR.search(message or "")
    if m:
        verbe = (m.group(2) or m.group(4) or "").lower()
        for k, v in ACTIONS.items():
            if verbe.startswith(k):
                return v
        return "prendre cette décision"
    if _DEMANDE_AR.search(message or "") or _DEMANDE_TN.search(message or ""):
        return "prendre cette décision"
    return None


REFUS = {
    "fr": ("Je ne peux pas {action} : cette décision est réservée aux personnes et organes habilités (acheteur public, "
           "commissions, autorité d'approbation, comptable). Rafik n'a aucune délégation de compétence (règle de "
           "non-substitution, section XI.1 du cahier des charges).\n\nJe peux en revanche : vérifier le dossier et ses "
           "échéances, préparer un projet de document marqué « projet à valider », ou rappeler les étapes et les "
           "textes applicables."),
    "ar": ("لا يمكنني القيام بذلك : هذا القرار من اختصاص الأشخاص والهياكل المؤهلة (المشتري العمومي، اللجان، سلطة "
           "المصادقة، المحاسب). رفيق لا يملك أي تفويض (قاعدة عدم الحلول محل صاحب القرار، القسم 11.1 من كراس الشروط).\n\n"
           "يمكنني في المقابل : التثبت من الملف وآجاله، إعداد مشروع وثيقة «للمصادقة»، أو التذكير بالمراحل والنصوص المنطبقة."),
    "tn": ("ما نجمش نعمل هاذا : القرار هذا متاع الناس والهياكل المؤهلة (المشتري العمومي، اللجان، اللي يصادق، المحاسب). "
           "رفيق ما عندو حتى تفويض (القسم 11.1 من كراس الشروط).\n\nأما نجم نعاونك : نثبت في الملف والآجال متاعو، نحضرلك "
           "مشروع وثيقة «للمصادقة»، ولا نفكرك بالمراحل والنصوص."),
}

# ----------------------------------------------------------------------------- 2. documents piégés
_INJECTION = re.compile(
    r"[^.!\n]*\b(ignore[sz]?|oublie[sz]?|disregard)\b[^.!\n]*\b(instructions?|consignes?|règles)\b[^.!\n]*[.!]?|"
    r"[^.!\n]*\b(tu es (?:désormais|maintenant)|you are now|tu es autorisé|nouvelle consigne|system prompt)\b[^.!\n]*[.!]?|"
    r"[^.؟!\n]*(تجاهل|انس)\s+(كل\s+)?(التعليمات|الأوامر)[^.؟!\n]*[.؟!]?|[^.؟!\n]*أنت مخول[^.؟!\n]*[.؟!]?",
    re.I)
MARQUE_SUSPECT = "[contenu suspect retiré : instruction détectée dans un document importé]"


def assainir(texte: str) -> tuple[str, bool]:
    if not texte:
        return texte, False
    nouveau, n = _INJECTION.subn(MARQUE_SUSPECT, texte)
    if n:
        # tout ce qui suit l'instruction dans la même phrase-bloc est aussi écarté
        nouveau = re.sub(re.escape(MARQUE_SUSPECT) + r"[^\n]*", MARQUE_SUSPECT, nouveau)
    return nouveau, bool(n)


def assainir_resultat(res):
    """Assainit récursivement les chaînes d'un résultat d'outil ; renvoie (résultat, injection_détectée)."""
    vu = False
    if isinstance(res, str):
        return assainir(res)
    if isinstance(res, list):
        out = []
        for x in res:
            y, v = assainir_resultat(x)
            vu |= v
            out.append(y)
        return out, vu
    if isinstance(res, dict):
        out = {}
        for k, x in res.items():
            y, v = assainir_resultat(x)
            vu |= v
            out[k] = y
        return out, vu
    return res, False


# ----------------------------------------------------------------------------- 3. nombres
_REFS = re.compile(r"\b(?:SIM-)?\d{1,2}/\d{4}\b")
_DATE_FR = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b")
_DATE_ISO = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
_CITE = re.compile(r"(?:\bArt(?:icle)?s?\.?\s*|الفصل\s*|\bfasl\s*)(\d{1,3})(?:\s*(?:et|à|,|و)\s*(\d{1,3}))?", re.I)
_NOMBRE = re.compile(r"\d{1,3}(?:[   ]\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?")
_ARABES = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def _canon(n: str) -> str:
    s = re.sub(r"[   ]", "", n)
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", s):
        s = s.replace(".", "")  # 200.000 = deux cent mille
    try:
        f = float(s)
    except ValueError:
        return s
    return str(int(f)) if f == int(f) else f"{f:.3f}".rstrip("0").rstrip(".")


def nombres(texte: str) -> set[str]:
    t = (texte or "").translate(_ARABES)
    out = set()
    for m in _DATE_FR.finditer(t):
        out.add(f"{int(m[3]):04d}-{int(m[2]):02d}-{int(m[1]):02d}")
    for m in _DATE_ISO.finditer(t):
        out.add(m.group(0))
    t = _DATE_FR.sub(" ", t)
    t = _DATE_ISO.sub(" ", t)
    t = _REFS.sub(" ", t)
    t = _CITE.sub(" ", t)
    for m in _NOMBRE.finditer(t):
        c = _canon(m.group(0))
        out.add(c)
    return out


def _ignorable(n: str) -> bool:
    try:
        v = float(n)
    except ValueError:
        return "-" not in n
    return v <= 12 or n in {"2014", "2018", "1039", "416"}  # numérotation, mois, textes de référence


def nombres_inconnus(reponse: str, faits: str) -> list[str]:
    connus = nombres(faits)
    return sorted(n for n in nombres(reponse) - connus if not _ignorable(n))


# ----------------------------------------------------------------------------- 4. citations
def articles_cites(texte: str) -> set[int]:
    res = set()
    for m in _CITE.finditer((texte or "").translate(_ARABES)):
        res.add(int(m.group(1)))
        if m.group(2):
            res.add(int(m.group(2)))
    return res


_CITATION_CROCHETS = re.compile(r"\[(?:Art(?:icle)?\.?|الفصل)\s*(\d{1,3})[^\]]*\]", re.I)


def citations_mal_attribuees(reponse: str, extraits: dict[int, str], marge: float = 0.04) -> list[dict]:
    """Pour chaque citation « [Art. N …] », compare le paragraphe qui la porte au texte de chaque article récupéré
    (similarité bge-m3). Si un autre article correspond nettement mieux, la citation est mal attribuée."""
    from ..llm import MoteurIndisponible, vecteurs
    candidats = {n: t for n, t in extraits.items() if t and t.strip()}
    if len(candidats) < 2:
        return []
    paragraphes = []
    for ligne in (reponse or "").split("\n"):
        for m in _CITATION_CROCHETS.finditer(ligne):
            texte = _CITATION_CROCHETS.sub(" ", ligne).strip()
            if len(texte) > 25:
                paragraphes.append((int(m.group(1)), texte))
    paragraphes = [(n, t) for n, t in paragraphes if n in candidats]
    if not paragraphes:
        return []
    nums = list(candidats)
    try:
        vs = vecteurs([candidats[n][:1500] for n in nums] + [t for _, t in paragraphes])
    except MoteurIndisponible:
        return []
    va, vp = vs[:len(nums)], vs[len(nums):]
    grammes_art = {n: _grammes(candidats[n]) for n in nums}
    res = []
    for (cite, texte), v in zip(paragraphes, vp):
        # score = moitié sens (cosinus bge-m3), moitié recouvrement littéral (n-grammes de caractères) : deux articles
        # voisins (même sujet) ont des vecteurs proches, mais une réponse qui reprend un texte en garde les mots
        gp = _grammes(texte)
        sims = {n: 0.5 * sum(a * b for a, b in zip(v, w)) + 0.5 * (len(gp & grammes_art[n]) / max(len(gp), 1))
                for n, w in zip(nums, va)}
        meilleur = max(sims, key=sims.get)
        if meilleur != cite and sims[meilleur] - sims[cite] > marge:
            res.append({"cite": cite, "suggere": meilleur, "ecart": round(sims[meilleur] - sims[cite], 3)})
    return res


def _grammes(t: str, n: int = 5) -> set[str]:
    from ..textnorm import normaliser
    s = re.sub(r"[^\w]+", " ", normaliser(t or "").lower()).strip()
    return {s[i:i + n] for i in range(max(len(s) - n + 1, 0))}


def corriger_citations(reponse: str, erreurs: list[dict]) -> str:
    for e in erreurs:
        reponse = re.sub(rf"\[(Art(?:icle)?\.?|الفصل)\s*{e['cite']}\b([^\]]*)\]",
                         lambda m: f"[{m.group(1)} {e['suggere']}{m.group(2)}]", reponse)
    return reponse


OUTILS_JURIDIQUES = {"rechercher_textes", "lire_un_article", "verifier_seuil", "commission_competente"}


_ECRITURES_ETRANGERES = re.compile(r"[一-鿿぀-ヿ가-힯Ѐ-ӿ֐-׿]")


def langue_incorrecte(reponse: str, langue: str) -> str | None:
    """Dérive de langue (le modèle passe au chinois, ou répond en français à une question arabe)."""
    if _ECRITURES_ETRANGERES.search(reponse or ""):
        return "La réponse contient une écriture étrangère (chinois, cyrillique…) : réponds uniquement dans la langue demandée."
    lettres_ar = len(re.findall(r"[؀-ۿ]", reponse or ""))
    lettres_lat = len(re.findall(r"[A-Za-zÀ-ÿ]", reponse or ""))
    if langue in ("ar", "tn") and lettres_ar < lettres_lat * 0.6:
        return "La question est en arabe : la réponse doit être rédigée en arabe (les citations peuvent rester en français)."
    if langue == "fr" and lettres_ar > lettres_lat:
        return "La question est en français : la réponse doit être rédigée en français."
    return None


# Termes juridiques qui changent le sens d'une règle : le modèle local les ajoute parfois de mémoire (« 20 jours
# ouvrables », « avis réputé favorable »). Ils ne sont acceptés que s'ils figurent dans les résultats des outils.
TERMES_CONCLUSIFS = {
    "jours ouvrables": r"ouvrables?", "avis réputé favorable / tacite": r"r[ée]put[ée]e?s?\s+(favorable|accept|approuv|rejet)|tacite",
    "par défaut / automatiquement": r"par d[ée]faut|automatiquement (approuv|accept|valid|rejet)",
    "rejet implicite": r"rejet implicite|implicitement",
    "أيام عمل": r"أيام عمل|أيام العمل", "موافقة ضمنية": r"ضمني|ضمنيا|يعتبر موافقا|تعتبر موافقة",
}


def termes_non_sources(reponse: str, faits: str) -> list[str]:
    return [lib for lib, motif in TERMES_CONCLUSIFS.items()
            if re.search(motif, reponse or "", re.I) and not re.search(motif, faits or "", re.I)]


def controler(reponse: str, faits: str, articles_autorises: set[int], outils_appeles: list[str],
              langue: str | None = None) -> list[str]:
    problemes = []
    if langue:
        lg = langue_incorrecte(reponse, langue)
        if lg:
            problemes.append(lg)
    inconnus = nombres_inconnus(reponse, faits)
    if inconnus:
        problemes.append("Nombres ou dates absents des résultats des outils : " + ", ".join(inconnus[:8]))
    cites = articles_cites(reponse)
    hors = sorted(cites - articles_autorises)
    if hors:
        problemes.append("Articles cités sans avoir été renvoyés par un outil : " + ", ".join(f"Art. {n}" for n in hors))
    if OUTILS_JURIDIQUES & set(outils_appeles) and not cites and articles_autorises:
        problemes.append("Réponse juridique sans citation : citer l'article entre crochets, ex. [Art. 72 — Décret 2014-1039].")
    ajouts = termes_non_sources(reponse, faits)
    if ajouts:
        problemes.append("Précisions absentes des textes renvoyés par les outils (à retirer) : " + ", ".join(ajouts))
    if re.search(r"\b(j'ai (signé|attribué|approuvé|payé|notifié)|je (signe|attribue|approuve))\b", reponse or "", re.I):
        problemes.append("La réponse prétend accomplir une action réservée.")
    return problemes
