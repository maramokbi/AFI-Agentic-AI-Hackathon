"""Traduit en français les chunks en arabe ou en anglais (une seule fois, hors ligne).

L'original reste dans `texte` : c'est lui qui fait foi pour les chiffres et les citations.
La traduction sert seulement à la recherche. Si les nombres diffèrent entre l'original et la
traduction, `traduction_ok = false` et le chunk apparaît dans l'admin pour vérification.

    python -m donnees.traduction
"""
from __future__ import annotations

import re

import httpx

from donnees.reglages import config, connexion

NOMBRE = re.compile(r"\d+(?:[.,]\d+)*")
CHIFFRES_AR = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")

CONSIGNE = (
    "Tu es traducteur professionnel. Traduis le texte suivant en français. Règles : "
    "garde exactement tous les nombres, unités, dates, références d'articles et noms propres ; "
    "garde les tableaux Markdown au même format ; n'ajoute ni commentaire ni explication. "
    "Réponds uniquement par la traduction."
)


def nombres(texte: str) -> list[str]:
    return sorted(n.replace(",", ".") for n in NOMBRE.findall(texte.translate(CHIFFRES_AR)))


def memes_nombres(original: str, traduction: str) -> bool:
    return nombres(original) == nombres(traduction)


def traduire(texte: str, client: httpx.Client) -> str:
    m = config()["modele"]
    reponse = client.post(
        f"{m['url']}/api/chat",
        json={"model": m["nom"], "stream": False, "options": {"temperature": 0},
              "messages": [{"role": "system", "content": CONSIGNE}, {"role": "user", "content": texte}]},
        timeout=300,
    )
    reponse.raise_for_status()
    return reponse.json()["message"]["content"].strip()


def traduire_tout(limite: int | None = None) -> tuple[int, int]:
    with connexion() as conn, httpx.Client() as client:
        with conn.cursor() as cur:
            cur.execute("SELECT id, texte FROM dalila.chunks WHERE langue <> 'fr' AND texte_fr IS NULL "
                        "ORDER BY id LIMIT %s", (limite,))
            a_faire = cur.fetchall()
        douteux = 0
        for i, (chunk_id, texte) in enumerate(a_faire, 1):
            fr = traduire(texte, client)
            ok = memes_nombres(texte, fr)
            douteux += not ok
            with conn.cursor() as cur:
                cur.execute("UPDATE dalila.chunks SET texte_fr = %s, traduction_ok = %s, embedding = NULL, "
                            "maj = now() WHERE id = %s", (fr, ok, chunk_id))
            conn.commit()
            print(f"  {i}/{len(a_faire)} chunk {chunk_id} {'ok' if ok else 'CHIFFRES DIFFÉRENTS'}")
    return len(a_faire), douteux


if __name__ == "__main__":
    n, d = traduire_tout()
    print(f"{n} chunks traduits, {d} à vérifier (chiffres différents)")
