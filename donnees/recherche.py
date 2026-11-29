"""Recherche hybride pour l'agent (outil `rechercher_documents` de P3).

Trois listes, fusionnées par Reciprocal Rank Fusion (RRF) :
  1. vecteur de la question française      ↔ embedding (titre + texte français)
  (+ si code_zone : les mêmes recherches limitées à la zone, pour lui donner la priorité)
  2. mots-clés de la question française    ↔ recherche plein texte Postgres (français)
  3. vecteur de la question d'origine      ↔ embedding et embedding_orig
     (rattrape une traduction ratée, ex. darija mal traduite)
Puis un reranker (bge-reranker-v2-m3, config recherche.reranker) relit les `reranker_candidats`
meilleurs passages avec la question et les reclasse : la fusion trouve large, le reranker trie fin.

Le texte renvoyé est toujours l'ORIGINAL (`texte`) : c'est lui qui fait foi pour les chiffres.

    from donnees.recherche import rechercher_documents
    rechercher_documents("activités autorisées zone El Krib", "chnowa najem na3mel fi el krib", code_zone=931803)

    python -m donnees.recherche "conditions d'achat d'un lot" --zone 931803
"""
from __future__ import annotations

import argparse
import json
import re
from functools import lru_cache

from donnees.reglages import config, connexion, connexion_lecture

COLONNES = ("id, origine, origine_id, code_zone, titre, texte, texte_fr, langue, page_debut, page_fin, url, "
            "document_id, fichier, source_officielle, extrait_le, statut_validation")
# Provenance renvoyée avec chaque passage (dates en texte ISO : le résultat part en JSON vers le modèle)
PROVENANCE = ("document_id", "fichier", "source_officielle", "extrait_le", "statut_validation")


def _filtre(code_zone: int | None, origines: list[str] | None) -> tuple[str, list]:
    conditions, params = ["nature <> 'sommaire'"], []    # table des matières : titres sans contenu
    if code_zone is not None:
        # passages de la zone demandée + passages généraux (FAQ, pages web)
        conditions.append("(code_zone = %s OR code_zone IS NULL)")
        params.append(code_zone)
    if origines:
        conditions.append("origine = ANY(%s)")
        params.append(origines)
    return " AND ".join(conditions), params


def fusion_rrf(listes: list[list[int]], k: int = 60, poids: list[float] | None = None) -> dict[int, float]:
    """Reciprocal Rank Fusion pondérée : score = somme de poids / (k + rang).

    Poids : config recherche.poids_rrf (réglés par la mesure, voir config.yaml). Rafik pèse son plein
    texte à 0,1 ; chez Dalila la mesure donne l'inverse (glossaire → mots français des documents).
    """
    poids = poids or [1.0] * len(listes)
    scores: dict[int, float] = {}
    for liste, p in zip(listes, poids):
        for rang, chunk_id in enumerate(liste):
            scores[chunk_id] = scores.get(chunk_id, 0.0) + p / (k + rang + 1)
    return scores


# « article 12 », « art. 5 », « الفصل 12 » : l'article cité est cherché par son numéro (titre du passage)
_ARTICLE = re.compile(r"(?:\barticle|\bart\.?|\bfasl|الفصل|فصل)\s*(?:n[°o]\s*)?(\d{1,3}|[٠-٩]{1,3})(?!\d)", re.I)


def articles_cites(texte: str) -> list[int]:
    """Numéros d'articles cités dans la question (chiffres arabes ou indiens)."""
    chiffres = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
    return sorted({int(m.group(1).translate(chiffres)) for m in _ARTICLE.finditer(texte or "")})


def cle_de_groupe(c: dict) -> tuple:
    """Un résultat par article : les morceaux d'un même article (même document, même titre de section)
    ne prennent qu'une place ; une fiche FAQ ou une page web, une place chacune."""
    if c.get("origine") == "cahier_charges":
        return ("cahier_charges", c.get("origine_id"), (c.get("titre") or "").strip().lower())
    return (c.get("origine"), c.get("origine_id"))


