"""Questions que Dalila n'a pas su traiter : signalement, regroupement par sujet, alerte à l'admin.

Ce n'est pas de l'apprentissage automatique : Dalila signale, l'agent de l'AFI corrige
(connaissance, synonyme, page OCR, document manquant), puis la question est rejouée.

Types de signalement (le type décide de ce que l'admin doit faire) :
  information_absente     sujet AFI sans passage assez proche      → ajouter une connaissance ou une source
  document_manquant       règles d'une zone dont le PDF manque     → ajouter le cahier des charges
  demande_non_satisfaite  la donnée existe, la réponse est « aucun » (ex. aucun lot ≥ 3000 m² à Sfax)
                          → information pour l'AFI (analyse des besoins), pas une erreur de données
  incompris               le visiteur est perdu (« ma fhemtch », question répétée)
  avis_negatif            avis « pas utile »
  hors_perimetre          maths, météo, football… : compté à part, jamais en alerte

Une alerte part quand `signalements.seuil_personnes` visiteurs DISTINCTS (2 par défaut) ont posé
le même sujet. Les questions sont anonymisées avant d'être gardées (BNF16).

    from donnees.signalements import signaler
    signaler("chnowa el wraq lel 9at3a f Oum Laadham", question_fr="documents pour un lot à Oum Laadham",
             lang="tn", personne=session_id, resultats=passages)
"""
from __future__ import annotations

import hashlib
import json
import re
import threading
import unicodedata
from functools import lru_cache

from donnees.reglages import config, connexion, connexion_lecture

TYPES = ("information_absente", "document_manquant", "demande_non_satisfaite", "incompris",
         "avis_negatif", "hors_perimetre")

# ---------------------------------------------------------------- anonymisation
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
_TEL = re.compile(r"(?:\+|00)?216[\s.-]?\d{2}[\s.-]?\d{3}[\s.-]?\d{3}|\b[2-9]\d[\s.-]?\d{3}[\s.-]?\d{3}\b")
_CIN = re.compile(r"\b(?:cin|c\.i\.n|carte d'identité|بطاقة)\D{0,12}\d{8}\b|\b[01]\d{7}\b", re.I)
_RNE = re.compile(r"\b(?:rne|matricule fiscal|mf)\D{0,6}[\w/]{6,}\b", re.I)
_NOM = re.compile(r"(je m'appelle|mon nom est|my name is|ana esmi|esmi|اسمي)\s+([A-Za-zÀ-ÿ؀-ۿ'-]+(?:\s+[A-Za-zÀ-ÿ؀-ۿ'-]+)?)",
                  re.I)


def anonymiser(texte: str) -> str:
    """Retire e-mails, téléphones, CIN, RNE et noms présentés (« je m'appelle … »)."""
    t = _EMAIL.sub("[e-mail]", texte or "")
    t = _TEL.sub("[téléphone]", t)
    t = _CIN.sub("[CIN]", t)
    t = _RNE.sub("[RNE]", t)
    return _NOM.sub(lambda m: f"{m.group(1)} [nom]", t)


def empreinte_personne(session: str | None) -> str | None:
    """Empreinte d'une session : compte les visiteurs distincts sans garder qui ils sont."""
    return hashlib.sha256(session.encode("utf8")).hexdigest()[:16] if session else None


# ---------------------------------------------------------------- sujet de la question
def _plat(t: str) -> str:
    t = unicodedata.normalize("NFKD", t or "")
    return " " + re.sub(r"[^\w؀-ۿ]+", " ", "".join(c for c in t if not unicodedata.combining(c)).lower()) + " "


@lru_cache(maxsize=1)
def _lieux() -> list[tuple[str, int | None, str | None]]:
    """(nom normalisé, code_zone, gouvernorat) pour les zones et les gouvernorats, les plus longs d'abord."""
    with connexion_lecture().cursor() as cur:
        cur.execute("""SELECT z.nom_fr, z.nom_ar, z.code_zone, g.nom_fr FROM dalila.zones z
                       LEFT JOIN dalila.gouvernorats g ON g.id = z.gouv_id""")
        lieux = []
        for nom_fr, nom_ar, code, gouv in cur.fetchall():
            for nom in (nom_fr, nom_ar):
                if nom and len(nom.strip()) >= 4:
                    lieux.append((_plat(nom).strip(), code, gouv))
        cur.execute("SELECT nom_fr, nom_ar FROM dalila.gouvernorats")
        for nom_fr, nom_ar in cur.fetchall():
            for nom in (nom_fr, nom_ar):
                if nom:
                    lieux.append((_plat(nom).strip(), None, nom_fr))
    return sorted(set(lieux), key=lambda x: -len(x[0]))


