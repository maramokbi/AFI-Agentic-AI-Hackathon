"""Découpe les textes en passages (chunks) pour l'index de recherche.

Sources découpées :
  * cahier_charges : pages OCR (texte corrigé en priorité), découpées par article/titre,
    les tableaux Markdown ne sont jamais coupés au milieu ;
  * connaissance   : une question-réponse de la FAQ = un chunk ;
  * source_web     : pages TIA, SICAD… découpées par paragraphes ;
  * fiche_zone     : une fiche texte par zone (nom, gouvernorat, commodités) pour que
                     « une zone près du port de Sfax » retrouve la bonne zone.

Seuls les chunks dont le texte a changé perdent leur vecteur (empreinte sha1).

    python -m donnees.decoupage            # tout
    python -m donnees.decoupage --doc 12   # un document
"""
from __future__ import annotations

import argparse
import hashlib
import re

from donnees.langues import detecter_langue
from donnees.reglages import config, connexion

TITRE = re.compile(
    r"^\s*(#{1,6}\s+.+"
    r"|\**\s*(?:article|art\.)\s*(?:\d+|premier|unique|[ivxl]+)\b.*"          # Article 5, Article Premier, Article IV
    r"|\**\s*(?:chapitre|titre|section)\s+(?:[\divxl]+|premier|unique)\b.*"   # TITRE PREMIER, Chapitre II
    r"|\**\s*\d{1,2}\s*[.\-]\s*\d{1,2}\s*[-–:.]\s*\S.*"                       # 15.3 - Assainissement, 13-1 : Espaces
    r"|(?:الفصل|الباب|العنوان)\s+.+)$",
    re.I,
)
PARASITES = re.compile(r"[　-鿿가-힯＀-￯]+")  # CJK lus dans les tampons
NUMERO_PAGE = re.compile(r"^\s*[-–—]?\s*(?:page\s*)?\d{1,3}\s*(?:/\s*\d{1,3})?\s*[-–—]?\s*$", re.I)


# PP-StructureV3 écrit les tableaux en HTML et laisse des balises d'images et de mise en page.
_IMG = re.compile(r"<img\b[^>]*>", re.I | re.S)
_ENVELOPPE = re.compile(r"</?(?:div|html|body|center|span|p|tbody|thead)\b[^>]*>", re.I | re.S)
_TABLE = re.compile(r"<table\b[^>]*>(.*?)</table>", re.I | re.S)
_LIGNE_HTML = re.compile(r"<tr\b[^>]*>(.*?)</tr>", re.I | re.S)
_CELLULE = re.compile(r"<t([dh])\b([^>]*)>(.*?)</t[dh]>", re.I | re.S)
_COLSPAN = re.compile(r"colspan\s*=\s*[\"']?(\d+)", re.I)


def _table_markdown(m: re.Match) -> str:
    lignes = []
    for tr in _LIGNE_HTML.findall(m.group(1)):
        cellules = []
        for _, attrs, contenu in _CELLULE.findall(tr):
            texte = re.sub(r"<[^>]+>", " ", contenu)
            texte = re.sub(r"\s+", " ", texte).replace("|", "/").strip()
            span = _COLSPAN.search(attrs)
            cellules += [texte] + [""] * (int(span.group(1)) - 1 if span else 0)
        if any(cellules):
            lignes.append(cellules)
    if not lignes:
        return ""
    largeur = max(len(l) for l in lignes)
    lignes = [l + [""] * (largeur - len(l)) for l in lignes]
    md = ["| " + " | ".join(lignes[0]) + " |", "|" + "---|" * largeur]
    md += ["| " + " | ".join(l) + " |" for l in lignes[1:]]
    return "\n" + "\n".join(md) + "\n"


def html_vers_markdown(texte: str) -> str:
    """Tableaux HTML -> tableaux Markdown ; balises d'image et de mise en page retirées."""
    if "<" not in texte:
        return texte
    texte = _IMG.sub("", texte)
    texte = _TABLE.sub(_table_markdown, texte)
    texte = _ENVELOPPE.sub("", texte)
    return re.sub(r"\n{3,}", "\n\n", texte).strip()


def normaliser_ligne(ligne: str) -> str:
    return re.sub(r"[^\w]+", " ", ligne.lower()).strip()