def regrouper(resultats: list[dict]) -> list[dict]:
    """Garde le meilleur passage de chaque groupe, dans l'ordre des scores."""
    vus, gardes = set(), []
    for c in resultats:
        cle = cle_de_groupe(c)
        if cle not in vus:
            vus.add(cle)
            gardes.append(c)
    return gardes


@lru_cache
def modele_reranker():
    """CrossEncoder chargé une fois ; None si désactivé (recherche.reranker vide)."""
    r = config()["recherche"]
    if not r.get("reranker"):
        return None
    from sentence_transformers import CrossEncoder

    return CrossEncoder(r["reranker"], max_length=r.get("reranker_longueur", 512))


@lru_cache
def reranker_par_defaut() -> bool:
    """recherche.reranker_actif : oui / non / auto (= GPU disponible ; sur CPU il coûte 11-19 s par question)."""
    r = config()["recherche"]
    actif = str(r.get("reranker_actif", "auto")).lower()
    if not r.get("reranker") or actif in ("non", "false", "0"):
        return False
    if actif in ("oui", "true", "1"):
        return True
    import torch

    return torch.cuda.is_available()


def reclasser(question: str, passages: list[dict], code_zone: int | None = None) -> list[dict]:
    """Note chaque (question, passage) avec le reranker ; bonus si le passage est de la zone demandée."""
    from donnees.indexation import texte_a_indexer

    r = config()["recherche"]
    paires = [(question, texte_a_indexer(p["titre"], p["texte_fr"] or p["texte"])[:2000]) for p in passages]
    notes = modele_reranker().predict(paires, batch_size=8, show_progress_bar=False)
    for p, note in zip(passages, notes):
        bonus = r.get("bonus_zone", 0.0) if code_zone is not None and p["code_zone"] == code_zone else 0.0
        p["score_reranker"] = round(float(note), 4)
        p["score"] = round(float(note) + bonus, 4)
    return sorted(passages, key=lambda p: p["score"], reverse=True)


_MOTS_VIDES = set("""le la les un une des du de d l au aux et ou en dans sur pour par avec sans que qui quoi est sont
    ce cet cette ces mon ma mes ton ta tes son sa ses notre votre leur leurs je tu il elle on nous vous ils elles se
    ne pas plus peut puis faut quel quelle quels quelles comment combien quand où ou the a an of to in for is are
    can how what which my do does i""".split())


def _racines(texte: str) -> set[str]:
    """Mots porteurs de sens, réduits à leurs 6 premières lettres (« constructions » = « construire »)."""
    from donnees.entites import plat

    return {m[:6] for m in plat(texte).split() if len(m) >= 3 and m not in _MOTS_VIDES and not m.isdigit()}


def reclasser_leger(question: str, passages: list[dict], code_zone: int | None = None) -> list[dict]:
    """Reclassement sans modèle de plus : fusion RRF + sens (similarité bge-m3 déjà calculée) + mots de la
    question présents dans le passage + bonus de zone. Environ 1 ms, contre 11 à 50 s pour le reranker
    CrossEncoder sur un PC sans carte graphique (mesures/eval_recherche.md).
    """
    r = config()["recherche"]
    poids = r.get("poids_leger", {}) or {}
    p_rrf, p_sens, p_mots = poids.get("rrf", 0.7), poids.get("sens", 0.0), poids.get("mots", 0.3)
    q = _racines(question)
    rrf_max = max((p.get("score_rrf") or 0 for p in passages), default=0) or 1
    for p in passages:
        mots = _racines(f"{p.get('titre') or ''} {p.get('texte_fr') or p.get('texte') or ''}")
        recouvrement = len(q & mots) / len(q) if q else 0.0
        bonus = r.get("bonus_zone", 0.0) if code_zone is not None and p.get("code_zone") == code_zone else 0.0
        p["score_leger"] = round(p_rrf * (p.get("score_rrf") or 0) / rrf_max + p_sens * (p.get("similarite") or 0)
                                 + p_mots * recouvrement + bonus, 4)
        p["score"] = p["score_leger"]
    return sorted(passages, key=lambda p: p["score"], reverse=True)


