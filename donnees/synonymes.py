"""Synonymes qui élargissent la recherche par mots-clés : ce que le visiteur écrit → le mot des documents.

Source : le lexique de P1 (`langue/lexique.csv` : forme, ecriture, dialecte, concept, statut) et les
ajouts faits dans l'admin. Seuls les concepts du domaine sont gardés (« Lot », « Prix »,
« Commodite:Port »…) ; les mots outils (« Vouloir », « Combien », « Ou ») n'aident pas à chercher.

    python -m donnees.synonymes                       # importe langue/lexique.csv
    python -m donnees.synonymes chemin/lexique.csv
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

from donnees.reglages import RACINE, connexion

# concept de l'ontologie → mots des cahiers des charges et de la FAQ (en français)
TERMES = {
    "Lot": "lot terrain", "Prix": "prix", "Surface": "superficie",
    "Projet": "projet", "Incitation": "incitations avantages", "Financement": "financement",
    "Commodite:Port": "port", "Commodite:Aeroport": "aéroport", "Commodite:Electricite": "électricité",
    "Commodite:Eau": "eau", "Commodite:Gaz": "gaz", "Commodite:Gare": "gare",
    "Demarche:Acquisition": "acquisition", "Demarche:Documents": "documents pièces",
    "Demarche:Procedure": "procédure", "Demarche:Encheres": "enchères",
    "ServiceAFI:Mainlevee": "mainlevée", "ServiceAFI:InsertionHypotheque": "hypothèque",
    "ServiceAFI:SituationFonciere": "situation foncière", "ServiceAFI:CopieConforme": "copie conforme",
    "Secteur:Peche": "pêche", "Secteur:Agroalimentaire": "agroalimentaire", "Secteur:Textile": "textile",
}
MOTS_OUTILS = {"Vouloir", "Chercher", "Combien", "Ou"}


def terme_de(concept: str) -> str | None:
    """Les lieux sont reconnus à part (signalements.lieu_de) : pas de synonyme pour eux."""
    if concept in MOTS_OUTILS or concept.startswith("Lieu"):
        return None
    if concept in TERMES:
        return TERMES[concept]
    famille, _, nom = concept.partition(":")
    if famille == "Organisme" and nom:
        return nom          # Organisme:APII → APII
    return None


def importer_lexique(fichier: Path | None = None) -> int:
    fichier = fichier or RACINE / "langue" / "lexique.csv"
    if not fichier.exists():
        print(f"lexique introuvable : {fichier} (branche p1-langue)")
        return 0
    n = 0
    with fichier.open(encoding="utf8") as f, connexion() as conn, conn.cursor() as cur:
        for ligne in csv.DictReader(f):
            terme = terme_de(ligne.get("concept", ""))
            forme = (ligne.get("forme") or "").strip()
            # une forme française n'apprend rien à une recherche faite en français
            if not terme or not forme or forme.lower() == terme.lower() or ligne.get("dialecte") == "fr":
                continue
            cur.execute("""INSERT INTO dalila.synonymes (forme, terme, concept, langue, origine)
                           VALUES (%s, %s, %s, %s, 'lexique_p1') ON CONFLICT (forme, terme) DO NOTHING""",
                        (forme, terme, ligne["concept"], ligne.get("dialecte")))
            n += cur.rowcount
    print(f"{n} synonymes ajoutés depuis {fichier.name}")
    return n


def ajouter(forme: str, terme: str, concept: str | None = None, langue: str | None = None) -> None:
    with connexion() as conn, conn.cursor() as cur:
        cur.execute("""INSERT INTO dalila.synonymes (forme, terme, concept, langue, origine) VALUES (%s, %s, %s, %s, 'admin')
                       ON CONFLICT (forme, terme) DO UPDATE SET actif = true""", (forme.strip(), terme.strip(), concept, langue))


if __name__ == "__main__":
    importer_lexique(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