def nettoyer_pages(pages: list[tuple[int, str]]) -> list[tuple[int, str]]:
    """Retire les en-têtes / pieds répétés (présents sur >= 30 % des pages) et les numéros de page."""
    pages = [(n, html_vers_markdown(t or "")) for n, t in pages]
    if len(pages) < 4:
        return pages
    compte: dict[str, int] = {}
    for _, texte in pages:
        for cle in {normaliser_ligne(l) for l in (texte or "").splitlines() if 0 < len(l.strip()) < 120}:
            if cle:
                compte[cle] = compte.get(cle, 0) + 1
    repetees = {c for c, n in compte.items() if n >= max(3, 0.3 * len(pages)) and len(c) > 3}
    propres = []
    for numero, texte in pages:
        lignes = [PARASITES.sub("", l) for l in (texte or "").splitlines()
                  if not NUMERO_PAGE.match(l) and normaliser_ligne(l.lstrip("#* ")) not in repetees]
        lignes = [l for l in lignes if l.strip()]
        propres.append((numero, "\n".join(lignes)))
    return propres


def empreinte(*parties: str | None) -> str:
    return hashlib.sha1("\x1f".join(p or "" for p in parties).encode("utf8")).hexdigest()


def blocs(texte: str) -> list[str]:
    """Paragraphes ; un tableau Markdown (lignes qui commencent par |) reste un seul bloc."""
    resultat, courant, dans_tableau = [], [], False
    for ligne in texte.splitlines():
        est_tableau = ligne.lstrip().startswith("|") or ligne.lstrip().startswith("<table")
        if not ligne.strip() and not dans_tableau:
            if courant:
                resultat.append("\n".join(courant))
                courant = []
            continue
        # changement tableau/texte, ou titre (« Article 9 : … ») : nouveau bloc.
        # Utile pour l'OCR ligne à ligne, qui ne sépare pas les paragraphes.
        nouveau_titre = not est_tableau and bool(TITRE.match(ligne)) and len(ligne) < 160
        if (est_tableau != dans_tableau or nouveau_titre) and courant:
            resultat.append("\n".join(courant))
            courant = []
        dans_tableau = est_tableau
        if ligne.strip():
            courant.append(ligne)
    if courant:
        resultat.append("\n".join(courant))
    return resultat


def sections(texte: str) -> list[tuple[str | None, str]]:
    """Coupe aux titres (Article 5, Chapitre II, # …). Renvoie (titre, corps)."""
    resultat: list[tuple[str | None, list[str]]] = [(None, [])]
    for bloc in blocs(texte):
        premiere = bloc.splitlines()[0]
        if TITRE.match(premiere) and len(premiere) < 160:
            resultat.append((premiere.lstrip("# ").strip(), [bloc]))
        else:
            resultat[-1][1].append(bloc)
    return [(t, "\n\n".join(c)) for t, c in resultat if c]


def regrouper(texte: str, taille: int, chevauchement: int) -> list[str]:
    """Regroupe les blocs jusqu'à `taille` caractères ; un bloc trop long est coupé aux phrases."""
    morceaux, courant = [], ""
    for bloc in blocs(texte):
        if len(bloc) > taille and not bloc.lstrip().startswith("|"):
            # lignes d'abord (listes), puis phrases, puis coupe dure aux espaces
            phrases = []
            for ligne in bloc.splitlines():
                for p in re.split(r"(?<=[.;:!?؟])\s+", ligne):
                    while len(p) > taille:
                        coupe = p.rfind(" ", 0, taille)
                        coupe = coupe if coupe > taille // 2 else taille
                        phrases.append(p[:coupe])
                        p = p[coupe:].lstrip()
                    phrases.append(p)
        else:
            phrases = [bloc]
        for p in phrases:
            if courant and len(courant) + len(p) + 2 > taille:
                morceaux.append(courant)
                queue = courant[-chevauchement:] if chevauchement else ""
                courant = (queue[queue.find(" ") + 1:] + "\n\n" if " " in queue else "") + p
            else:
                courant = f"{courant}\n\n{p}" if courant else p
    if courant.strip():
        morceaux.append(courant)
    return morceaux


