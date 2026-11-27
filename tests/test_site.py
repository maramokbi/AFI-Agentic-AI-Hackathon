"""Pages de P4 : le visiteur voit que Dalila travaille pendant l'attente (réponse jusqu'à 35 s)."""

from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent


def test_dalila_reflechit_pendant_l_attente():
    site = (RACINE / "produit/site_local/site/index.html").read_text(encoding="utf-8")
    assert "appendChatMsg(t('dalilaReflechit'), 'bot typing'" in site
    assert site.count("dalilaReflechit:") == 3                     # français, anglais, arabe
    assert "Dalila réfléchit" in (RACINE / "produit/widget/index.html").read_text(encoding="utf-8")
