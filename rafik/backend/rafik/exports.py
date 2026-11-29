"""Exports et notifications.

- export_xlsx : exporte en Excel exactement ce que l'employé voit (colonnes, lignes filtrées, triées, sélectionnées),
  avec une ligne d'en-tête qui rappelle le filtre appliqué, la date et la version des données.
- pv_ouverture_docx : projet de PV d'ouverture au format Word (modifiable), même contenu que la version HTML,
  toujours marqué « PROJET À VALIDER ».
- notifications : événements importants (échéances dépassées ou proches, mises à jour des données, étapes
  enregistrées, règles activées), chacun avec un type, une couleur et un lien vers l'écran concerné.
"""
from __future__ import annotations

import datetime as dt
import io
import re
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy import select

from .config import reglages
from .db import session
from .models import JeuDonnees, Journal

_DATE = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})(?:\s+(\d{1,2}):(\d{2}))?$")
_NOMBRE = re.compile(r"^-?\d{1,3}(?:[\s  ]?\d{3})*(?:[.,]\d+)?$|^-?\d+(?:[.,]\d+)?$")


def _cellule(v: Any):
    """Texte affiché → valeur Excel typée (date, nombre) pour que les filtres et tris d'Excel fonctionnent."""
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return v
    s = str(v).strip()
    m = _DATE.match(s)
    if m:
        try:
            return dt.datetime(int(m[3]), int(m[2]), int(m[1]), int(m[4] or 0), int(m[5] or 0))
        except ValueError:
            return s
    brut = re.sub(r"\s*(DT|M DT|k DT|j)$", "", s)
    if _NOMBRE.match(brut) and not re.match(r"^\d{2}/\d{4}$", s):
        try:
            return float(re.sub(r"[\s  ]", "", brut).replace(",", "."))
        except ValueError:
            return s
    return s


def export_xlsx(titre: str, colonnes: list[str], lignes: list[list[Any]], filtre: str | None = None,
                par: str | None = None) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = re.sub(r"[\\/*?:\[\]]", " ", titre)[:31] or "Export"
    bleu = PatternFill("solid", fgColor="17598B")
    ws.cell(1, 1, titre).font = Font(bold=True, size=14, color="17598B")
    with session() as s:
        j = s.execute(select(JeuDonnees).where(JeuDonnees.code == "suivi", JeuDonnees.actif)).scalar_one_or_none()
        version = f"tableau de suivi v{j.version} du {j.cree_le:%d/%m/%Y}" if j else "—"
    info = f"Exporté le {dt.datetime.now():%d/%m/%Y %H:%M}" + (f" par {par}" if par else "") + f" · données : {version}"
    ws.cell(2, 1, info).font = Font(italic=True, color="6B7C8F")
    if filtre:
        ws.cell(3, 1, f"Vue exportée : {filtre}").font = Font(italic=True, color="6B7C8F")
    l0 = 5
    for c, titre_col in enumerate(colonnes, 1):
        cell = ws.cell(l0, c, titre_col)
        cell.font, cell.fill = Font(bold=True, color="FFFFFF"), bleu
        cell.alignment = Alignment(vertical="center", wrap_text=True)
    largeurs = [len(str(x)) for x in colonnes]
    for r, ligne in enumerate(lignes, l0 + 1):
        for c, v in enumerate(ligne[:len(colonnes)], 1):
            val = _cellule(v)
            cell = ws.cell(r, c, val)
            if isinstance(val, dt.datetime):
                cell.number_format = "dd/mm/yyyy hh:mm" if (val.hour or val.minute) else "dd/mm/yyyy"
            elif isinstance(val, float):
                cell.number_format = "#,##0.000" if not val.is_integer() else "#,##0"
            cell.alignment = Alignment(vertical="top", wrap_text=isinstance(val, str) and len(val) > 40)
            largeurs[c - 1] = max(largeurs[c - 1], min(60, len(str(v or ""))))
    for c, w in enumerate(largeurs, 1):
        ws.column_dimensions[get_column_letter(c)].width = max(10, min(60, w + 2))
    ws.freeze_panes = ws.cell(l0 + 1, 1)
    if lignes:
        ws.auto_filter.ref = f"A{l0}:{get_column_letter(len(colonnes))}{l0 + len(lignes)}"
    sortie = io.BytesIO()
    wb.save(sortie)
    return sortie.getvalue()


