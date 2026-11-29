"""Recherche dans le référentiel (RAG) : plein texte PostgreSQL (arabe + français) + similarité pgvector, fusion RRF.

Filtres appliqués AVANT que le modèle lise quoi que ce soit :
- version de l'article en vigueur à la date des faits (annexe 3 : test de version temporelle) ;
- statut de validation du document (une note non validée n'est visible que de l'administrateur juridique) ;
- documents rejetés jamais renvoyés.
"""
from __future__ import annotations

import datetime as dt
import re

from sqlalchemy import text

from .config import reglages
from .db import session
from .droits import peut
from .llm import MoteurIndisponible, vecteur
from .textnorm import normaliser

_ART = re.compile(r"(?:\bart(?:icle)?s?\.?\s*|الفصل\s*|\bfasl\s*|\bel\s*fasl\s*)(\d{1,3})\b", re.I)

_FILTRE = """
  a.valide_du <= :d AND (a.valide_au IS NULL OR a.valide_au > :d)
  AND t.statut_validation <> 'rejete'
  AND (t.statut_validation = 'valide' OR :voir_non_valides)
"""

_COLONNES = """
  p.id AS passage_id, p.langue, p.contenu, a.id AS article_id, a.numero, a.libelle, a.version, a.valide_du,
  a.valide_au, a.note_version, a.section_fr, t.code AS texte, t.titre_fr, t.titre_ar, t.rang, t.url, t.simule,
  t.statut_validation, t.organisme
"""


def articles_cites(question: str) -> list[int]:
    return [int(n) for n in _ART.findall(question or "") if 0 < int(n) < 400]


def rechercher(question: str, date_faits: dt.date | None = None, role: str = "agent_marches",
               k: int | None = None) -> list[dict]:
    r = reglages()
    k = k or r.resultats
    d = date_faits or r.aujourd_hui()
    voir = peut(role, "voir_non_valides")
    qn = normaliser(question)
    params = {"d": d, "voir_non_valides": voir, "q": qn}
    classements: list[list[int]] = []
    lignes: dict[int, dict] = {}

    with session() as s:
        # 1. articles nommés dans la question (« art. 104 », « الفصل 104 ») : priorité absolue
        nums = articles_cites(question)
        if nums:
            rows = s.execute(text(f"SELECT {_COLONNES} FROM passage p JOIN article a ON a.id = p.article_id "
                                  f"JOIN texte t ON t.id = p.texte_id WHERE t.code = 'D2014-1039' AND a.numero = ANY(:n) "
                                  f"AND {_FILTRE} ORDER BY p.langue, p.ordre"), {**params, "n": nums}).mappings().all()
            classements.append(("articles_nommes", [x["passage_id"] for x in rows]))
            lignes.update({x["passage_id"]: dict(x) for x in rows})
        # 2. plein texte : UNE seule liste (français + arabe racinisés, mots reliés par OU), classée par densité
        rows = s.execute(text(f"""
            WITH q AS (
              SELECT NULLIF(replace(websearch_to_tsquery('french', :q)::text, '&', '|'), '') AS fr,
                     NULLIF(replace(websearch_to_tsquery('arabic', :q)::text, '&', '|'), '') AS ar
            )
            SELECT {_COLONNES}, ts_rank_cd(v.doc, v.req, 32) AS rang_fts
            FROM passage p JOIN article a ON a.id = p.article_id JOIN texte t ON t.id = p.texte_id, q,
                 LATERAL (SELECT
                    CASE WHEN p.langue = 'ar' THEN to_tsvector('arabic', p.contenu_norm)
                         ELSE to_tsvector('french', p.contenu_norm) END AS doc,
                    CASE WHEN p.langue = 'ar' THEN q.ar::tsquery ELSE q.fr::tsquery END AS req) v
            WHERE v.req IS NOT NULL AND v.doc @@ v.req AND {_FILTRE}
            ORDER BY rang_fts DESC LIMIT 30"""), params).mappings().all()
        classements.append(("plein_texte", [x["passage_id"] for x in rows]))
        lignes.update({x["passage_id"]: dict(x) for x in rows})
        # 3. sens : similarité cosinus pgvector (bge-m3, multilingue : une question en tunisien trouve le texte français)
        try:
            qv = vecteur(qn)
            rows = s.execute(text(f"""
                SELECT {_COLONNES}, 1 - (p.embedding <=> CAST(:v AS vector)) AS similarite
                FROM passage p JOIN article a ON a.id = p.article_id JOIN texte t ON t.id = p.texte_id
                WHERE p.embedding IS NOT NULL AND {_FILTRE}
                ORDER BY p.embedding <=> CAST(:v AS vector) LIMIT 30"""), {**params, "v": str(qv)}).mappings().all()
            classements.append(("vecteurs", [x["passage_id"] for x in rows]))
            for x in rows:
                lignes.setdefault(x["passage_id"], dict(x))["similarite"] = float(x["similarite"])
        except MoteurIndisponible:
            pass  # mode dégradé : plein texte seul

    # fusion RRF pondérée (poids mesurés : les vecteurs retrouvent mieux les reformulations, voir mesures/)
    poids = {"vecteurs": 1.0, "plein_texte": r.poids_plein_texte, "articles_nommes": 1.0}
    score: dict[int, float] = {}
    for nom, cl in classements:
        for rang, pid in enumerate(cl):
            score[pid] = score.get(pid, 0.0) + poids[nom] / (r.k_rrf + rang + 1)
    for pid in (lignes[x]["passage_id"] for x in lignes):
        if lignes[pid]["numero"] in nums and lignes[pid]["texte"] == "D2014-1039":
            score[pid] = score.get(pid, 0) + 1.0  # article demandé explicitement

    # un résultat par article et par version (le meilleur passage), en gardant les deux langues
    res: dict[tuple, dict] = {}
    for pid in sorted(score, key=score.get, reverse=True):
        x = lignes[pid]
        cle = (x["texte"], x["numero"], x["version"])
        if cle not in res:
            res[cle] = {**_carte(x), "score": round(score[pid], 4), "extraits": {x["langue"]: x["contenu"]}}
        else:
            res[cle]["extraits"].setdefault(x["langue"], x["contenu"])
        if len(res) >= k:
            break
    # chaque article trouvé est rendu dans ses deux langues : une question en arabe reçoit aussi le texte français
    # (le modèle local raisonne mieux en français) et inversement ; la citation reste vérifiée sur le texte exact
    manquants = {(x["texte"], x["numero"], x["version"]): lignes[pid]["article_id"]
                 for pid in score for x in [lignes[pid]]}
    a_completer = {manquants[c]: (c, l) for c, v in res.items() for l in ("fr", "ar")
                   if l not in v["extraits"] and c in manquants}
    if a_completer:
        with session() as s:
            rows = s.execute(text("""SELECT DISTINCT ON (article_id, langue) article_id, langue, contenu FROM passage
                                     WHERE article_id = ANY(:ids) ORDER BY article_id, langue, ordre"""),
                             {"ids": list({aid for aid in a_completer})}).mappings().all()
        for x in rows:
            for c, v in res.items():
                if manquants.get(c) == x["article_id"]:
                    v["extraits"].setdefault(x["langue"], x["contenu"])
    return list(res.values())