def lien_page(c: dict) -> str | None:
    """Lien qui ouvre le PDF à la page du passage (#page=N, compris par les lecteurs PDF des navigateurs).

    Les cahiers sont des scans sans couche texte : impossible de surligner la phrase dans le PDF
    lui-même ; ouvrir la bonne page et citer la phrase exacte est la version fiable.
    """
    if c.get("url") and c.get("origine") == "cahier_charges" and c.get("page_debut"):
        return f"{c['url']}#page={c['page_debut']}"
    return c.get("url")


def citation(c: dict) -> str:
    if c["origine"] == "cahier_charges":
        pages = f"p. {c['page_debut']}" + (f"-{c['page_fin']}" if c["page_fin"] != c["page_debut"] else "")
        return f"{c['titre'] or 'Cahier des charges'} ({pages})"
    if c["origine"] == "connaissance":
        return "FAQ AFI"
    if c["origine"] == "fiche_zone":
        return "Données AFI (zones)"
    return c["url"] or c["titre"] or c["origine"]


def verdict_de(confiance: float | None) -> str:
    """pertinent / incertain / hors_sujet selon la similarité du meilleur passage (seuils de config.yaml).

    Mesuré sur la base : questions AFI ≥ 0,566 ; questions hors sujet ≤ 0,532 (voir mesures/).
    """
    r = config()["recherche"]
    if confiance is None or confiance < r.get("seuil_hors_sujet", 0.50):
        return "hors_sujet"
    return "pertinent" if confiance >= r.get("seuil_pertinent", 0.57) else "incertain"


def elargir(question_fr: str, question_originale: str | None = None) -> str:
    """Ajoute à la recherche par mots-clés les termes des synonymes reconnus (table dalila.synonymes).

    « 9at3a », « أرض », « plot » → « lot » : la recherche plein texte trouve aussi les passages en français.
    """
    texte = f" {question_fr} {question_originale or ''} ".lower()
    try:
        lignes = connexion_lecture().execute(
            "SELECT forme, terme FROM dalila.synonymes WHERE actif").fetchall()
    except Exception:  # noqa: BLE001 - table absente : pas d'élargissement
        return question_fr
    deja = set(re.findall(r"\w+", question_fr.lower()))
    ajouts = {mot for forme, terme in lignes
              if re.search(r"(?<![\w])" + re.escape(forme.lower()) + r"(?![\w])", texte)
              for mot in terme.split() if mot.lower() not in deja}   # rien de ce qui est déjà dans la question
    return question_fr + (" " + " ".join(sorted(ajouts)) if ajouts else "")


_LIAISON_AVANT_LIEU = re.compile(r"(?:(?<!\w)(?:à|a|au|en|dans|de|du|fi|f|in|at|near|bi)|d'|في|ب)$", re.I)


def sans_le_lieu(texte: str | None, code_zone: int) -> str | None:
    """La question sans le nom de la zone (et son « à », « fi », « in » devant).

    Une fois la zone connue, elle filtre déjà les passages ; laissée dans le texte, elle pèse plus
    que le sujet : « revendre mon terrain a el krib » ressemblait d'abord à la présentation d'El Krib.
    Renvoie le texte tel quel s'il ne reste rien.
    """
    if not texte:
        return texte
    try:
        from donnees.entites import resoudre_lieux

        lieux = [l for l in resoudre_lieux(texte) if l.get("code_zone") == code_zone and "debut" in l]
    except Exception:  # noqa: BLE001
        return texte
    reste = texte
    for l in sorted(lieux, key=lambda x: x["debut"], reverse=True):
        avant = _LIAISON_AVANT_LIEU.sub("", reste[:l["debut"]].rstrip()) if reste[:l["debut"]].strip() else ""
        reste = (avant.rstrip() + " " + reste[l["fin"]:].lstrip()).strip()
    reste = re.sub(r"\s+([?!.,;:])", r"\1", re.sub(r"\s{2,}", " ", reste)).strip()
    return reste if len(re.findall(r"\w+", reste)) >= 2 else texte


