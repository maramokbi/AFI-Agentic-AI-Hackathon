"""Copie locale de la page carte.afi.nat.tn (HTML, CSS, scripts, images du site).

Le résultat va dans produit/site_local/site/. Ce dossier contient le code du site de
l'AFI : il reste sur ce poste et n'est pas suivi par Git.

Usage :  python produit/site_local/telecharger.py
"""

import re
import urllib.request
from pathlib import Path
from urllib.parse import urljoin, urlparse

SITE = "https://carte.afi.nat.tn"
DOSSIER = Path(__file__).resolve().parent / "site"
ENTETES = {"User-Agent": "Mozilla/5.0 (copie locale pour developpement)"}


def lire(url: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=ENTETES), timeout=60) as r:
        return r.read()


def enregistrer(url: str) -> Path | None:
    """Télécharge un fichier du site et le range au même chemin, en local."""
    chemin = urlparse(url).path.lstrip("/")
    if not chemin or chemin.endswith("/"):
        return None
    cible = DOSSIER / chemin
    if not cible.exists():
        try:
            contenu = lire(url)
        except Exception as erreur:
            print(f"  ECHEC {url} : {erreur}")
            return None
        cible.parent.mkdir(parents=True, exist_ok=True)
        cible.write_bytes(contenu)
        print(f"  {chemin} ({len(contenu) // 1024} Ko)")
    return cible


def main() -> None:
    DOSSIER.mkdir(parents=True, exist_ok=True)
    html = lire(SITE + "/").decode("utf-8")
    print(f"page : {len(html) // 1024} Ko")

    # Fichiers du site cités dans la page (CSS, scripts, images, icônes).
    motif = re.escape(SITE) + r"/[^\s\"'`<>)\\]+\.(?:css|js|png|jpe?g|svg|gif|webp|ico|woff2?|ttf)(?:\?[^\s\"'`<>)\\]*)?"
    for url in sorted(set(re.findall(motif, html))):
        fichier = enregistrer(url)
        # Fichiers cités à l'intérieur d'un CSS (polices, images de fond).
        if fichier and fichier.suffix == ".css":
            css = fichier.read_text(encoding="utf-8", errors="replace")
            for ref in set(re.findall(r"url\(\s*['\"]?([^'\")]+)['\"]?\s*\)", css)):
                if not ref.startswith(("data:", "http://", "https://", "//", "#")):
                    enregistrer(urljoin(url.split("?")[0], ref))

    # Dans la copie, le site est ce poste : plus aucun appel ne part vers le vrai site.
    local = html.replace(SITE, "")
    (DOSSIER / "index.html").write_text(local, encoding="utf-8")
    print(f"index.html écrit, {html.count(SITE)} adresses rendues locales")


if __name__ == "__main__":
    main()
