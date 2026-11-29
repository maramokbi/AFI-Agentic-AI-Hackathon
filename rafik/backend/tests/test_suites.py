"""Réponses détaillées sur demande et questions de suite (construites par le code, sans invention)."""
from rafik.agent.agent import demande_detaillee, questions_de_suite


def test_demande_detaillee():
    assert demande_detaillee("Explique l'article 72")
    assert demande_detaillee("Résume le dossier 06/2026")
    assert demande_detaillee("اشرح لي الفصل 104")
    assert demande_detaillee("لخص وضعية الصفقات")
    assert not demande_detaillee("Quel est le seuil pour des travaux ?")


def test_questions_de_suite_portent_sur_l_echange():
    s = questions_de_suite("Fais le point sur 06/2026", [{"outil": "etat_marche", "arguments": {"reference": "06/2026"}}], "fr")
    assert 1 <= len(s) <= 3 and all("06/2026" in q for q in s)
    s = questions_de_suite("article 72", [{"outil": "lire_un_article", "arguments": {"numero": 72}}], "fr")
    assert any("72" in q for q in s)
    s = questions_de_suite("المخطط", [{"outil": "plan_previsionnel", "arguments": {}}], "ar")
    assert s and all(any("؀" <= ch <= "ۿ" for ch in q) for q in s)
    # jamais la question qui vient d'être posée
    q = "Quels marchés ont des points à vérifier ?"
    assert q not in questions_de_suite(q, [{"outil": "alertes", "arguments": {}}], "fr")