def remplacer_chunks(cur, origine: str, origine_id: int, nouveaux: list[dict]) -> int:
    """Remplace les chunks d'une origine. Renvoie le nombre de passages dont le TEXTE a changé.

    Le vecteur suit le texte, pas la position : un passage inchangé mais décalé (un passage
    supprimé avant lui) garde son vecteur et sa traduction ; seul un texte nouveau est recalculé.
    """
    cur.execute("""SELECT rang, empreinte, embedding, embedding_orig, texte_fr, traduction_ok
                   FROM dalila.chunks WHERE origine = %s AND origine_id = %s""", (origine, origine_id))
    lignes = cur.fetchall()
    anciens = {rang: e for rang, e, *_ in lignes}
    acquis = {e: reste for _, e, *reste in lignes if reste[0] is not None}  # empreinte -> vecteurs, traduction
    modifies = 0
    for rang, c in enumerate(nouveaux):
        e = empreinte(c.get("titre"), c["texte"])
        if anciens.pop(rang, None) == e:
            continue
        langue = detecter_langue(c["texte"])
        emb, emb_orig, texte_fr, trad_ok = acquis.get(e, (None, None, None, None))
        if emb is None:
            modifies += 1
            texte_fr = c["texte"] if langue == "fr" else None
        cur.execute(
            """INSERT INTO dalila.chunks (origine, origine_id, rang, code_zone, page_debut, page_fin, titre,
                                          texte, langue, texte_fr, traduction_ok, url, empreinte,
                                          embedding, embedding_orig, maj)
               VALUES (%(origine)s, %(origine_id)s, %(rang)s, %(code_zone)s, %(page_debut)s, %(page_fin)s,
                       %(titre)s, %(texte)s, %(langue)s, %(texte_fr)s, %(trad_ok)s, %(url)s, %(empreinte)s,
                       %(emb)s, %(emb_orig)s, now())
               ON CONFLICT (origine, origine_id, rang) DO UPDATE SET
                 code_zone = excluded.code_zone, page_debut = excluded.page_debut,
                 page_fin = excluded.page_fin, titre = excluded.titre, texte = excluded.texte,
                 langue = excluded.langue, texte_fr = excluded.texte_fr, traduction_ok = excluded.traduction_ok,
                 url = excluded.url, empreinte = excluded.empreinte,
                 embedding = excluded.embedding, embedding_orig = excluded.embedding_orig, maj = now()""",
            dict(origine=origine, origine_id=origine_id, rang=rang, code_zone=c.get("code_zone"),
                 page_debut=c.get("page_debut"), page_fin=c.get("page_fin"), titre=c.get("titre"),
                 texte=c["texte"], langue=langue, texte_fr=texte_fr, trad_ok=trad_ok,
                 url=c.get("url"), empreinte=e, emb=emb, emb_orig=emb_orig),
        )
    if anciens:
        cur.execute("DELETE FROM dalila.chunks WHERE origine = %s AND origine_id = %s AND rang = ANY(%s)",
                    (origine, origine_id, list(anciens)))
    return modifies


