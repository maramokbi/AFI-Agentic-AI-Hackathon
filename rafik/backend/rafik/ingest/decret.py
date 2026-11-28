"""Décret gouvernemental n° 2014-1039 du 13 mars 2014 portant réglementation des marchés publics.

Source principale : legislation-securite.tn (base DCAF) — texte français consolidé et texte arabe sur la même page,
avec des notes de bas de page qui indiquent les paragraphes modifiés ou ajoutés par le décret n° 2018-416
du 11 mai 2018. Source de contrôle : lois.tn (texte arabe publié au JORT n° 22 du 18 mars 2014).

Le texte est découpé article par article. Pour un article modifié en 2018, deux versions sont gardées :
la version initiale (jusqu'au 10/05/2018) quand elle est disponible, et la version modifiée (à partir du 11/05/2018).
Rafik peut ainsi appliquer la version en vigueur à la date des faits (annexe 3 du cahier des charges).
"""
from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path

import httpx
from bs4 import BeautifulSoup

from ..config import reglages

URL_DCAF = ("https://legislation-securite.tn/latest-laws/"
            "decret-n-2014-1039-du-13-mars-2014-portant-reglementation-des-marches-publics/")
URL_LOIS = "https://www.lois.tn/doc/16035?text=fr"
DATE_2018 = dt.date(2018, 5, 11)
DATE_INITIALE = dt.date(2014, 6, 1)  # art. 193 : entrée en vigueur le 1er juin 2014
ENTETE = {"User-Agent": "Mozilla/5.0 (Rafik AFI - lecture de texte public)"}

_AR_ORDINAUX = {"الأول": 1, "الاول": 1}


def _telecharger(url: str, nom: str) -> str:
    cache = reglages().dossier_cache
    cache.mkdir(parents=True, exist_ok=True)
    f = cache / nom
    if f.exists() and f.stat().st_size > 10_000:
        return f.read_text(encoding="utf-8")
    r = httpx.get(url, headers=ENTETE, timeout=60, follow_redirects=True)
    r.raise_for_status()
    f.write_text(r.text, encoding="utf-8")
    return r.text


def _texte(el) -> str:
    t = el.get_text("\n")
    t = t.replace("\xa0", " ")
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n\s*\n+", "\n", t)
    return t


def _notes(t: str) -> tuple[str, dict[int, str]]:
    """Sépare le corps des notes de bas de page « [n] … » placées à la fin."""
    m = re.search(r"\n\s*\[1\]\s*\n?\s*(Article|الفصل)", t)
    if not m:
        return t, {}
    corps, bas = t[: m.start()], t[m.start():]
    notes = {}
    for n, contenu in re.findall(r"\[(\d+)\]\s*(.*?)(?=\n\s*\[\d+\]|\Z)", bas, flags=re.S):
        notes[int(n)] = re.sub(r"\s+", " ", contenu).strip()
    return corps, notes


def _decouper_fr(corps: str) -> list[dict]:
    motif = re.compile(r"\n\s*(Article premier|Art\.\s*(\d+))\s*\n?\s*[–-]", re.M)
    reperes = list(motif.finditer(corps))
    articles = []
    section = None
    for i, m in enumerate(reperes):
        num = 1 if m.group(1).startswith("Article premier") else int(m.group(2))
        avant = corps[reperes[i - 1].end() if i else 0: m.start()]
        titres = re.findall(r"^\s*((?:TITRE|Chapitre|Section|Sous-section)[^\n]{0,160})$", avant, flags=re.M)
        if titres:
            section = " · ".join(t.strip() for t in titres[-2:])
        fin = reperes[i + 1].start() if i + 1 < len(reperes) else len(corps)
        contenu = corps[m.end(): fin]
        contenu = re.split(r"\n\s*Tunis, le 13 mars 2014", contenu)[0]
        contenu = re.sub(r"^\s*((?:TITRE|Chapitre|Section|Sous-section)[^\n]{0,160})\s*$", "", contenu, flags=re.M)
        articles.append({"numero": num, "section": section, "texte": contenu})
    return articles


def _decouper_ar(corps: str) -> dict[int, str]:
    motif = re.compile(r"\n\s*الفصل\s+(الأول|الاول|\d+)\s*(?:\([^)]*\))?\s*[-–]", re.M)
    reperes = list(motif.finditer(corps))
    res: dict[int, str] = {}
    for i, m in enumerate(reperes):
        g = m.group(1)
        num = _AR_ORDINAUX.get(g) or int(g)
        fin = reperes[i + 1].start() if i + 1 < len(reperes) else len(corps)
        contenu = corps[m.end(): fin]
        contenu = re.split(r"\n\s*تونس في 13 مارس 2014", contenu)[0]
        # titres de subdivision (« القسم الرابع » puis, parfois à la ligne, « - إسناد الصفقة »)
        contenu = re.sub(r"^\s*(العنوان|الباب|القسم|الفرع)[^\n]{0,160}\n(\s*[-–][^\n.؛:]{0,80}\n?)?", "", contenu,
                         flags=re.M)
        contenu = re.sub(r"\n\s*[-–]\s*[^\n.؛:]{2,60}\s*$", "", contenu.rstrip())
        if num not in res:
            res[num] = contenu
    return res


def _propre(t: str) -> tuple[str, list[int]]:
    """Retire les appels de note « [n] » et renvoie les numéros de notes cités."""
    appels = [int(x) for x in re.findall(r"\[(\d+)\]", t)]
    t = re.sub(r"\s*\[\d+\]\s*", " ", t)
    t = re.sub(r"[ \t]+", " ", t)
    lignes = [l.strip() for l in t.split("\n")]
    t = "\n".join(l for l in lignes if l)
    t = re.sub(r"\s+([.,;:])", r"\1", t)
    return t.strip(), appels


