"""Projets de documents préparés par Rafik : toujours marqués « PROJET À VALIDER », jamais signés."""
from __future__ import annotations

import html

from .moteur.commissions import competente


def _e(x) -> str:
    return html.escape(str(x)) if x not in (None, "") else "……………………"


def pv_ouverture(s: dict) -> str:
    ouv = next((e for e in reversed(s["evenements"]) if e["type"] == "ouverture_plis"), None)
    c = competente(s["procedure"], "ouverture")
    com = c["commissions"][0] if c.get("commissions") else {"nom": "……", "fondement": "……"}
    lots = "".join(
        f"<tr><td>Lot {l['numero']}</td><td></td><td></td><td></td><td></td></tr>" for l in s["lots"]) or \
        "<tr><td>Lot unique</td><td></td><td></td><td></td><td></td></tr>"
    regle_quorum = ("La commission d'achats est composée d'au moins quatre membres ; quorum : divergence entre le texte "
                    "français et le texte arabe de l'article 51 (à vérifier au JORT)." if s["procedure"] == "simplifiee"
                    else "Les membres sont invités au moins trois jours ouvrables avant l'ouverture ; la commission ne se "
                         "réunit qu'en présence de la majorité de ses membres dont obligatoirement le président (art. 58).")
    sim = '<p class="sim">DONNÉES SIMULÉES — DOCUMENT DE DÉMONSTRATION</p>' if s["simule"] else ""
    return f"""<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Projet de PV d'ouverture — {_e(s['reference'])}</title>
<style>
 body{{font-family:Georgia,'Times New Roman',serif;max-width:820px;margin:32px auto;padding:0 24px;color:#1b1b1b;line-height:1.5}}
 .filigrane{{position:fixed;inset:0;display:flex;align-items:center;justify-content:center;pointer-events:none;
   font:700 64px/1 system-ui;color:rgba(190,30,30,.10);transform:rotate(-28deg)}}
 .bandeau{{border:2px solid #b3261e;color:#b3261e;padding:10px 14px;font:600 14px system-ui;margin-bottom:24px}}
 .sim{{background:#fff3cd;padding:6px 10px;font:600 13px system-ui}}
 h1{{font-size:22px;margin:0 0 4px}} h2{{font-size:16px;margin-top:28px;border-bottom:1px solid #ccc}}
 table{{width:100%;border-collapse:collapse;font-size:14px}} td,th{{border:1px solid #999;padding:6px;height:22px}}
 .ar{{direction:rtl;text-align:right;font-family:'Noto Naskh Arabic',serif}} .note{{font:13px system-ui;color:#555}}
 @media print{{.bandeau{{-webkit-print-color-adjust:exact}}}}
</style></head><body>
<div class="filigrane">PROJET À VALIDER</div>
<div class="bandeau">PROJET À VALIDER — préparé par Rafik, sans valeur juridique. Le procès-verbal est établi, vérifié et
signé par les membres habilités de la commission ; Rafik ne signe rien.</div>
{sim}
<p>Agence Foncière Industrielle — الوكالة العقارية الصناعية</p>
<h1>Procès-verbal d'ouverture des offres</h1>
<p><b>Consultation :</b> {_e(s['reference'])} — {_e(s['procedure_libelle'])}<br>
<b>Objet :</b> {_e(s['objet_fr'])}</p>
<p class="ar"><b>الموضوع :</b> {_e(s['objet_ar'])}</p>
<p><b>Date et heure d'ouverture :</b> {_e(ouv['date'].strftime('%d/%m/%Y') if ouv else None)} {_e(ouv['heure'] if ouv else None)}<br>
<b>Commission :</b> {_e(com['nom'])} <span class="note">({_e(com['fondement'])})</span></p>
<h2>1. Composition et quorum</h2>
<p class="note">{_e(regle_quorum)}</p>
<table><tr><th>Nom et prénom</th><th>Qualité</th><th>Présent</th><th>Signature</th></tr>
<tr><td></td><td>Président</td><td></td><td></td></tr><tr><td></td><td>Membre</td><td></td><td></td></tr>
<tr><td></td><td>Membre</td><td></td><td></td></tr></table>
<h2>2. Offres reçues (TUNEPS et plis physiques)</h2>
<table><tr><th>Lot</th><th>Soumissionnaire</th><th>Date / heure de dépôt</th><th>Pièces manquantes</th><th>Observations</th></tr>{lots}</table>
<p class="note">Rafik ne dispose pas des offres : les lignes sont à compléter par la commission. Les demandes de pièces
complémentaires suivent l'article 60 (délai fixé par la commission).</p>
<h2>3. Observations</h2><p>……………………………………………………………………………………</p>
<h2>4. Signatures des membres</h2><p>……………………………………………………………………………………</p>
<p class="note">Sources : Art. 58 à 60 — Décret 2014-1039 (procédure ordinaire) ; Art. 51 (procédure simplifiée).
Document généré à partir des données du marché {_e(s['reference'])}.</p>
</body></html>"""