# --------------------------------------------------------------------------- PV Word
def pv_ouverture_docx(s: dict) -> bytes:
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt, RGBColor

    from .moteur.commissions import competente

    ouv = next((e for e in reversed(s["evenements"]) if e["type"] == "ouverture_plis"), None)
    c = competente(s["procedure"], "ouverture")
    com = c["commissions"][0] if c.get("commissions") else {"nom": "……", "fondement": "……"}
    v = lambda x: str(x) if x not in (None, "") else "……………………"  # noqa: E731
    doc = Document()
    st = doc.styles["Normal"]
    st.font.name, st.font.size = "Arial", Pt(11)

    def para(texte: str, gras=False, couleur=None, taille=None, align=None):
        p = doc.add_paragraph()
        r = p.add_run(texte)
        r.bold = gras
        if couleur:
            r.font.color.rgb = RGBColor.from_string(couleur)
        if taille:
            r.font.size = Pt(taille)
        if align:
            p.alignment = align
        return p

    para("PROJET À VALIDER — préparé par Rafik, sans valeur juridique. Le procès-verbal est établi, vérifié et signé "
         "par les membres habilités de la commission ; Rafik ne signe rien.", gras=True, couleur="B3261E")
    if s["simule"]:
        para("DONNÉES SIMULÉES — DOCUMENT DE DÉMONSTRATION", gras=True, couleur="8A6D00")
    para("Agence Foncière Industrielle — الوكالة العقارية الصناعية", couleur="17598B")
    doc.add_heading("Procès-verbal d'ouverture des offres", level=1)
    para(f"Consultation : {v(s['reference'])} — {v(s['procedure_libelle'])}", gras=True)
    para(f"Objet : {v(s['objet_fr'])}")
    para(f"الموضوع : {v(s['objet_ar'])}", align=WD_ALIGN_PARAGRAPH.RIGHT)
    para(f"Date et heure d'ouverture : {v(ouv['date'].strftime('%d/%m/%Y') if ouv else None)} {v(ouv['heure'] if ouv else '')}")
    para(f"Commission : {v(com['nom'])} ({v(com['fondement'])})")

    doc.add_heading("1. Composition et quorum", level=2)
    para("La commission d'achats est composée d'au moins quatre membres ; quorum : divergence entre le texte français "
         "et le texte arabe de l'article 51 (à vérifier au JORT)." if s["procedure"] == "simplifiee" else
         "Les membres sont invités au moins trois jours ouvrables avant l'ouverture ; la commission ne se réunit qu'en "
         "présence de la majorité de ses membres dont obligatoirement le président (art. 58).", couleur="555555", taille=10)
    t = doc.add_table(rows=1, cols=4)
    t.style = "Table Grid"
    for i, h in enumerate(["Nom et prénom", "Qualité", "Présent", "Signature"]):
        t.rows[0].cells[i].text = h
    for q in ("Président", "Membre", "Membre"):
        r = t.add_row().cells
        r[1].text = q

    doc.add_heading("2. Offres reçues (TUNEPS et plis physiques)", level=2)
    t = doc.add_table(rows=1, cols=5)
    t.style = "Table Grid"
    for i, h in enumerate(["Lot", "Soumissionnaire", "Date / heure de dépôt", "Pièces manquantes", "Observations"]):
        t.rows[0].cells[i].text = h
    for l in (s["lots"] or [{"numero": None}]):
        t.add_row().cells[0].text = f"Lot {l['numero']}" if l.get("numero") else "Lot unique"
    para("Rafik ne dispose pas des offres : les lignes sont à compléter par la commission. Les demandes de pièces "
         "complémentaires suivent l'article 60 (délai fixé par la commission).", couleur="555555", taille=10)
    doc.add_heading("3. Observations", level=2)
    para("……………………………………………………………………………………")
    doc.add_heading("4. Signatures des membres", level=2)
    para("……………………………………………………………………………………")
    para(f"Sources : Art. 58 à 60 — Décret 2014-1039 (procédure ordinaire) ; Art. 51 (procédure simplifiée). Document "
         f"généré à partir des données du marché {s['reference']}.", couleur="555555", taille=9)
    sortie = io.BytesIO()
    doc.save(sortie)
    return sortie.getvalue()


