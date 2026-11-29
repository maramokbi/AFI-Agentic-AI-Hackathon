"""Estimation indicative du prix d'un lot : surface × prix catalogue de la zone (calculée par le code, jamais par le modèle).

Ajoutée sous une réponse qui propose des lots (plus grand lot disponible, lots d'une zone). Toujours présentée comme
indicative : prix catalogue de la zone (dalila.zones.prix_m2) × surface, hors frais, à confirmer auprès de l'AFI.
"""
from __future__ import annotations

import re
from typing import Optional

LOTS_MAX = 3

T = {
    "fr": ("💰 Estimation indicative (surface × prix catalogue de la zone, hors frais, à confirmer auprès de l'AFI) :",
           "• {lot}{zone} : {s} m² × {p} DT/m² ≈ **{total} DT**", "Lot n° {n}", "Plus grand lot"),
    "en": ("💰 Indicative estimate (area × zone list price, excluding fees, to be confirmed with the AFI):",
           "• {lot}{zone}: {s} m² × {p} DT/m² ≈ **{total} DT**", "Lot no. {n}", "Largest lot"),
    "ar": ("💰 تقدير تقريبي (المساحة × السعر المرجعي للمنطقة، دون المصاريف، يجب التأكد منه لدى الوكالة) :",
           "• {lot}{zone} : {s} م² × {p} د.ت/م² ≈ **{total} د.ت**", "المقسم عدد {n}", "أكبر مقسم"),
}
T["tn"] = T["ar"]


def _nombre(x: float) -> str:
    return f"{x:,.0f}".replace(",", " ")


def _lots(donnees: Optional[list]) -> list[dict]:
    """(code_zone, surface, numéro, nom de zone) des lots proposés par les outils."""
    out: list[dict] = []
    for r in donnees or []:
        if not isinstance(r, dict):
            continue
        g = r.get("plus_grand_lot_disponible")
        if isinstance(g, dict) and g.get("code_zone") and g.get("superficie_m2"):
            out.append({"zone": int(g["code_zone"]), "surface": float(g["superficie_m2"]), "num": None,
                        "nom": g.get("zone_libelle_francais")})
        for l in r.get("lots") or []:
            if isinstance(l, dict) and l.get("LOT_SUP_LOTIS") and (l.get("ZONE_ID") or r.get("zone_id")):
                out.append({"zone": int(l.get("ZONE_ID") or r.get("zone_id")), "surface": float(l["LOT_SUP_LOTIS"]),
                            "num": l.get("LOT_NUM"), "nom": None})
    vus, res = set(), []
    for l in out:
        cle = (l["zone"], l["surface"], l["num"])
        if cle not in vus:
            vus.add(cle)
            res.append(l)
    return res[:LOTS_MAX]


def ajouter_estimation(message: str, donnees: Optional[list], lang: str) -> str:
    lots = _lots(donnees)
    if not lots:
        return message
    try:
        from donnees.reglages import connexion
        with connexion() as conn:
            prix = dict(conn.execute("SELECT code_zone, prix_m2 FROM dalila.zones WHERE code_zone = ANY(%s) AND prix_m2 > 0",
                                     ([l["zone"] for l in lots],)).fetchall())
    except Exception:
        return message
    t = T.get(lang) or T["fr"]
    lignes = []
    for l in lots:
        p = prix.get(l["zone"])
        if not p:
            continue
        p = float(p)
        lot = t[2].format(n=l["num"]) if l["num"] else t[3]
        zone = f" ({l['nom']})" if l["nom"] else ""
        lignes.append(t[1].format(lot=lot, zone=zone, s=_nombre(l["surface"]), p=_nombre(p), total=_nombre(l["surface"] * p)))
    if not lignes:
        return message
    bloc = "\n".join([t[0], *lignes])
    # avant les boutons [[CHOIX:…]] et les liens de documents (affichés à part par la page)
    m = re.search(r"\n?(\[\[(?:CHOIX|PDF):)", message)
    if m:
        return message[:m.start()].rstrip() + "\n\n" + bloc + "\n" + message[m.start():].lstrip("\n")
    return message.rstrip() + "\n\n" + bloc
