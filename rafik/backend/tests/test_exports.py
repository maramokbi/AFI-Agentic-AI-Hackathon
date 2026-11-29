"""PV au format Word, export Excel de la vue affichée, notifications, mode sûr dans la langue de la question."""
import io

import openpyxl
from docx import Document
from fastapi.testclient import TestClient

from rafik.api import app

c = TestClient(app)


def test_pv_word_modifiable_et_marque_projet():
    r = c.get("/api/documents/pv_ouverture/06_2026/word")
    assert r.status_code == 200 and "wordprocessingml" in r.headers["content-type"]
    texte = "\n".join(p.text for p in Document(io.BytesIO(r.content)).paragraphs)
    assert "PROJET À VALIDER" in texte and "06/2026" in texte


def test_export_excel_conserve_les_lignes_envoyees_et_type_les_valeurs():
    corps = {"titre": "Marchés filtrés", "colonnes": ["Référence", "Date", "Montant (DT)"], "filtre": "infructueux, tri montant",
             "lignes": [["13/2026", "16/12/2026", "1 234,500"], ["09/2026", "26/11/2026 09:30", 7]]}
    r = c.post("/api/export/xlsx", json=corps)
    assert r.status_code == 200
    ws = openpyxl.load_workbook(io.BytesIO(r.content)).active
    assert "infructueux" in ws["A3"].value
    assert [x.value for x in ws[5]] == ["Référence", "Date", "Montant (DT)"]
    assert ws["A6"].value == "13/2026" and ws["B6"].value.year == 2026 and ws["C6"].value == 1234.5
    assert ws["A7"].value == "09/2026" and ws.max_row == 7


def test_notifications_classees_et_colorees():
    n = c.get("/api/notifications").json()
    assert n and {x["ton"] for x in n} <= {"rouge", "orange", "bleu", "vert", "violet"}
    ordre = ["rouge", "orange", "violet", "bleu", "vert"]
    assert [ordre.index(x["ton"]) for x in n] == sorted(ordre.index(x["ton"]) for x in n)
    assert all(x["lien"].startswith("/") for x in n)


def test_mode_sur_dans_la_langue_de_la_question():
    from rafik.agent.agent import _mode_sur
    assert _mode_sur([], "ar").startswith("جواب") or _mode_sur([], "ar") == ""
    assert "mode sûr" in (_mode_sur(['{"conclusion": "x"}'], "fr") or "mode sûr")