def lieux_corriges(question_fr: str, question_originale: str | None = None) -> tuple[str, int | None]:
    """Question pour la recherche par mots-clés, lieux écrits sous leur nom officiel
    (« gaseline » → Kasserine), et code de la zone citée s'il y en a une.

    Les vecteurs tolèrent déjà les fautes : seule la recherche plein texte en a besoin.
    """
    try:
        from donnees.entites import corriger_lieux, resoudre_lieux

        lieux = resoudre_lieux(question_fr)
        zone = next((l["code_zone"] for l in lieux if l["type"] == "zone"), None)
        if zone is None and question_originale:
            zone = next((l["code_zone"] for l in resoudre_lieux(question_originale) if l["type"] == "zone"), None)
        return corriger_lieux(question_fr, lieux), zone
    except Exception:  # noqa: BLE001 - résolveur indisponible : la question telle quelle
        return question_fr, None


def rechercher_documents(question_fr: str, question_originale: str | None = None,
                         code_zone: int | None = None, origines: list[str] | None = None,
                         k: int | None = None, candidats: int = 30,
                         reranker: bool | None = None, leger: bool | None = None) -> list[dict]:
    """Renvoie les k meilleurs passages : texte original, traduction, source, page, url, score.

    Chaque passage porte aussi `similarite` (son propre score de sens), `confiance` (similarité du
    meilleur passage de toute la base pour cette question) et `verdict` (pertinent / incertain / hors_sujet).
    reranker : None = selon config.yaml (reranker_actif : auto = si GPU), True = forcer, False = RRF seule.
    """
    from donnees.indexation import vecteur

    r = config()["recherche"]
    k = k or r["resultats"]
    question_mots, zone_comprise = lieux_corriges(question_fr, question_originale)
    if code_zone is None:
        code_zone = zone_comprise          # « hauteur fi el kreb » : chercher d'abord chez El Krib
    filtre, params = _filtre(code_zone, origines)
    # mots tunisiens, arabes et anglais → mots français des documents (l'index plein texte est français)
    from donnees.glossaire import termes_francais

    glose = termes_francais(f"{question_fr} {question_originale or ''}")
    texte_mots = elargir(question_mots + (" " + " ".join(glose) if glose else ""), question_originale)
    from donnees.indexation import vecteurs

    poids_cfg = {"vecteurs": 1.0, "plein_texte": 1.0, "zone": 1.0, "article": 2.0} | (r.get("poids_rrf") or {})
    listes: list[list[int]] = []
    poids: list[float] = []

    def ajouter(liste: list[int], nature: str) -> None:
        listes.append(liste)
        poids.append(float(poids_cfg[nature]))

    autre = bool(question_originale and question_originale.strip() != question_fr.strip())
    # zone comprise dans la question : les vecteurs comparent le SUJET, sans le nom de la zone
    sujet_fr, sujet_o = question_fr, question_originale
    if zone_comprise is not None and zone_comprise == code_zone:
        sujet_fr = sans_le_lieu(question_fr, code_zone)
        sujet_o = sans_le_lieu(question_originale, code_zone) if autre else question_originale
    conn = connexion_lecture()
    with conn.cursor() as cur:
        # une seule passe du modèle pour la question française et la question d'origine
        if autre:
            v_fr, v_o = vecteurs([sujet_fr, sujet_o])
        else:
            v_fr, v_o = vecteur(sujet_fr), None
        cur.execute(f"SELECT id, embedding <=> %s FROM dalila.chunks WHERE embedding IS NOT NULL AND {filtre} "
                    f"ORDER BY embedding <=> %s LIMIT %s", (v_fr, *params, v_fr, candidats))
        lignes = cur.fetchall()
        ajouter([i for i, _ in lignes], "vecteurs")
        confiance = 1 - lignes[0][1] if lignes else None

        # plein texte en OU : « lot & industriel & sfax » devient « lot | industriel | sfax »
        cur.execute(
            f"""SELECT id FROM dalila.chunks,
                       to_tsquery('french', replace(plainto_tsquery('french', %s)::text, '&', '|')) q
                WHERE tsv @@ q AND {filtre} ORDER BY ts_rank_cd(tsv, q) DESC LIMIT %s""",
            (texte_mots, *params, candidats))
        ajouter([i for (i,) in cur.fetchall()], "plein_texte")

        if autre:
            cur.execute(
                f"""SELECT id, LEAST(embedding <=> %s, coalesce(embedding_orig <=> %s, 2)) AS d
                    FROM dalila.chunks WHERE embedding IS NOT NULL AND {filtre} ORDER BY d LIMIT %s""",
                (v_o, v_o, *params, candidats))
            lignes = cur.fetchall()
            ajouter([i for i, _ in lignes], "vecteurs")
            if lignes:
                confiance = max(confiance or 0, 1 - lignes[0][1])

        if code_zone is not None:
            # priorité aux passages de la zone demandée (son cahier des charges, sa fiche) :
            # deux listes de plus, limitées à la zone, s'ajoutent dans la fusion
            # passages DE la zone et passages qui la NOMMENT (page web, FAQ : table chunk_zones)
            dans_zone = ("id IN (SELECT chunk_id FROM dalila.chunk_zones WHERE code_zone = %s) "
                         "AND nature <> 'sommaire'")
            cur.execute(f"SELECT id FROM dalila.chunks WHERE embedding IS NOT NULL AND {dans_zone} "
                        "ORDER BY embedding <=> %s LIMIT %s", (code_zone, v_fr, candidats))
            ajouter([i for (i,) in cur.fetchall()], "zone")
            cur.execute(
                f"""SELECT id FROM dalila.chunks,
                       to_tsquery('french', replace(plainto_tsquery('french', %s)::text, '&', '|')) q
                   WHERE tsv @@ q AND {dans_zone} ORDER BY ts_rank_cd(tsv, q) DESC LIMIT %s""",
                (texte_mots, code_zone, candidats))
            ajouter([i for (i,) in cur.fetchall()], "plein_texte")
            # article cité par son numéro (« article 12 du cahier ») : ses passages d'abord
            numeros = articles_cites(f"{question_fr} {question_originale or ''}")
            if numeros:
                motif = r"(article|art\.?)\s*(" + "|".join(map(str, numeros)) + r")\M"
                cur.execute(f"SELECT id FROM dalila.chunks WHERE {dans_zone} AND titre ~* %s ORDER BY id LIMIT %s",
                            (code_zone, motif, candidats))
                ajouter([i for (i,) in cur.fetchall()], "article")

        scores = fusion_rrf(listes, r["k_rrf"], poids)
        avec_reranker = bool(r.get("reranker")) and (reranker_par_defaut() if reranker is None else reranker)
        # sans reranker (CPU) : reclassement léger des mêmes candidats, sans modèle de plus
        avec_leger = not avec_reranker and (r.get("reclassement_leger", True) if leger is None else leger)
        nb = r.get("reranker_candidats", 20) if (avec_reranker or avec_leger) else k
        meilleurs = sorted(scores, key=scores.get, reverse=True)[:nb]
        if not meilleurs:
            return []
        cur.execute(f"SELECT {COLONNES}, 1 - (embedding <=> %s) AS similarite FROM dalila.chunks WHERE id = ANY(%s)",
                    (v_fr, meilleurs))
        noms = [c.name for c in cur.description]
        par_id = {l[0]: dict(zip(noms, l)) for l in cur.fetchall()}
    verdict = verdict_de(confiance)
    resultats = []
    for chunk_id in meilleurs:
        c = par_id[chunk_id]
        c["score"] = c["score_rrf"] = round(scores[chunk_id], 5)
        c["similarite"] = round(float(c["similarite"]), 4) if c["similarite"] is not None else None
        c["confiance"] = round(float(confiance), 4) if confiance is not None else None
        c["verdict"] = verdict
        c["citation"] = citation(c)
        c["url_page"] = lien_page(c)
        if c.get("extrait_le") is not None:
            c["extrait_le"] = c["extrait_le"].isoformat()
        resultats.append(c)
    if avec_reranker:
        resultats = reclasser(question_fr, resultats, code_zone)
    elif avec_leger:
        resultats = reclasser_leger(texte_mots, resultats, code_zone)
    return regrouper(resultats)[:k]