def _ar_lois_tn() -> dict[int, str]:
    """Texte arabe du JORT (lois.tn) : sert à retrouver la rédaction initiale des articles modifiés en 2018."""
    try:
        html = _telecharger(URL_LOIS, "lois_tn_2014_1039.html")
    except Exception:
        return {}
    soup = BeautifulSoup(html, "html.parser")
    t = "\n" + _texte(soup)
    t = re.sub(r"الرائد الرسمي للجمهورية التونسية[^\n]*\n?(---[^\n]*)?", "\n", t)
    # en-têtes de page du JORT restés dans le texte (« Page 14 », « --- ») : retirés
    t = re.sub(r"\n\s*(?:---\s*)?Page\s+\d+\s*(?=\n)", "\n", t)
    t = re.sub(r"\n\s*---\s*(?=\n)", "\n", t)
    t = re.sub(r"\)(\d+)\(", r"(\1)", t)  # parenthèses inversées par l'extraction : « )30( » → « (30) »
    return _decouper_ar(t)


def construire() -> dict:
    html = _telecharger(URL_DCAF, "dcaf_2014_1039.html")
    soup = BeautifulSoup(html, "html.parser")
    bloc_fr = soup.select_one("div.jet-listing-dynamic-field__content")
    bloc_ar = soup.select_one("#opposite-language-content")
    if bloc_fr is None or bloc_ar is None:
        raise RuntimeError("Structure de la page source inattendue : texte français ou arabe introuvable")

    fr_corps, notes_fr = _notes("\n" + _texte(bloc_fr))
    ar_corps, notes_ar = _notes("\n" + _texte(bloc_ar))
    fr = _decouper_fr(fr_corps)
    ar = _decouper_ar(ar_corps)
    ar_jort = _ar_lois_tn()

    articles = []
    for a in fr:
        n = a["numero"]
        texte_fr, appels_fr = _propre(a["texte"])
        texte_ar, appels_ar = _propre(ar.get(n, ""))
        notes = [notes_fr[k] for k in appels_fr if k in notes_fr]
        notes_a = [notes_ar[k] for k in appels_ar if k in notes_ar]
        modifie_2018 = any("2018-416" in x or "416" in x for x in notes + notes_a)
        base = {"numero": n, "libelle": "Article premier" if n == 1 else f"Art. {n}", "section_fr": a["section"]}
        if modifie_2018:
            articles.append({**base, "version": "modifiée 2018-416", "valide_du": DATE_2018.isoformat(),
                             "valide_au": None, "contenu_fr": texte_fr, "contenu_ar": texte_ar or None,
                             "note_version": " ; ".join(notes) or " ; ".join(notes_a)})
            initial_ar, _ = _propre(ar_jort.get(n, ""))
            # la rédaction initiale n'est gardée que si elle diffère vraiment de la version modifiée
            if initial_ar and _sans_espaces(initial_ar) != _sans_espaces(texte_ar):
                articles.append({**base, "version": "initiale", "valide_du": DATE_INITIALE.isoformat(),
                                 "valide_au": DATE_2018.isoformat(), "contenu_fr": None, "contenu_ar": initial_ar,
                                 "note_version": "Rédaction initiale (JORT n° 22 du 18/03/2014, texte arabe). "
                                                 "Texte français initial non disponible dans le corpus."})
        else:
            articles.append({**base, "version": "initiale", "valide_du": DATE_INITIALE.isoformat(), "valide_au": None,
                             "contenu_fr": texte_fr, "contenu_ar": texte_ar or None, "note_version": None})

    corpus = {
        "code": "D2014-1039",
        "titre_fr": "Décret n° 2014-1039 du 13 mars 2014, portant réglementation des marchés publics",
        "titre_ar": "أمر عدد 1039 لسنة 2014 مؤرخ في 13 مارس 2014 يتعلق بتنظيم الصفقات العمومية",
        "url": URL_DCAF,
        "url_officielle": URL_LOIS,
        "reference_source": "Version consolidée informative (legislation-securite.tn, base DCAF) ; texte arabe "
                            "du JORT n° 22 du 18/03/2014 (lois.tn). En cas de divergence, le texte publié au JORT prévaut.",
        "notes_modification": {"fr": notes_fr, "ar": notes_ar},
        "articles": articles,
    }
    dossier = reglages().dossier_corpus
    dossier.mkdir(parents=True, exist_ok=True)
    (dossier / "decret_2014_1039.json").write_text(json.dumps(corpus, ensure_ascii=False, indent=1), encoding="utf-8")
    return corpus


def _sans_espaces(t: str) -> str:
    from ..textnorm import normaliser
    return re.sub(r"\W+", "", normaliser(t or ""))


def charger() -> dict:
    f: Path = reglages().dossier_corpus / "decret_2014_1039.json"
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))
    return construire()


if __name__ == "__main__":
    c = construire()
    nums = sorted({a["numero"] for a in c["articles"]})
    print(len(c["articles"]), "versions d'articles,", len(nums), "articles distincts :", nums[:3], "…", nums[-3:])
    print("modifiés 2018 :", [(a["numero"], a["version"]) for a in c["articles"] if a["version"] != "initiale"
                              or a["valide_au"]])
    sans_ar = [a["numero"] for a in c["articles"] if not a["contenu_ar"]]
    print("sans arabe :", sans_ar[:20])
