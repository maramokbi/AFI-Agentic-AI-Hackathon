"""Inventaire des PDF : relie les fichiers de donnees/pdf aux lignes de dalila.documents.

Rangement attendu :  donnees/pdf/<type>/<code_zone>__<nom>.pdf
                     ex. donnees/pdf/cahier_charges/931803__cc-elkrib-2020-compressed.pdf

    python -m donnees.documents
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

from donnees.reglages import chemin, config, connexion


def empreinte_fichier(fichier: Path) -> str:
    h = hashlib.sha256()
    with fichier.open("rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def nombre_pages(fichier: Path) -> int:
    import pymupdf as fitz

    with fitz.open(fichier) as pdf:
        return pdf.page_count


def code_zone_du_nom(nom: str) -> int | None:
    m = re.match(r"(\d+)__", nom)
    return int(m.group(1)) if m else None


def oublier_contenu(cur, document_id: int) -> None:
    """Le PDF a changé : on efface pages, chunks et règles pour tout refaire."""
    cur.execute("DELETE FROM dalila.chunks WHERE origine = 'cahier_charges' AND origine_id = %s", (document_id,))
    cur.execute("DELETE FROM dalila.regles_zone WHERE document_id = %s", (document_id,))
    cur.execute("DELETE FROM dalila.pages WHERE document_id = %s", (document_id,))


def enregistrer(fichier: Path, cur, type_doc: str | None = None, nom_original: str | None = None) -> int:
    """Ajoute ou met à jour un PDF. Renvoie l'id du document."""
    racine = chemin("pdf")
    relatif = fichier.resolve().relative_to(racine.resolve()).as_posix()
    type_doc = type_doc or (relatif.split("/")[0] if "/" in relatif else "cahier_charges")
    sha = empreinte_fichier(fichier)
    pages = nombre_pages(fichier)
    cur.execute("SELECT id, sha256 FROM dalila.documents WHERE fichier = %s", (relatif,))
    ligne = cur.fetchone()
    if ligne is None:
        cur.execute(
            """INSERT INTO dalila.documents (code_zone, type, fichier, nom_original, sha256, nb_pages,
                                             langues_ocr, statut)
               VALUES (%s, %s, %s, %s, %s, %s, %s, 'nouveau') RETURNING id""",
            (code_zone_du_nom(fichier.name), type_doc, relatif, nom_original or fichier.name, sha, pages,
             config()["ocr"]["langues_defaut"]),
        )
        return cur.fetchone()[0]
    doc_id, ancien_sha = ligne
    if ancien_sha != sha:
        if ancien_sha is not None:
            oublier_contenu(cur, doc_id)
        cur.execute(
            "UPDATE dalila.documents SET sha256 = %s, nb_pages = %s, statut = 'nouveau', maj = now() WHERE id = %s",
            (sha, pages, doc_id),
        )
    return doc_id


def inventaire() -> dict[str, int]:
    racine = chemin("pdf")
    racine.mkdir(parents=True, exist_ok=True)
    presents = set()
    with connexion() as conn, conn.cursor() as cur:
        for fichier in sorted(racine.rglob("*.pdf")):
            presents.add(fichier.resolve().relative_to(racine.resolve()).as_posix())
            enregistrer(fichier, cur)
        cur.execute("SELECT id, fichier FROM dalila.documents")
        absents = [i for i, f in cur.fetchall() if f not in presents]
        cur.execute(
            "UPDATE dalila.documents SET statut = 'fichier_absent' WHERE id = ANY(%s) AND statut <> 'fichier_absent'",
            (absents,),
        )
        cur.execute("SELECT statut, count(*) FROM dalila.documents GROUP BY 1 ORDER BY 1")
        return dict(cur.fetchall())


if __name__ == "__main__":
    for statut, n in inventaire().items():
        print(f"{statut:<16} {n}")