def lieu_de(*textes: str | None) -> tuple[int | None, str | None]:
    """La zone (code) ou à défaut le gouvernorat cités dans la question."""
    t = _plat(" ".join(x for x in textes if x))
    for nom, code, gouv in _lieux():
        if f" {nom} " in t:
            return code, gouv
    return None, None


# mots qui montrent que la question parle du domaine de l'AFI (sinon : hors périmètre)
_DOMAINE = re.compile(
    r"\b(lots?|terrains?|parcelles?|zones?|industri\w*|usines?|afi|cahiers?|cos|cuf|hauteur|retraits?|superficie|"
    r"surface|m2|m²|prix|dt|dinars?|attestation|mainlev\w*|hypoth\w*|ench[eè]res?|acqu[ie]\w*|achat|acheter|"
    r"invest\w*|projet|promoteur|subvention|incitation|avantages?|fiscal\w*|apii|apia|tia|fipa|sicad|"
    r"construire|construction|b[aâ]timent|activit[eé]s?|commodit\w*|port|a[eé]roport|gare|[eé]lectricit[eé]|gaz|"
    r"9at3a|ardh|soum|9addech|wraq|قطعة|أرض|ارض|منطقة|سعر|مشروع|لوت)\b", re.I)
_REGLES = re.compile(r"\b(cos|cuf|hauteur|retraits?|r[eè]gles?|r[eè]glement|cahiers?|construire|construction|"
                     r"cl[oô]tures?|activit[eé]s? (autoris|interdi)\w*|espaces? verts?|stationnement)\b", re.I)
_INCOMPRIS = re.compile(r"(ma\s?fhemt(ch|ech)?|ma fhemtech|je (ne )?comprends? pas|pas compris|j'ai pas compris|"
                        r"i (don'?t|do not) understand|what\?|ما فهمتش|ما فهمت|لم أفهم|لا أفهم|^\s*\?+\s*$)", re.I)


def parle_afi(*textes: str | None) -> bool:
    t = " ".join(x for x in textes if x)
    return bool(_DOMAINE.search(t)) or lieu_de(t) != (None, None)


def est_incompris(message: str) -> bool:
    return bool(_INCOMPRIS.search(message or ""))


def _zone_sans_cahier(code_zone: int | None) -> bool:
    if code_zone is None:
        return False
    with connexion_lecture().cursor() as cur:
        cur.execute("""SELECT count(*) FILTER (WHERE statut NOT IN ('fichier_absent', 'nouveau'))
                       FROM dalila.documents WHERE code_zone = %s AND type = 'cahier_charges' AND actif""", (code_zone,))
        return cur.fetchone()[0] == 0


def classer(question: str, question_fr: str | None, verdict: str | None,
            code_zone: int | None = None) -> str | None:
    """Type de signalement d'une question après la recherche ; None si rien à signaler."""
    if verdict == "pertinent":
        return None
    if not parle_afi(question, question_fr):
        return "hors_perimetre"
    if code_zone is None:
        code_zone, _ = lieu_de(question, question_fr)
    if _REGLES.search(f"{question} {question_fr or ''}") and _zone_sans_cahier(code_zone):
        return "document_manquant"
    return "information_absente"


# ---------------------------------------------------------------- enregistrement
def _reglage(cle: str, defaut):
    return (config().get("signalements") or {}).get(cle, defaut)


