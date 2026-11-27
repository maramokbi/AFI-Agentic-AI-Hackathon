"""Adresses publiques des PDF de l'AFI (www.afi.nat.tn) : téléchargement et liens pour l'agent.

`afi.sql` donne le chemin interne des documents (`carte/documents/...`), qui n'est pas public.
Les cahiers des charges sont publiés sur le site de l'AFI, rubrique Documents : la table
`donnees/sql/sources_pdf.csv` relie chaque fichier à son adresse sur ce site (58 cahiers).

    python -m donnees.sources_pdf telecharger   # récupère les PDF manquants dans donnees/pdf/
    python -m donnees.sources_pdf liens         # met l'adresse publique dans documents et chunks

Le pipeline appelle `liens()` à l'étape « documents » : la balise [[PDF:url:libellé]] de l'agent
pointe ainsi vers un PDF qui s'ouvre vraiment.
"""
from __future__ import annotations

import csv
import sys
import urllib.request

from donnees.reglages import RACINE, chemin

TABLE = RACINE / "donnees" / "sql" / "sources_pdf.csv"


def adresse_sure(url: str) -> str:
    """Encode les caractères non ASCII du chemin (« CC-،Kastilia… ») : lien valable partout."""
    from urllib.parse import quote, urlsplit, urlunsplit

    u = urlsplit(url)
    return urlunsplit((u.scheme, u.netloc, quote(u.path, safe="/%"), u.query, u.fragment))


def sources() -> dict[str, str]:
    with TABLE.open(encoding="utf8") as f:
        return {l["fichier"]: adresse_sure(l["url"]) for l in csv.DictReader(f)}


def telecharger() -> tuple[int, int]:
    """Télécharge les PDF absents de donnees/pdf/. Renvoie (téléchargés, échecs)."""
    faits = echecs = 0
    for fichier, url in sources().items():
        dest = chemin("pdf") / fichier
        if dest.exists() and dest.stat().st_size:
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            data = urllib.request.urlopen(req, timeout=300).read()
            if not data.startswith(b"%PDF"):
                raise ValueError("la réponse n'est pas un PDF")
            dest.write_bytes(data)
            faits += 1
            print(f"  {len(data) / 1e6:5.1f} Mo  {fichier}")
        except Exception as e:  # noqa: BLE001 - on continue avec les autres fichiers
            echecs += 1
            print(f"  ÉCHEC {fichier} : {e}")
    print(f"{faits} PDF téléchargés, {echecs} échecs")
    return faits, echecs


def liens(cur=None) -> int:
    """Remplace l'adresse interne par l'adresse publique (documents + passages déjà découpés)."""
    from donnees.reglages import connexion

    if cur is None:
        with connexion() as conn, conn.cursor() as c:
            return liens(c)
    n = 0
    for fichier, url in sources().items():
        cur.execute("UPDATE dalila.documents SET url_publique = %s WHERE fichier = %s AND url_publique "
                    "IS DISTINCT FROM %s RETURNING id", (url, fichier, url))
        n += cur.rowcount
    cur.execute("""UPDATE dalila.chunks c SET url = d.url_publique FROM dalila.documents d
                   WHERE c.origine = 'cahier_charges' AND c.origine_id = d.id
                     AND c.url IS DISTINCT FROM d.url_publique""")
    return n


if __name__ == "__main__":
    {"telecharger": telecharger, "liens": lambda: print(f"{liens()} adresses mises à jour")}[sys.argv[1]]()
