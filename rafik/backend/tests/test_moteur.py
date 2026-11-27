"""Moteur déterministe : seuils (bornes), commissions, calendrier, échéances, points à vérifier sur les données réelles."""
import datetime as dt

import pytest

from rafik.moteur import calendrier, commissions, seuils
from rafik.moteur import marches as M
from tests.conftest import AUJ


@pytest.mark.parametrize("nature,mn,mx", [("travaux", 200_000, 500_000), ("informatique", 100_000, 200_000),
                                          ("fournitures", 100_000, 300_000), ("etudes", 50_000, 100_000)])
def test_seuils_article_50_aux_bornes(nature, mn, mx):
    assert seuils.verifier(nature, mn - 0.001)["position"] == "dessous"
    assert seuils.verifier(nature, mn)["eligible"] is True
    assert seuils.verifier(nature, mx)["eligible"] is True
    assert seuils.verifier(nature, mx + 0.001)["position"] == "dessus"
    assert seuils.verifier(nature, mx)["source"]["article"] == 50


def test_commissions_sans_confusion():
    s = commissions.competente("simplifiee", "ouverture")["commissions"]
    assert [c["code"] for c in s] == ["achats_specifique"] and "Art. 51" in s[0]["fondement"]
    o = commissions.competente("ordinaire", "ouverture")["commissions"]
    e = commissions.competente("ordinaire", "evaluation")["commissions"]
    assert o[0]["code"] == "ouverture" and "Art. 58" in o[0]["fondement"]
    assert e[0]["code"] == "evaluation" and "Art. 63" in e[0]["fondement"]
    assert commissions.competente("ordinaire", "controle")["commissions"][0]["code"] == "controle_interne"


def test_calendrier_jours_ouvrables_et_feries():
    # mardi 15/12/2026 + 3 jours ouvrables : 16 (mer), 17 férié (Révolution), 18 (ven), week-end, 21 (lun)
    d, lignes = calendrier.ajouter(dt.date(2026, 12, 15), 3, "ouvrables")
    assert d == dt.date(2026, 12, 21)
    assert any("Révolution" in l for l in lignes)
    d2, _ = calendrier.ajouter(dt.date(2026, 9, 30), 90, "jours")
    assert d2 == dt.date(2026, 12, 29)


def test_import_excel_reel():
    ms = [m for m in M.charger_marches() if not m["simule"]]
    assert len(ms) == 22
    assert sum(len(m["lots"]) for m in ms) == 35
    assert M.trouver("09/2026")["relance"] == 4
    assert M.trouver("03/2026")["nature"] == "etudes"  # mission de contrôle des travaux = étude


def test_recherche_de_reference_sans_confusion_avec_les_simules():
    assert M.trouver("SIM-01/2025")["reference"] == "SIM-01/2025"
    assert M.trouver("01/2025")["reference"] == "01/2025"
    assert M.trouver("6/2026")["reference"] == "06/2026"


def _codes(ref):
    return {a["code"] for a in M.anomalies(M.trouver(ref), AUJ)}


def test_points_a_verifier_sur_les_donnees_reelles():
    assert "SEUIL_ART50" in _codes("06/2026")  # 239 829 DT > 200 000 DT (informatique)
    for ref in ("01/2025", "02/2026", "03/2026", "04/2026", "05/2026"):
        assert "VALIDITE_AVANT_CA" in _codes(ref), ref
    assert {"PUBLICATION_AVANT_PLAN"} <= _codes("02/2026")
    assert "NON_PROGRAMME" in _codes("15/2026")
    assert "SEUIL_ART50" not in _codes("07/2026")  # travaux 331 788 DT : dans les bornes


def test_regle_interne_non_activee_ne_juge_rien():
    ech = M.echeances(M.trouver("06/2026"), AUJ)
    e15 = [e for e in ech if e["regle"]["code"] == "EVAL_15J"]
    assert e15 and e15[0]["statut"] == "inactif"


def test_article_104_sur_marche_simule():
    ech = {e["regle"]["code"]: e for e in M.echeances(M.trouver("SIM-01/2025"), AUJ)}
    assert ech["REGL_DEF_90J"]["date"] == dt.date(2026, 12, 29)
    assert ech["REGL_DEF_90J"]["statut"] == "a_venir"
    assert ech["REGL_DEF_90J"]["regle"]["source"].startswith("Art. 104")
    sim2 = {e["regle"]["code"]: e for e in M.echeances(M.trouver("SIM-02/2026"), AUJ)}
    assert sim2["CONSTAT_FOURN_15J"]["statut"] == "depasse"  # livraison 05/11 + 15 jours = 20/11


def test_delai_controle_attend_la_completude():
    """Art. 72 : le délai de 20 jours court à partir d'un dossier COMPLET, pas de la soumission."""
    m = M.trouver("06/2026")
    ech = [e for e in M.echeances(m, AUJ) if e["regle"]["code"] == "AVIS_CONTROLE_20J"]
    assert not ech or ech[0]["statut"] in ("attente_declencheur",)
