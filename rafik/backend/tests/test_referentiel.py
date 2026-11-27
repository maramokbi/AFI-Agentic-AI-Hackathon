"""Chaque durée réglementaire du référentiel doit figurer dans l'article cité (pas de délai inventé)."""
import re

from sqlalchemy import select

from rafik.db import session
from rafik.ingest.referentiel import REGLES
from rafik.models import Article, Texte
from rafik.recherche import lire_article

EN_LETTRES = {3: "trois", 8: "huit", 15: "quinze", 20: "vingt", 30: "trente", 90: "quatre-vingt-dix"}


def _texte_article(n: int) -> str:
    a = lire_article(n)
    return (a["contenu_fr"] or "").lower()


def test_decret_complet_en_deux_langues():
    with session() as s:
        t = s.execute(select(Texte).where(Texte.code == "D2014-1039")).scalar_one()
        arts = s.execute(select(Article).where(Article.texte_id == t.id)).scalars().all()
    numeros = {a.numero for a in arts}
    assert numeros == set(range(1, 195))
    assert all(a.contenu_ar for a in arts), "chaque article doit avoir son texte arabe"
    assert sum(1 for a in arts if a.contenu_fr) >= 194


def test_durees_reglementaires_presentes_dans_le_texte():
    for r in REGLES:
        code, categorie, article, duree, unite, statut = r[0], r[4], r[6], r[10], r[11], r[16]
        if categorie != "reglementaire" or statut == "a_verifier" or not duree or code == "DELAI_EXECUTION":
            continue
        t = _texte_article(article)
        assert f"({duree})" in t or EN_LETTRES[duree] in t, f"{code} : {duree} jours absent de l'article {article}"
        if unite == "ouvrables":
            assert "ouvrables" in t, f"{code} : l'article {article} ne parle pas de jours ouvrables"


def test_regle_attribuee_a_l_article_51_introuvable_reste_a_verifier():
    """Le cahier des charges attribue à l'art. 51 une invitation « 3 jours ouvrables » : absente du texte disponible."""
    a = lire_article(51)
    assert "trois jours" not in (a["contenu_fr"] or "").lower()
    regle = next(r for r in REGLES if r[0] == "INVIT_ACHATS")
    assert regle[16] == "a_verifier" and regle[15] is False


def test_article_53_versionne():
    import datetime as dt
    a2016 = lire_article(53, dt.date(2016, 1, 15))
    a2026 = lire_article(53, dt.date(2026, 11, 28))
    # 2014 : publication par voie de presse et site web ; 2018 : ajout de la publication sur TUNEPS (« على الخط »)
    assert a2016["version"] == "initiale" and "منظومة الشراءات العمومية على الخط" not in a2016["contenu_ar"]
    assert a2026["version"] == "modifiée 2018-416" and "منظومة الشراءات العمومية على الخط" in a2026["contenu_ar"]
    assert re.search(r"tuneps", a2026["contenu_fr"], re.I)
