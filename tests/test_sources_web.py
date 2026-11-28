"""Sources web lues par URL (donnees/sources_web.py). Aucun accès à Internet ni à la base ici."""
import pytest

from donnees import sources_web as sw


def test_texte_lisible_sans_scripts_ni_menus():
    html = ("<html><head><title> Incitations  APIA </title><style>p{}</style></head><body>"
            "<nav>Accueil | Contact</nav><h1>Activités couvertes</h1><p>Pêche côtière&nbsp;;</p>"
            "<script>alert(1)</script><ul><li>Aquaculture</li></ul><footer>© 2024</footer></body></html>")
    titre, texte = sw.extraire_texte(html)
    assert titre == "Incitations APIA"
    assert texte.splitlines() == ["Activités couvertes", "", "Pêche côtière ;", "", "Aquaculture"]
    assert "alert" not in texte and "Accueil" not in texte and "2024" not in texte


@pytest.mark.parametrize("url", ["file:///etc/passwd", "ftp://exemple.tn/a", "javascript:alert(1)"])
def test_seulement_http_et_https(url):
    with pytest.raises(ValueError):
        sw.lire_url(url)


def test_sources_de_la_config(monkeypatch):
    monkeypatch.setattr(sw, "config", lambda: {"sources_web": [{"source": "apii", "url": "https://a.tn"}, {"source": "x"}, "y"]})
    assert sw.sources_de_la_config() == [{"source": "apii", "url": "https://a.tn"}]
