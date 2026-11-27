"""Calcul des vecteurs bge-m3 sur le GPU de Kaggle quand le PC est trop lent.

    python -m donnees.vecteurs_kaggle exporter   → donnees/sortie_ocr/kaggle/embed_dataset/passages.jsonl
    (dataset privé + notebook dalila-embed-gpu, voir notebook_embed())
    python -m donnees.vecteurs_kaggle importer CHEMIN/vecteurs.npz

Même modèle (BAAI/bge-m3), même texte, normalisation et longueur max qu'en local
(donnees/indexation.py) : les vecteurs sont compatibles avec les questions encodées sur le PC.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from donnees.indexation import texte_a_indexer
from donnees.reglages import RACINE, connexion

DOSSIER = RACINE / "donnees" / "sortie_ocr" / "kaggle"


def utilisateur_kaggle() -> str:
    """Compte Kaggle de la personne qui lance le calcul (KAGGLE_USERNAME, ou ~/.kaggle/kaggle.json)."""
    import os

    if os.environ.get("KAGGLE_USERNAME"):
        return os.environ["KAGGLE_USERNAME"]
    fichier = Path.home() / ".kaggle" / "kaggle.json"
    if fichier.exists():
        return json.loads(fichier.read_text(encoding="utf8"))["username"]
    sys.exit("Définir KAGGLE_USERNAME (dans .env ou l'environnement)")


def exporter() -> Path:
    sortie = DOSSIER / "embed_dataset" / "passages.jsonl"
    sortie.parent.mkdir(parents=True, exist_ok=True)
    with connexion() as conn, conn.cursor() as cur:
        cur.execute("""SELECT id, titre, coalesce(texte_fr, texte), texte, langue FROM dalila.chunks
                       WHERE embedding IS NULL AND (langue = 'fr' OR texte_fr IS NOT NULL) ORDER BY id""")
        lignes = cur.fetchall()
    with sortie.open("w", encoding="utf8") as f:
        for i, titre, fr, orig, langue in lignes:
            f.write(json.dumps({"id": i, "fr": texte_a_indexer(titre, fr),
                                "orig": texte_a_indexer(titre, orig) if langue != "fr" else None},
                               ensure_ascii=False) + "\n")
    (sortie.parent / "dataset-metadata.json").write_text(json.dumps(
        {"title": "dalila-passages", "id": f"{utilisateur_kaggle()}/dalila-passages", "licenses": [{"name": "other"}]}),
        encoding="utf8")
    print(f"{len(lignes)} passages -> {sortie}")
    return sortie


def importer(npz: Path) -> int:
    import numpy as np

    d = np.load(npz)
    ids, fr = d["ids"], d["fr"].astype("float32")
    orig_ids = set(d["orig_ids"].tolist()) if "orig_ids" in d else set()
    orig = dict(zip(d["orig_ids"].tolist(), d["orig"].astype("float32"))) if orig_ids else {}
    with connexion() as conn, conn.cursor() as cur:
        for k, chunk_id in enumerate(ids.tolist()):
            cur.execute("UPDATE dalila.chunks SET embedding = %s, embedding_orig = %s WHERE id = %s",
                        (fr[k], orig.get(chunk_id), chunk_id))
    print(f"{len(ids)} vecteurs chargés")
    return len(ids)


if __name__ == "__main__":
    {"exporter": lambda: exporter(), "importer": lambda: importer(Path(sys.argv[2]))}[sys.argv[1]]()
