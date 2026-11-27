"""Calcule les vecteurs bge-m3 des chunks qui n'en ont pas encore (nouveaux ou modifiés).

  embedding      = vecteur de « titre + texte français » (texte_fr, ou texte si déjà en français)
  embedding_orig = vecteur de l'original, seulement si le chunk n'est pas en français

    python -m donnees.indexation
"""
from __future__ import annotations

from functools import lru_cache

from donnees.reglages import config, connexion

LOT = 32


@lru_cache
def modele():
    from sentence_transformers import SentenceTransformer

    m = SentenceTransformer(config()["recherche"]["embeddings"])
    m.max_seq_length = 1024  # nos passages font < 1 400 caractères ; 8192 par défaut ralentit le CPU
    return m


def vecteurs(textes: list[str]):
    return modele().encode(textes, batch_size=16, normalize_embeddings=True, show_progress_bar=False)


def vecteur(texte: str):
    return vecteurs([texte])[0]


def texte_a_indexer(titre: str | None, texte: str) -> str:
    return f"{titre}\n{texte}" if titre else texte


def indexer_tout() -> int:
    total = 0
    with connexion() as conn:
        while True:
            with conn.cursor() as cur:
                # sans traduction (Ollama absent), un chunk non français est indexé sur son original
                # (bge-m3 est multilingue) ; la traduction, quand elle arrive, remet embedding à NULL
                cur.execute(
                    """SELECT id, titre, coalesce(texte_fr, texte), texte, langue FROM dalila.chunks
                       WHERE embedding IS NULL ORDER BY id LIMIT %s""", (LOT,))
                lot = cur.fetchall()
            if not lot:
                break
            fr = vecteurs([texte_a_indexer(t, x) for _, t, x, _, _ in lot])
            autres = [(k, texte_a_indexer(t, o)) for k, (_, t, _, o, lg) in enumerate(lot) if lg != "fr"]
            orig = dict(zip([k for k, _ in autres], vecteurs([x for _, x in autres]))) if autres else {}
            with conn.cursor() as cur:
                for k, (chunk_id, *_rest) in enumerate(lot):
                    cur.execute("UPDATE dalila.chunks SET embedding = %s, embedding_orig = %s WHERE id = %s",
                                (fr[k], orig.get(k), chunk_id))
            conn.commit()
            total += len(lot)
            print(f"  {total} chunks indexés")
    return total


if __name__ == "__main__":
    print(f"{indexer_tout()} chunks indexés")