# ---------------------------------------------------------------- par origine
def chunks_document(cur, document_id: int) -> list[dict]:
    r = config()["recherche"]
    cur.execute("SELECT code_zone, url_publique, nom_original FROM dalila.documents WHERE id = %s",
                (document_id,))
    code_zone, url, nom = cur.fetchone()
    cur.execute(
        """SELECT numero, coalesce(texte_corrige, texte_ocr) FROM dalila.pages
           WHERE document_id = %s AND statut IN ('fait', 'a_verifier', 'corrige') ORDER BY numero""",
        (document_id,))
    pages = nettoyer_pages(cur.fetchall())
    # texte continu avec repères de page, pour qu'un article à cheval sur 2 pages reste entier
    resultat = []
    sections_doc: list[tuple[str | None, list[tuple[int, str]]]] = [(None, [])]
    for numero, texte in pages:
        for titre, corps in sections(texte or ""):
            if titre:
                sections_doc.append((titre, [(numero, corps)]))
            else:
                sections_doc[-1][1].append((numero, corps))
    # regroupe les petites sections voisines (« 4.1 », « 4.2 »… d'un même article) jusqu'à ~taille_chunk :
    # un passage trop court perd son contexte et se retrouve mal. Les titres restent dans le texte.
    fusion: list[tuple[str | None, list[tuple[int, str]]]] = []
    for titre, morceaux in sections_doc:
        if not morceaux:
            continue
        if fusion:
            t_prec, m_prec = fusion[-1]
            taille_prec = sum(len(c) for _, c in m_prec)
            taille_ici = sum(len(c) for _, c in morceaux)
            if taille_prec < 700 and taille_prec + taille_ici <= r["taille_chunk"]:
                fusion[-1] = (t_prec or titre, m_prec + morceaux)
                continue
        fusion.append((titre, list(morceaux)))
    # un titre seul (« ## INTRODUCTION » en bas de page, son texte ailleurs) n'est pas un passage :
    # il est collé à la section suivante (ou à la précédente s'il est le dernier)
    complet: list[tuple[str | None, list[tuple[int, str]]]] = []
    en_attente: list[tuple[int, str]] = []
    for titre, morceaux in fusion:
        morceaux = en_attente + morceaux
        en_attente = []
        if sum(len(c.strip()) for _, c in morceaux) - len((titre or "").strip()) < 40:
            en_attente = morceaux
            continue
        complet.append((titre, morceaux))
    if en_attente:
        if complet:
            complet[-1] = (complet[-1][0], complet[-1][1] + en_attente)
        else:
            complet.append((None, en_attente))
    for titre, morceaux in complet:
        texte = "\n\n".join(c for _, c in morceaux)
        for partie in regrouper(texte, r["taille_chunk"], r["chevauchement"]):
            resultat.append(dict(code_zone=code_zone, page_debut=morceaux[0][0], page_fin=morceaux[-1][0],
                                 titre=f"{nom} — {titre}" if titre else nom, texte=partie, url=url))
    return resultat


def decouper_document(cur, document_id: int) -> int:
    n = remplacer_chunks(cur, "cahier_charges", document_id, chunks_document(cur, document_id))
    completer_provenance(cur, "cahier_charges", document_id)
    return n


def decouper_connaissances(cur) -> int:
    cur.execute("SELECT id, question, reponse FROM dalila.connaissances WHERE actif")
    lignes = cur.fetchall()
    n = sum(remplacer_chunks(cur, "connaissance", i, [dict(titre=q, texte=f"{q}\n\n{rep}")])
            for i, q, rep in lignes)
    cur.execute("DELETE FROM dalila.chunks WHERE origine = 'connaissance' AND origine_id NOT IN "
                "(SELECT id FROM dalila.connaissances WHERE actif)")
    completer_provenance(cur, "connaissance")
    return n


def decouper_sources(cur) -> int:
    r = config()["recherche"]
    cur.execute("SELECT id, titre, url, contenu FROM dalila.sources_web WHERE actif AND contenu <> ''")
    lignes = cur.fetchall()
    n = 0
    for i, titre, url, contenu in lignes:
        parties = regrouper(contenu, r["taille_chunk"], r["chevauchement"])
        n += remplacer_chunks(cur, "source_web", i, [dict(titre=titre, texte=p, url=url) for p in parties])
    cur.execute("DELETE FROM dalila.chunks WHERE origine = 'source_web' AND origine_id NOT IN "
                "(SELECT id FROM dalila.sources_web WHERE actif)")
    completer_provenance(cur, "source_web")
    return n


def fiche_zone(z: dict, commodites: list[tuple], services: list[tuple]) -> str:
    lignes = [f"Zone industrielle {z['nom_fr']} ({z['nom_ar'] or ''}), gouvernorat de {z['gouvernorat'] or '?'}."]
    if z["dev_regional"]:
        lignes.append("Zone de développement régional.")
    if z["type"]:
        lignes.append(f"Type : {z['type']}.")
    if z["superficie_totale_m2"]:
        lignes.append(f"Superficie totale : {z['superficie_totale_m2']} m².")
    for lib, lieu, dist, valeur in commodites:   # vue v_commodites : distance, capacité ou état
        if dist is not None:
            lignes.append(f"{lib} : {lieu or '?'}, à {dist} km.")
        elif valeur:
            lignes.append(f"{lib} : {valeur}.")
    for cat, nom, dist in services:
        lignes.append(f"{cat} : {nom or ''} à {dist} km.")
    return "\n".join(lignes)


