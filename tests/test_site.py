"""Pages de P4 : le visiteur voit que Dalila travaille pendant l'attente (réponse jusqu'à 35 s)."""

from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent


def test_dalila_reflechit_pendant_l_attente():
    site = (RACINE / "produit/site_local/site/index.html").read_text(encoding="utf-8")
    assert "appendChatMsg(t('dalilaReflechit'), 'bot typing'" in site
    assert site.count("dalilaReflechit:") == 3                     # français, anglais, arabe
    assert "Dalila réfléchit" in (RACINE / "produit/widget/index.html").read_text(encoding="utf-8")


def test_icone_pour_ecouter_chaque_reponse():
    """Sous chaque réponse : un haut-parleur lit à voix haute le texte rédigé par Dalila."""
    site = (RACINE / "produit/site_local/site/index.html").read_text(encoding="utf-8")
    assert "window.AfiEcoute = (function ()" in site and "Écouter la réponse" in site
    assert "AfiAvis?.ajouter(document.getElementById('chatbotMessages'), logId, lang, resp)" in site
    assert "window.AfiEcoute.lire(text, lang)" in site          # lecture automatique : même lecteur
    assert ".ca-ecouter" in (RACINE / "produit/site_local/site/css/carte.css").read_text(encoding="utf-8")



def test_bulles_dans_le_sens_de_la_langue():
    """Vu : une réponse en arabe s'affichait de gauche à droite (« (3 » au lieu de « 3) »)."""
    site = (RACINE / "produit/site_local/site/index.html").read_text(encoding="utf-8")
    assert "div.dir = 'auto';" in site


def test_voix_et_dictee_dans_la_langue_du_visiteur():
    """Audit du 28/11 : la voix et la dictée ne connaissaient que fr, en et ar."""
    site = (RACINE / "produit/site_local/site/index.html").read_text(encoding="utf-8")
    assert "tn: 'ar-TN', dz: 'ar-DZ', ly: 'ar-LY', de: 'de-DE', tr: 'tr-TR'" in site
    assert "if (d.lang) window.dalilaLangueReponse = d.lang;" in site
    serveur = (RACINE / "produit/site_local/serveur.py").read_text(encoding="utf-8")
    assert '"lang": reponse.lang' in serveur and "Erreur locale" not in serveur
