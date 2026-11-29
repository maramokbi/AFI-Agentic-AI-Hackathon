"""Chaîne complète P2. Chaque étape est relançable sans risque.

    python -m donnees.pipeline tout          # schema → import → remplir → documents → decoupage
                                             #   → traduction → indexation → verifier
    python -m donnees.pipeline indexation    # une seule étape

L'OCR est à part (long, souvent sur un autre PC) : python -m donnees.ocr.ocr_pdf --help
Après l'OCR, relancer :  python -m donnees.pipeline apres-ocr
"""
from __future__ import annotations

import sys
from pathlib import Path

from donnees.reglages import RACINE, chemin, connexion

SQL = Path(__file__).parent / "sql"


def schema() -> None:
    with connexion() as conn:
        conn.execute((SQL / "01_dalila_schema.sql").read_text(encoding="utf8"))
    print("schéma dalila prêt")


def importer() -> None:
    from donnees.import_afi import importer as imp

    dump = chemin("dump_sql")
    if not dump.exists():
        sys.exit(f"Copiez afi.sql dans {dump}")
    for nom, n in imp(dump).items():
        print(f"  afi.{nom:<24} {n:>6}")


def remplir() -> None:
    with connexion() as conn:
        conn.execute((SQL / "02_dalila_remplir.sql").read_text(encoding="utf8"))
    print("schéma dalila rempli depuis afi")


def documents() -> None:
    from donnees.documents import inventaire

    for statut, n in inventaire().items():
        print(f"  documents {statut:<16} {n}")
    from donnees.sources_pdf import liens

    print(f"  adresses publiques des PDF mises à jour : {liens()}")


def decoupage() -> None:
    from donnees.decoupage import tout_decouper

    for origine, n in tout_decouper().items():
        print(f"  chunks {origine:<16} {n} modifiés")


def traduction() -> None:
    from donnees.traduction import traduire_tout

    try:
        n, d = traduire_tout()
        print(f"  {n} chunks traduits, {d} à vérifier")
    except Exception as exc:
        print(f"  traduction impossible ({exc}). Ollama est-il lancé ? Étape ignorée.")


def regles() -> None:
    from donnees.regles import extraire_base

    for regle, n in sorted(extraire_base().items()):
        print(f"  règles {regle:<22} {n}")


def indexation() -> None:
    from donnees.indexation import indexer_tout

    print(f"  {indexer_tout()} chunks indexés")


def verifier() -> None:
    """Contrôles qualité + rapport mesures/donnees_etat.md."""
    controles = {
        "zones": "SELECT count(*) FROM dalila.zones",
        "lots": "SELECT count(*) FROM dalila.lots",
        "zones sans gouvernorat": "SELECT count(*) FROM dalila.zones WHERE gouv_id IS NULL",
        "codes lot_etape sans signification": "SELECT count(*) FROM dalila.codes WHERE champ='lot_etape' AND libelle_fr IS NULL",
        "lots disponibles (zones visibles)": "SELECT count(*) FROM dalila.v_lots l JOIN dalila.zones z USING (code_zone) WHERE l.disponible AND z.visible_carte",
        "connaissances actives": "SELECT count(*) FROM dalila.connaissances WHERE actif",
        "sources web": "SELECT count(*) FROM dalila.sources_web WHERE actif",
        "cahiers des charges lus (OCR) / cités par l'AFI": "SELECT count(*) FILTER (WHERE statut NOT IN ('fichier_absent','nouveau')) || ' / ' || count(*) FROM dalila.documents WHERE type='cahier_charges'",
        "règles extraites (zones)": "SELECT count(*) || ' (' || count(DISTINCT code_zone) || ' zones)' FROM dalila.regles_zone",
        "pages à vérifier": "SELECT count(*) FROM dalila.pages WHERE statut IN ('a_verifier','erreur')",
        "chunks": "SELECT count(*) FROM dalila.chunks",
        "chunks sans vecteur": "SELECT count(*) FROM dalila.chunks WHERE embedding IS NULL",
        "traductions à vérifier": "SELECT count(*) FROM dalila.chunks WHERE traduction_ok = false",
        # provenance : document, page, fichier, source officielle, date d'extraction, statut OCR (doit être 0)
        "chunks à la provenance incomplète (doit être 0)":
            "SELECT count(*) FROM dalila.v_chunks_provenance WHERE cardinality(manques) > 0",
        "chunks par statut de validation":
            "SELECT string_agg(statut_validation || ' ' || n, ', ' ORDER BY n DESC) FROM "
            "(SELECT statut_validation, count(*) n FROM dalila.chunks GROUP BY 1) x",
        # garde-fou : aucune colonne promoteur ne doit exister dans dalila
        "colonnes 'promoteur' dans dalila (doit être 0)":
            "SELECT count(*) FROM information_schema.columns WHERE table_schema='dalila' AND column_name ILIKE '%promoteur%'",
    }
    lignes = ["# État des données Dalila", "", "| Contrôle | Valeur |", "|---|---|"]
    with connexion() as conn, conn.cursor() as cur:
        for nom, requete in controles.items():
            cur.execute(requete)
            valeur = cur.fetchone()[0]
            lignes.append(f"| {nom} | {valeur} |")
            print(f"  {nom:<48} {valeur}")
    (RACINE / "mesures").mkdir(exist_ok=True)
    (RACINE / "mesures" / "donnees_etat.md").write_text("\n".join(lignes) + "\n", encoding="utf8")


ETAPES = {"schema": schema, "import": importer, "remplir": remplir, "documents": documents,
          "decoupage": decoupage, "traduction": traduction, "regles": regles, "indexation": indexation, "verifier": verifier}
GROUPES = {"tout": list(ETAPES), "apres-ocr": ["documents", "decoupage", "regles", "traduction", "indexation", "verifier"]}


def sources() -> None:
    """Lit les sources web jamais lues (admin et config.yaml). Hors de « tout » : elle va sur Internet."""
    from donnees.sources_web import actualiser

    print(f"  {actualiser()}")


ETAPES["sources"] = sources


def ontologie() -> None:
    """Régénère ontologie/dalila.ttl (concepts du lexique, zones, commodités) après un changement des données."""
    from ontologie.generer import generer
    from ontologie.verifier import verifier as verifier_ontologie

    graphe = generer()
    print(f"  ontologie/dalila.ttl : {len(graphe)} triplets")
    rapport = verifier_ontologie(graphe)
    (RACINE / "mesures" / "ontologie_verification.md").write_text(rapport.markdown(), encoding="utf8")
    print(f"  vérification : {rapport.erreurs} erreur(s), {rapport.avertissements} avertissement(s) "
          "→ mesures/ontologie_verification.md")


ETAPES["ontologie"] = ontologie
GROUPES["tout"].insert(GROUPES["tout"].index("verifier"), "ontologie")
GROUPES["apres-ocr"].insert(GROUPES["apres-ocr"].index("verifier"), "ontologie")


if __name__ == "__main__":
    demande = sys.argv[1:] or ["tout"]
    for nom in [e for d in demande for e in GROUPES.get(d, [d])]:
        if nom not in ETAPES:
            sys.exit(f"Étape inconnue : {nom}. Étapes : {', '.join(ETAPES)} ; groupes : {', '.join(GROUPES)}")
        print(f"== {nom}")
        ETAPES[nom]()