def _carte(x: dict) -> dict:
    est_decret = x["texte"].startswith("D20")
    reference = f"{x['libelle']} — Décret {x['texte'][1:]}" if est_decret else f"{x['libelle']} — {x['texte']}"
    return {
        "reference": reference, "texte": x["texte"], "titre": x["titre_fr"], "titre_ar": x["titre_ar"],
        "article": x["numero"], "libelle": x["libelle"], "version": x["version"],
        "valide_du": x["valide_du"], "valide_au": x["valide_au"], "note_version": x["note_version"],
        "section": x["section_fr"], "rang": x["rang"], "url": x["url"], "simule": x["simule"],
        "statut_validation": x["statut_validation"], "organisme": x["organisme"],
    }


def lire_article(numero: int, date_faits: dt.date | None = None, texte: str = "D2014-1039",
                 role: str = "agent_marches") -> dict | None:
    d = date_faits or reglages().aujourd_hui()
    with session() as s:
        rows = s.execute(text(f"""
            SELECT a.*, t.code AS texte, t.titre_fr, t.titre_ar, t.rang, t.url, t.simule, t.statut_validation,
                   t.organisme
            FROM article a JOIN texte t ON t.id = a.texte_id
            WHERE t.code = :t AND a.numero = :n ORDER BY a.valide_du"""), {"t": texte, "n": numero}).mappings().all()
    if not rows:
        return None
    voir = peut(role, "voir_non_valides")
    rows = [r for r in rows if r["statut_validation"] == "valide" or voir]
    if not rows:
        return None
    en_vigueur = [r for r in rows if r["valide_du"] <= d and (r["valide_au"] is None or r["valide_au"] > d)]
    a = (en_vigueur or rows)[-1]
    return {
        **_carte({**a, "numero": a["numero"], "libelle": a["libelle"], "section_fr": a["section_fr"]}),
        "contenu_fr": a["contenu_fr"], "contenu_ar": a["contenu_ar"], "date_faits": d,
        "en_vigueur_a_la_date": bool(en_vigueur),
        "versions": [{"version": r["version"], "valide_du": r["valide_du"], "valide_au": r["valide_au"],
                      "note": r["note_version"]} for r in rows],
    }