def decouper_zones(cur) -> int:
    cur.execute("SELECT code_zone, nom_fr, nom_ar, gouvernorat, dev_regional, type, superficie_totale_m2 "
                "FROM dalila.v_zones")
    noms = [c.name for c in cur.description]
    zones = [dict(zip(noms, l)) for l in cur.fetchall()]
    n = 0
    for z in zones:
        cur.execute("SELECT libelle, lieu, distance_km, valeur FROM dalila.v_commodites WHERE code_zone = %s "
                    "ORDER BY distance_km IS NULL, distance_km, libelle", (z["code_zone"],))
        com = cur.fetchall()
        cur.execute("SELECT categorie, nom, distance_km FROM dalila.services_proximite WHERE code_zone = %s "
                    "AND distance_km IS NOT NULL ORDER BY distance_km LIMIT 6", (z["code_zone"],))
        serv = cur.fetchall()
        n += remplacer_chunks(cur, "fiche_zone", z["code_zone"],
                              [dict(code_zone=z["code_zone"], titre=f"Zone {z['nom_fr']}",
                                    texte=fiche_zone(z, com, serv))])
    completer_provenance(cur, "fiche_zone")
    return n


SOURCE_FAQ = "Base de connaissances AFI (dalila.connaissances)"
SOURCE_ZONES = "Données de la carte AFI (afi.sql, carte.afi.nat.tn)"

# Statut OCR d'un passage = celui de la plus faible de ses pages (une page douteuse rend le passage douteux)
_PROVENANCE_PDF = """
WITH p AS (
    SELECT c.id, max(pg.maj) AS extrait_le, min(pg.confiance) AS confiance,
           CASE WHEN bool_or(pg.statut = 'erreur') THEN 'ocr_erreur'
                WHEN bool_or(pg.statut = 'a_verifier') THEN 'ocr_a_verifier'
                WHEN bool_and(pg.statut = 'corrige') THEN 'ocr_corrige'
                ELSE 'ocr_non_relu' END AS statut
    FROM dalila.chunks c
    JOIN dalila.pages pg ON pg.document_id = c.origine_id AND pg.numero BETWEEN c.page_debut AND c.page_fin
    WHERE c.origine = 'cahier_charges' AND (%(doc)s::int IS NULL OR c.origine_id = %(doc)s)
    GROUP BY c.id)
UPDATE dalila.chunks c
SET document_id = d.id, fichier = coalesce(d.nom_original, d.fichier),
    source_officielle = CASE WHEN d.url_publique ~ '^https?://' THEN d.url_publique END,
    extrait_le = p.extrait_le, statut_validation = p.statut, confiance_ocr = p.confiance
FROM dalila.documents d, p
WHERE c.id = p.id AND d.id = c.origine_id"""

# Sommaire : au moins 3 renvois « titre ...... 12 » (pointillés ou points de suspension puis un numéro de page)
_NATURE = r"""
UPDATE dalila.chunks SET nature = CASE
    WHEN regexp_count(texte, '(\.{4,}|…{2,}|(\. ){4,})\s*\d{1,3}(?!\d)') >= 3 THEN 'sommaire' ELSE 'texte' END
WHERE origine = 'cahier_charges' AND (%(doc)s::int IS NULL OR origine_id = %(doc)s)"""

_PROVENANCE_AUTRES = {
    "source_web": """UPDATE dalila.chunks c SET document_id = NULL, fichier = NULL, source_officielle = s.url,
              extrait_le = s.maj, statut_validation = 'sans_ocr', confiance_ocr = NULL
       FROM dalila.sources_web s WHERE c.origine = 'source_web' AND s.id = c.origine_id""",
    "connaissance": f"""UPDATE dalila.chunks c SET document_id = NULL, fichier = NULL, source_officielle = '{SOURCE_FAQ}',
               extrait_le = k.maj, statut_validation = 'sans_ocr', confiance_ocr = NULL
        FROM dalila.connaissances k WHERE c.origine = 'connaissance' AND k.id = c.origine_id""",
    "fiche_zone": f"""UPDATE dalila.chunks c SET document_id = NULL, fichier = NULL, source_officielle = '{SOURCE_ZONES}',
               extrait_le = z.maj, statut_validation = 'sans_ocr', confiance_ocr = NULL
        FROM dalila.zones z WHERE c.origine = 'fiche_zone' AND z.code_zone = c.origine_id""",
}