def prechauffer() -> dict:
    """À appeler au démarrage de l'API : charge bge-m3 (et le reranker s'il est actif), ouvre la connexion.

    Sans ça, la première question attend environ 80 s (mesuré sur un PC 8 Go sans GPU).
    """
    import time

    from donnees.indexation import vecteur

    t = time.perf_counter()
    connexion_lecture()
    vecteur("préchauffage")
    if reranker_par_defaut():
        modele_reranker()
    rechercher_documents("préchauffage de la recherche", k=1)
    return {"ok": True, "duree_s": round(time.perf_counter() - t, 1), "reranker": reranker_par_defaut()}


def rechercher(q: str, k: int = 5, question_originale: str | None = None,
               code_zone: int | None = None) -> list[dict]:
    """Interface attendue par l'agent P3 (agent.agent.rechercher, tâche M2) : morceaux avec leur source.

    Renvoie [{"texte", "source", "url", "url_page", "page", "origine", "code_zone", "score", "document_id",
              "fichier", "source_officielle", "extrait_le", "statut_validation"}] ;
    `source` est la citation lisible (« CC-Gabes-2005.pdf — Article 11 … (p. 34) », « FAQ AFI »…).
    """
    return [{"texte": r["texte"], "source": r["citation"], "url": r["url"], "url_page": r["url_page"],
             "page": r["page_debut"], "origine": r["origine"], "code_zone": r["code_zone"], "score": r["score"],
             "confiance": r["confiance"], "verdict": r["verdict"], **{x: r.get(x) for x in PROVENANCE}}
            for r in rechercher_documents(q, question_originale, code_zone, k=k)]


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("question_fr")
    p.add_argument("--originale")
    p.add_argument("--zone", type=int)
    p.add_argument("-k", type=int)
    p.add_argument("--reranker", action=argparse.BooleanOptionalAction, default=None,
                   help="--reranker pour le forcer, --no-reranker pour l'enlever (défaut : config)")
    a = p.parse_args()
    for res in rechercher_documents(a.question_fr, a.originale, a.zone, k=a.k,
                                    reranker=a.reranker):
        print(json.dumps({x: res[x] for x in ("score", "citation", "origine", "code_zone")}, ensure_ascii=False))
        print("   ", res["texte"][:300].replace("\n", " "), "\n")


def regles_zone(code_zone: int, regles: list[str] | None = None) -> list[dict]:
    """Règles d'une zone tirées de son cahier des charges : phrase exacte + page + lien du PDF.

    regles : filtre optionnel parmi cos, cuf, hauteur_max, retrait, superficie_min, espaces_verts,
             stationnement, activites_autorisees, activites_interdites.
    L'agent cite `valeur` / `extrait` tels quels (une zone peut avoir plusieurs sous-zones).
    """
    with connexion_lecture().cursor() as cur:
        cur.execute(
            """SELECT r.regle, r.valeur, r.extrait, r.page, r.valide, d.nom_original, d.url_publique
               FROM dalila.regles_zone r JOIN dalila.documents d ON d.id = r.document_id
               WHERE r.code_zone = %s AND d.actif AND (%s::text[] IS NULL OR r.regle = ANY(%s))
               ORDER BY r.regle, r.page""", (code_zone, regles, regles))
        noms = [c.name for c in cur.description]
        return [dict(zip(noms, l)) for l in cur.fetchall()]