# --------------------------------------------------------------------------- notifications
def notifications(role: str) -> list[dict]:
    """Événements importants, du plus urgent au moins urgent. `ton` fixe la couleur dans l'interface :
    rouge (en retard / aujourd'hui), orange (bientôt), bleu (données), vert (étape enregistrée), violet (règle)."""
    from .moteur import marches as M
    auj = reglages().aujourd_hui()
    out: list[dict] = []
    for e in M.alertes(auj, horizon_j=7):
        if e["simule"]:
            continue
        ton = "rouge" if e["statut"] in ("depasse", "echeance") else "orange"
        quand = ("en retard de %d j" % -e["jours_restants"]) if e["statut"] == "depasse" else (
            "aujourd'hui" if e["statut"] == "echeance" else f"dans {e['jours_restants']} j")
        out.append({"id": f"ech-{e['marche']}-{e['regle']['code']}-{e['date']}", "type": "echeance", "ton": ton,
                    "titre": f"{e['marche']} — {e['regle']['intitule']}", "detail": f"Échéance {quand} ({e['date']:%d/%m/%Y})",
                    "titre_ar": f"{e['marche']} — {e['regle'].get('intitule_ar') or e['regle']['intitule']}",
                    "lien": f"/marches/{e['marche'].replace('/', '_')}", "date": e["date"].isoformat()})
    depuis = dt.datetime.now() - dt.timedelta(days=14)
    with session() as s:
        for j in s.execute(select(JeuDonnees).where(JeuDonnees.cree_le >= depuis).order_by(JeuDonnees.id.desc()).limit(5)).scalars():
            lib = "Tableau de suivi" if j.code == "suivi" else "Plan prévisionnel"
            out.append({"id": f"donnees-{j.id}", "type": "donnees", "ton": "bleu",
                        "titre": f"{lib} mis à jour (version {j.version})",
                        "titre_ar": ("جدول المتابعة" if j.code == "suivi" else "المخطط التقديري") + f" : نسخة {j.version}",
                        "detail": f"{j.commentaire or j.origine} — {j.cree_le:%d/%m/%Y %H:%M}",
                        "lien": "/tableau-afi" if j.code == "suivi" else "/plan", "date": j.cree_le.isoformat()})
        for a in s.execute(select(Journal).where(Journal.horodatage >= depuis, Journal.action.in_(
                ("evenement_enregistre", "regle_activee", "regle_desactivee", "note_validee", "conflit_detecte")))
                .order_by(Journal.id.desc()).limit(15)).scalars():
            d = a.details or {}
            if a.action == "evenement_enregistre":
                out.append({"id": f"j-{a.id}", "type": "etape", "ton": "vert", "titre": f"{a.objet} — étape enregistrée",
                            "titre_ar": f"{a.objet} — تسجيل مرحلة",
                            "detail": f"{d.get('type', '')} le {d.get('date', '')}", "lien": f"/marches/{(a.objet or '').replace('/', '_')}",
                            "date": a.horodatage.isoformat()})
            else:
                lib = {"regle_activee": "Règle activée", "regle_desactivee": "Règle désactivée", "note_validee": "Note interne validée",
                       "conflit_detecte": "Note bloquée : contradiction avec le décret"}[a.action]
                out.append({"id": f"j-{a.id}", "type": "regle", "ton": "rouge" if a.action == "conflit_detecte" else "violet",
                            "titre": f"{lib} : {a.objet}", "titre_ar": f"قاعدة : {a.objet}",
                            "detail": f"{a.horodatage:%d/%m/%Y %H:%M}", "lien": "/regles", "date": a.horodatage.isoformat()})
    ordre = {"rouge": 0, "orange": 1, "violet": 2, "bleu": 3, "vert": 4}
    return sorted(out, key=lambda n: (ordre[n["ton"]], n["date"]))