def completer_provenance(cur, origine: str | None = None, document_id: int | None = None) -> int:
    """Écrit sur chaque passage d'où il vient : document, fichier, source officielle, date d'extraction,
    statut de validation OCR. Recalculé à chaque découpage : un passage dont seul le statut de ses pages
    a changé (page relue dans l'admin) est mis à jour même si son texte est le même.

    origine : une seule origine (cahier_charges, source_web, connaissance, fiche_zone) ; None = toutes.
    document_id : un seul cahier des charges. Renvoie le nombre de passages mis à jour.
    """
    n = 0
    if origine in (None, "cahier_charges"):
        cur.execute(_PROVENANCE_PDF, {"doc": document_id})
        n += cur.rowcount
        cur.execute(_NATURE, {"doc": document_id})
    for nom, requete in _PROVENANCE_AUTRES.items():
        if origine in (None, nom):
            cur.execute(requete)
            n += cur.rowcount
    return n


def noms_de_zones(cur) -> dict[str, set[int]]:
    """Nom de zone (sans accents, minuscules) → codes des zones qui le portent.

    Écartés : les noms de moins de 4 lettres et ceux d'un gouvernorat (« Gabès » dans une page web
    parle de la région, pas forcément de la zone « GABES »).
    """
    from donnees.entites import plat

    cur.execute("SELECT plat_nom FROM (SELECT nom_fr AS plat_nom FROM dalila.gouvernorats "
                "UNION SELECT nom_ar FROM dalila.gouvernorats) g WHERE plat_nom IS NOT NULL")
    gouvernorats = {plat(n) for (n,) in cur.fetchall()}
    cur.execute("SELECT code_zone, nom_fr, nom_ar FROM dalila.zones")
    noms: dict[str, set[int]] = {}
    for code, *libelles in cur.fetchall():
        for nom in filter(None, libelles):
            cle = plat(nom)
            if len(cle.replace(" ", "")) >= 4 and cle not in gouvernorats:
                noms.setdefault(cle, set()).add(code)
    return noms


def relier_zones(cur) -> dict[str, int]:
    """Remplit dalila.chunk_zones : zone d'origine de chaque passage + zones nommées dans les passages
    sans zone (pages web, FAQ). Recalculé entièrement : rapide (quelques milliers de passages)."""
    from donnees.entites import plat

    cur.execute("DELETE FROM dalila.chunk_zones")
    cur.execute("""INSERT INTO dalila.chunk_zones (chunk_id, code_zone, lien)
                   SELECT c.id, c.code_zone, 'origine' FROM dalila.chunks c
                   JOIN dalila.zones z ON z.code_zone = c.code_zone""")
    origine = cur.rowcount
    noms = noms_de_zones(cur)
    motifs = [(re.compile(r"(?<!\w)" + re.escape(nom) + r"(?!\w)"), codes) for nom, codes in noms.items()]
    cur.execute("SELECT id, coalesce(titre, '') || ' ' || texte FROM dalila.chunks WHERE code_zone IS NULL")
    liens = set()
    for chunk_id, texte in cur.fetchall():
        texte = plat(texte)
        liens |= {(chunk_id, code) for motif, codes in motifs if motif.search(texte) for code in codes}
    cur.executemany("INSERT INTO dalila.chunk_zones (chunk_id, code_zone, lien) VALUES (%s, %s, 'mention') "
                    "ON CONFLICT DO NOTHING", sorted(liens))
    return {"origine": origine, "mention": len(liens)}


def tout_decouper() -> dict[str, int]:
    with connexion() as conn, conn.cursor() as cur:
        cur.execute("SELECT id FROM dalila.documents WHERE actif AND statut NOT IN ('fichier_absent', 'nouveau')")
        docs = [i for (i,) in cur.fetchall()]
        resultat = {
            "cahier_charges": sum(decouper_document(cur, d) for d in docs),
            "connaissance": decouper_connaissances(cur),
            "source_web": decouper_sources(cur),
            "fiche_zone": decouper_zones(cur),
        }
        liens = relier_zones(cur)
        print(f"  liens passage ↔ zone : {liens['origine']} d'origine, {liens['mention']} par mention du nom")
        return resultat


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--doc", type=int)
    a = p.parse_args()
    if a.doc:
        with connexion() as conn, conn.cursor() as cur:
            print(f"{decouper_document(cur, a.doc)} chunks modifiés")
    else:
        for origine, n in tout_decouper().items():
            print(f"{origine:<16} {n} chunks modifiés")
