"""Sources web configurables par URL : lecture des pages, mise à jour de dalila.sources_web, index.

Les adresses viennent de deux endroits :
- la table dalila.sources_web (modifiable dans l'admin) ;
- la liste `sources_web:` de config.yaml, ajoutée à la table au premier lancement.

    python -m donnees.sources_web                 # lit les sources jamais lues (contenu vide)
    python -m donnees.sources_web --toutes        # relit toutes les sources actives non verrouillées
    python -m donnees.sources_web --ajouter https://exemple.tn/page apii

Après la lecture, les pages modifiées sont redécoupées puis indexées (bge-m3) : Dalila peut les citer
tout de suite. Une source « verrouillée » dans l'admin n'est jamais écrasée.
Lecture seule sur les sites : aucune question ni donnée du visiteur n'est envoyée.
"""
from __future__ import annotations

import re
import sys
import urllib.request
from html.parser import HTMLParser

from donnees.reglages import config, connexion

TAILLE_MAX = 5_000_000           # octets lus au plus par page
DELAI_S = 20
AGENT = "Dalila/1.0 (lecture des sources publiques de l'AFI)"
_IGNORES = {"script", "style", "noscript", "nav", "footer", "header", "svg", "form", "iframe"}
_BLOCS = {"p", "div", "li", "br", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article", "table"}


class _Texte(HTMLParser):
    """Texte lisible d'une page HTML : sans scripts, menus ni pieds de page ; un bloc par ligne."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.morceaux: list[str] = []
        self.titre = ""
        self._ignore = 0
        self._dans_titre = False

    def handle_starttag(self, tag, attrs):
        if tag in _IGNORES:
            self._ignore += 1
        elif tag == "title":
            self._dans_titre = True
        elif tag in _BLOCS:
            self.morceaux.append("\n")

    def handle_endtag(self, tag):
        if tag in _IGNORES and self._ignore:
            self._ignore -= 1
        elif tag == "title":
            self._dans_titre = False
        elif tag in _BLOCS:
            self.morceaux.append("\n")

    def handle_data(self, data):
        if self._dans_titre:
            self.titre += data
        elif not self._ignore:
            self.morceaux.append(data)


def extraire_texte(html: str) -> tuple[str, str]:
    """(titre, texte) d'une page HTML."""
    analyse = _Texte()
    analyse.feed(html)
    lignes = (re.sub(r"[ \t ]+", " ", l).strip() for l in "".join(analyse.morceaux).splitlines())
    texte = re.sub(r"\n{3,}", "\n\n", "\n".join(lignes)).strip()
    return re.sub(r"\s+", " ", analyse.titre).strip(), texte


def lire_url(url: str) -> tuple[str, str]:
    """(titre, texte) de la page. Seulement http(s), HTML ou texte ; ValueError sinon."""
    if not re.match(r"https?://", url, re.I):
        raise ValueError(f"adresse refusée (http ou https seulement) : {url}")
    requete = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": "text/html,text/plain"})
    with urllib.request.urlopen(requete, timeout=DELAI_S) as reponse:
        genre = reponse.headers.get_content_type()
        if genre not in ("text/html", "text/plain", "application/xhtml+xml"):
            raise ValueError(f"type de contenu non lu ({genre}) : {url}")
        brut = reponse.read(TAILLE_MAX)
        jeu = reponse.headers.get_content_charset() or "utf-8"
    html = brut.decode(jeu, errors="replace")
    return extraire_texte(html) if genre != "text/plain" else ("", html.strip())


def _ajouter_ligne(cur, url: str, source: str) -> bool:
    cur.execute("SELECT 1 FROM dalila.sources_web WHERE url = %s", (url,))
    if cur.fetchone():
        return False
    cur.execute("""INSERT INTO dalila.sources_web (id, source, url, contenu)
                   VALUES ((SELECT coalesce(max(id), 0) + 1 FROM dalila.sources_web), %s, %s, '')""",
                (source, url))
    return True


def sources_de_la_config() -> list[dict]:
    """Entrées `sources_web:` de config.yaml : [{source, url}]."""
    return [s for s in (config().get("sources_web") or []) if isinstance(s, dict) and s.get("url")]


def actualiser(toutes: bool = False, lire=lire_url) -> dict:
    """Lit les sources et met la table à jour. toutes=False : seulement celles jamais lues.

    Renvoie {"ajoutees", "lues", "inchangees", "erreurs": [(url, message)], "chunks"}.
    """
    bilan = {"ajoutees": 0, "lues": 0, "inchangees": 0, "erreurs": [], "chunks": 0}
    with connexion() as conn, conn.cursor() as cur:
        for s in sources_de_la_config():
            bilan["ajoutees"] += _ajouter_ligne(cur, s["url"].strip(), s.get("source") or "config")
        filtre = "" if toutes else " AND coalesce(contenu, '') = ''"
        cur.execute("SELECT id, url, contenu FROM dalila.sources_web WHERE actif AND NOT verrouille" + filtre)
        for ident, url, ancien in cur.fetchall():
            try:
                titre, texte = lire(url)
            except Exception as erreur:      # noqa: BLE001 - une page en panne ne bloque pas les autres
                bilan["erreurs"].append((url, str(erreur)[:200]))
                continue
            if not texte or texte == (ancien or ""):
                bilan["inchangees"] += 1
                continue
            cur.execute("UPDATE dalila.sources_web SET contenu = %s, titre = coalesce(nullif(%s, ''), titre), "
                        "maj = now() WHERE id = %s", (texte, titre, ident))
            bilan["lues"] += 1
        if bilan["lues"]:
            from donnees.decoupage import decouper_sources, relier_zones
            bilan["chunks"] = decouper_sources(cur)
            relier_zones(cur)
    if bilan["chunks"]:
        try:
            from donnees.indexation import indexer_tout
            indexer_tout()               # vecteurs des nouveaux passages
        except Exception as erreur:      # noqa: BLE001
            bilan["erreurs"].append(("indexation", str(erreur)[:200]))
    return bilan


def ajouter(url: str, source: str = "admin") -> dict:
    """Ajoute une adresse puis la lit tout de suite."""
    with connexion() as conn, conn.cursor() as cur:
        _ajouter_ligne(cur, url.strip(), source)
    return actualiser()


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "--ajouter":
        print(ajouter(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "admin"))
    else:
        print(actualiser(toutes="--toutes" in sys.argv))
