"""B1 · Règles de chaque zone extraites des cahiers des charges (texte OCR).

Aucune interprétation : on garde la PHRASE EXACTE du document (et sa page). Une zone peut avoir
plusieurs sous-zones (industrielle, artisanale…) avec des valeurs différentes : l'agent cite la
phrase, il ne la résume pas en un seul chiffre. Chaque règle est `valide = false` jusqu'à
vérification dans l'admin.

  cos, cuf, hauteur_max, retrait, clotures, superficie_min, espaces_verts, stationnement → phrases chiffrées
  activites_autorisees, activites_interdites                                     → section entière

    python -m donnees.regles                 # tous les documents de la base
    python -m donnees.regles --json DOSSIER  # aperçu depuis les JSON OCR (sans base)
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from donnees.decoupage import nettoyer_pages, sections

PHRASES = {
    "cos": re.compile(r"\bC\.?\s?O\.?\s?S\b|coefficient d.occupation", re.I),
    "cuf": re.compile(r"\bC\.?\s?U\.?\s?F\b|coefficient d.utilisation", re.I),
    "hauteur_max": re.compile(r"hauteur", re.I),
    "retrait": re.compile(r"retrait|recul|prospect", re.I),
    "superficie_min": re.compile(r"(superficie|surface)s?\s+(minimale|minimum)|lots?\s+de\s+\d", re.I),
    "espaces_verts": re.compile(r"espaces?\s+(verts?|plant)|engazonn", re.I),
    "stationnement": re.compile(r"place[s]?\s+de\s+stationnement|parking", re.I),
}
CHIFFRE = {
    "cos": re.compile(r"\d+\s*%|\d+[,.]\d+|\b0\b"),
    "cuf": re.compile(r"\d+([,.]\d+)?"),
    "hauteur_max": re.compile(r"\d+([,.]\d+)?\s*(m\b|mètres|metres)|R\s*\+\s*\d", re.I),
    "retrait": re.compile(r"\d+([,.]\d+)?\s*(m\b|mètres|metres)", re.I),
    "superficie_min": re.compile(r"\d[\d\s.]*\s*(m²|m2|ha|hectares?)", re.I),
    "espaces_verts": re.compile(r"\d+\s*%"),
    "stationnement": re.compile(r"\d+\s*(place|m²|m2|%)", re.I),
}
AUTORISEES = re.compile(r"autoris(?!ation)|admis|vocation|type[s]?\s+d.activit|destination|occupations?\s+.*admises", re.I)
INTERDITES = re.compile(r"interdi|non\s+compatible|prohib", re.I)
# titre qui parle des activités (pas « Autorisation de raccordement », « enseignes », « morceler »…)
TITRE_ACTIVITE = re.compile(r"activit|vocation|destination|^\W*[\dA-Z]*[\d .\-–]*sont\s+(autoris|interdit|admis|tol[ée]r)", re.I)
EXCLUS = re.compile(r"enseigne|raccordement|morcel|autorisation\s+de|chantier", re.I)


def phrases(texte: str) -> list[str]:
    """Recolle les lignes OCR (coupées en fin de ligne) puis coupe aux fins de phrase."""
    plat = re.sub(r"-\n(?=[a-zà-ü])", "", texte)          # mot coupé par un tiret
    plat = re.sub(r"(?<![.:;!?])\n(?=[a-zà-ü0-9(])", " ", plat)  # ligne qui continue la phrase
    morceaux = []
    for ligne in plat.splitlines():
        morceaux += re.split(r"(?<=[.;!?])\s+(?=[A-ZÀ-Ü\-•✓])", ligne)
    return [m.strip(" -•✓\t") for m in morceaux if len(m.strip()) > 15]


def extraire(pages: list[tuple[int, str]]) -> list[dict]:
    pages = nettoyer_pages(pages)
    regles: list[dict] = []
    vus: set[tuple[str, str]] = set()

    def ajouter(regle, valeur, page, contexte, extrait):
        cle = (regle, contexte or "", re.sub(r"\W+", "", valeur.lower())[:200])
        if cle not in vus:
            vus.add(cle)
            regles.append(dict(regle=regle, valeur=valeur, page=page,
                               extrait=f"[{contexte}] {extrait}" if contexte else extrait))

    # contexte = zone / sous-zone courante + article : une même zone industrielle peut avoir
    # plusieurs secteurs (industriel, artisanal…) avec des hauteurs ou COS différents.
    zone_courante, article_courant = None, None
    for numero, texte in pages:
        for titre, corps in sections(texte or ""):
            if titre:
                propre = titre.strip("#* ").strip()
                if ZONE_TITRE.search(propre):
                    zone_courante = propre
                article_courant = propre
            contexte = " › ".join(dict.fromkeys(x for x in (zone_courante, article_courant) if x)) or None

            # 1. phrases chiffrées
            for p in phrases(corps):
                p = PUCE.sub("", p)
                for regle, motif in PHRASES.items():
                    if motif.search(p) and CHIFFRE[regle].search(p) and len(p) < 600:
                        regle = reclasser(regle, p)
                        if regle:
                            ajouter(regle, p, numero, contexte, p)

            # 2. sections sur les activités (titre « Sont autorisés », « Activités interdites »…)
            if titre and TITRE_ACTIVITE.search(titre) and not EXCLUS.search(titre):
                regle = "activites_interdites" if INTERDITES.search(titre) else (
                    "activites_autorisees" if AUTORISEES.search(titre) else None)
                if regle:
                    ajouter(regle, titre.strip("#* ").strip(), numero, zone_courante, corps.strip()[:2000])
    return regles


ZONE_TITRE = re.compile(r"\bzones?\b|\bsecteurs?\b|\blots?\s+(industriels?|artisana)|\btitre\s+([ivxl]+|\d+|premier)\b", re.I)
PUCE = re.compile(r"^(?:[A-Z]|[✓•▪➢›>\-–])\s+(?=[A-ZÀ-Ü])")
CLOTURE = re.compile(r"cl[ôo]tures?", re.I)
DISTANCE = re.compile(r"distance|moiti[ée]|h\s*/\s*2|retrait|recul", re.I)
LIMITE_HAUTEUR = re.compile(r"exc[ée]d|d[ée]passe|maximum|maximale|au plus|ne pourra", re.I)


def reclasser(regle: str, phrase: str) -> str | None:
    """Hauteur de clôture → clotures ; « distance ≥ hauteur du bâtiment » → retrait."""
    if regle in ("hauteur_max", "retrait") and CLOTURE.search(phrase):
        return "clotures"
    if regle == "hauteur_max" and DISTANCE.search(phrase) and not LIMITE_HAUTEUR.search(phrase):
        return "retrait"
    return regle


def extraire_base(document_ids: list[int] | None = None) -> dict[str, int]:
    from donnees.reglages import connexion

    with connexion() as conn, conn.cursor() as cur:
        if document_ids is None:
            cur.execute("SELECT id FROM dalila.documents WHERE actif AND type = 'cahier_charges' "
                        "AND statut NOT IN ('fichier_absent', 'nouveau')")
            document_ids = [i for (i,) in cur.fetchall()]
        comptes: dict[str, int] = {}
        for doc_id in document_ids:
            cur.execute("SELECT code_zone FROM dalila.documents WHERE id = %s", (doc_id,))
            (code_zone,) = cur.fetchone()
            cur.execute("SELECT numero, coalesce(texte_corrige, texte_ocr) FROM dalila.pages "
                        "WHERE document_id = %s AND statut IN ('fait', 'a_verifier', 'corrige') ORDER BY numero",
                        (doc_id,))
            regles = extraire(cur.fetchall())
            # on remplace les règles non validées ; celles validées par un humain restent
            cur.execute("DELETE FROM dalila.regles_zone WHERE document_id = %s AND NOT valide", (doc_id,))
            cur.execute("SELECT regle, valeur FROM dalila.regles_zone WHERE document_id = %s", (doc_id,))
            gardees = set(cur.fetchall())
            for r in regles:
                if (r["regle"], r["valeur"]) in gardees or code_zone is None:
                    continue
                cur.execute("INSERT INTO dalila.regles_zone (code_zone, document_id, regle, valeur, page, extrait) "
                            "VALUES (%s, %s, %s, %s, %s, %s)",
                            (code_zone, doc_id, r["regle"], r["valeur"], r["page"], r["extrait"]))
                comptes[r["regle"]] = comptes.get(r["regle"], 0) + 1
    return comptes


def pages_json(dossier: Path) -> list[tuple[int, str]]:
    fichiers = sorted(dossier.glob("*.json"), key=lambda f: int(f.stem))
    return [(int(f.stem), json.loads(f.read_text(encoding="utf8"))["texte"]) for f in fichiers]


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--json", type=Path, help="dossier donnees/sortie_ocr/json (aperçu sans base)")
    a = p.parse_args()
    if a.json:
        for d in sorted(x for x in a.json.iterdir() if x.is_dir()):
            print(f"\n===== {d.name}")
            for r in extraire(pages_json(d)):
                print(f"[{r['regle']}] p.{r['page']}: {r['valeur'][:180]}")
    else:
        for regle, n in sorted(extraire_base().items()):
            print(f"  {regle:<22} {n}")