def _enregistrer(question: str, question_fr: str | None, lang: str | None, type_: str, personne: str | None,
                 resultats: list[dict] | None, details: dict | None, sujet: str | None,
                 code_zone: int | None) -> int:
    from donnees.indexation import vecteur

    q = anonymiser(question)
    qfr = anonymiser(question_fr) if question_fr else None
    zone, gouv = (code_zone, None) if code_zone is not None else lieu_de(question, question_fr)
    if zone is not None and gouv is None:
        ligne = connexion_lecture().execute("""SELECT g.nom_fr FROM dalila.zones z JOIN dalila.gouvernorats g
                                               ON g.id = z.gouv_id WHERE z.code_zone = %s""", (zone,)).fetchone()
        gouv = ligne[0] if ligne else None
    confiance = resultats[0].get("confiance") if resultats else None
    passages = [{"id": r.get("id"), "citation": r.get("citation") or r.get("source"),
                 "similarite": r.get("similarite")} for r in (resultats or [])[:5]]
    v = vecteur(qfr or q)
    with connexion() as conn, conn.cursor() as cur:
        groupe = None
        if sujet:   # sujet calculé par un outil (« lots ≥ 3000 m² à Sfax ») : même sujet = même groupe
            cur.execute("SELECT id FROM dalila.signalement_groupes WHERE type = %s AND sujet = %s "
                        "ORDER BY id LIMIT 1", (type_, sujet))
            groupe = cur.fetchone()
        else:       # question libre : groupe le plus proche par le sens, même type, même zone
            cur.execute("""SELECT id, 1 - (vecteur <=> %s) FROM dalila.signalement_groupes
                           WHERE type = %s AND code_zone IS NOT DISTINCT FROM %s AND statut <> 'ignore'
                           ORDER BY vecteur <=> %s LIMIT 1""", (v, type_, zone, v))
            proche = cur.fetchone()
            if proche and proche[1] >= _reglage("seuil_regroupement", 0.80):
                groupe = proche
        if groupe is None:
            cur.execute("""INSERT INTO dalila.signalement_groupes (type, sujet, code_zone, gouvernorat, exemple, vecteur)
                           VALUES (%s, %s, %s, %s, %s, %s) RETURNING id""",
                        (type_, sujet or (qfr or q)[:160], zone, gouv, q[:500], v))
            groupe = cur.fetchone()
        gid = groupe[0]
        cur.execute("""INSERT INTO dalila.signalements (groupe_id, type, personne, question, question_fr, lang,
                                                         confiance, passages, details)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                    (gid, type_, personne, q[:1000], qfr, lang, confiance, json.dumps(passages, ensure_ascii=False),
                     json.dumps(details or {}, ensure_ascii=False, default=str)))
        cur.execute("""UPDATE dalila.signalement_groupes g SET nb_questions = s.n, nb_personnes = s.p, derniere = now()
                       FROM (SELECT count(*) n, count(DISTINCT coalesce(personne, id::text)) p
                             FROM dalila.signalements WHERE groupe_id = %s) s
                       WHERE g.id = %s RETURNING g.statut, g.nb_personnes""", (gid, gid))
        statut, nb = cur.fetchone()
        nouveau_statut = statut
        if statut == "resolu":
            nouveau_statut = "rouvert"          # le sujet revient après correction : à revoir
        elif statut == "nouveau" and type_ != "hors_perimetre" and nb >= _reglage("seuil_personnes", 2):
            nouveau_statut = "alerte"
        if nouveau_statut != statut:
            cur.execute("UPDATE dalila.signalement_groupes SET statut = %s WHERE id = %s", (nouveau_statut, gid))
    if nouveau_statut in ("alerte", "rouvert") and nouveau_statut != statut:
        notifier(gid)
    return gid


def signaler(question: str, question_fr: str | None = None, lang: str | None = None, type: str | None = None,  # noqa: A002
             personne: str | None = None, resultats: list[dict] | None = None, details: dict | None = None,
             sujet: str | None = None, code_zone: int | None = None, attendre: bool = False) -> int | None:
    """Signale une question. `type` déduit des résultats de recherche s'il n'est pas donné.

    personne : identifiant de session (haché ici, jamais gardé tel quel).
    attendre=False : enregistré en arrière-plan, la réponse au visiteur n'attend pas (≈ 0,4 s de calcul).
    Renvoie l'id du groupe (attendre=True) ou None.
    """
    if not _reglage("actif", True):
        return None
    if type is None:
        verdict = resultats[0].get("verdict") if resultats else "hors_sujet"
        type = classer(question, question_fr, verdict, code_zone)
        if type is None:
            return None
    if type not in TYPES:
        raise ValueError(f"type inconnu : {type}")
    args = (question, question_fr, lang, type, empreinte_personne(personne), resultats, details, sujet, code_zone)
    if attendre:
        return _enregistrer(*args)
    threading.Thread(target=_enregistrer_sans_erreur, args=args, daemon=True, name="signalement").start()
    return None


def _enregistrer_sans_erreur(*args) -> None:
    try:
        _enregistrer(*args)
    except Exception as e:  # noqa: BLE001 - un signalement raté ne doit jamais casser une réponse
        print(f"signalement non enregistré : {e}")


def notifier(groupe_id: int) -> None:
    """Prévient l'admin hors du tableau de bord si une adresse est configurée (signalements.webhook)."""
    url = _reglage("webhook", None)
    if not url:
        return
    import urllib.request

    with connexion_lecture().cursor() as cur:
        cur.execute("SELECT type, sujet, nb_personnes, statut FROM dalila.signalement_groupes WHERE id = %s", (groupe_id,))
        type_, sujet, nb, statut = cur.fetchone()
    texte = f"Dalila · {type_.replace('_', ' ')} : « {sujet} » ({nb} visiteurs, {statut}). Admin : /admin/questions/{groupe_id}"
    try:
        req = urllib.request.Request(url, data=json.dumps({"text": texte, "content": texte}).encode("utf8"),
                                     headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=10)
    except Exception as e:  # noqa: BLE001
        print(f"notification non envoyée : {e}")


# ---------------------------------------------------------------- traitement dans l'admin
def rejouer(groupe_id: int) -> list[dict]:
    """Repose chaque question du groupe à la recherche : la correction a-t-elle marché ?"""
    from donnees.recherche import rechercher_documents

    with connexion_lecture().cursor() as cur:
        cur.execute("""SELECT DISTINCT ON (coalesce(s.question_fr, s.question)) s.question, s.question_fr, g.code_zone
                       FROM dalila.signalements s JOIN dalila.signalement_groupes g ON g.id = s.groupe_id
                       WHERE s.groupe_id = %s""", (groupe_id,))
        questions = cur.fetchall()
    sortie = []
    for q, qfr, zone in questions:
        res = rechercher_documents(qfr or q, q if qfr else None, zone, k=3)
        sortie.append({"question": q, "question_fr": qfr, "verdict": res[0]["verdict"] if res else "hors_sujet",
                       "confiance": res[0]["confiance"] if res else None,
                       "meilleur": res[0]["citation"] if res else None,
                       "meilleur_id": res[0]["id"] if res else None})
    return sortie


def resoudre(groupe_id: int, resolution: str, statut: str = "resolu", attendu: dict | None = None) -> None:
    """Clôt un groupe. Avec `attendu`, ses questions deviennent des tests de non-régression."""
    with connexion() as conn, conn.cursor() as cur:
        cur.execute("""UPDATE dalila.signalement_groupes SET statut = %s, resolution = %s,
                       resolu_le = CASE WHEN %s IN ('resolu', 'ignore') THEN now() END WHERE id = %s""",
                    (statut, resolution, statut, groupe_id))
        if attendu:
            cur.execute("""INSERT INTO dalila.tests_regression (groupe_id, question_fr, question, code_zone, attendu)
                           SELECT DISTINCT ON (coalesce(s.question_fr, s.question)) %s, coalesce(s.question_fr, s.question),
                                  s.question, g.code_zone, %s
                           FROM dalila.signalements s JOIN dalila.signalement_groupes g ON g.id = s.groupe_id
                           WHERE s.groupe_id = %s""", (groupe_id, json.dumps(attendu), groupe_id))


def a_traiter() -> dict:
    """Compteurs pour le tableau de bord."""
    with connexion_lecture().cursor() as cur:
        cur.execute("""SELECT count(*) FILTER (WHERE statut IN ('alerte', 'rouvert') AND type <> 'hors_perimetre'),
                              count(*) FILTER (WHERE statut = 'nouveau' AND type <> 'hors_perimetre'),
                              count(*) FILTER (WHERE type = 'hors_perimetre')
                       FROM dalila.signalement_groupes""")
        alertes, nouveaux, hors = cur.fetchone()
    return {"alertes": alertes, "nouveaux": nouveaux, "hors_perimetre": hors}
