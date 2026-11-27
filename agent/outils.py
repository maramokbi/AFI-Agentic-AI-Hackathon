"""Outils SQL de l'agent Dalila (tâche M4), sur les CSV de P2 lus avec pandas.

Règles de la fiche P3 :
- chaque outil renvoie un dictionnaire ;
- jamais le nom d'un promoteur : seules les colonnes des listes blanches peuvent sortir.

Les CSV sont dans donnees/csv/<table>.csv (chemin réglé dans config.yaml).
"""

import re
import unicodedata
from pathlib import Path
from typing import Any, Optional

import pandas as pd
import yaml

RACINE = Path(__file__).resolve().parent.parent

# Listes blanches : seules ces colonnes peuvent sortir d'un outil.
COLONNES_ZONE = [
    "code_zone", "zone_libelle_francais", "zone_libelle_arabe", "gouv_id",
    "prixunitaire", "zone_sup_total", "zone_sup_amenager", "zone_devReg",
]
COLONNES_LOT = ["LOT_ID", "ZONE_ID", "LOT_NUM", "LOT_SUP_LOTIS", "LOT_ETAT"]
COLONNES_COMMODITE = ["zc_libelle_francais", "zc_distance", "zc_unite"]
COLONNES_SERVICE_PROCHE = ["categorie", "nom", "distance_km"]

# Les fiches de service de l'AFI sont les entrées 12 à 25 de chatbot_connaissances.
SERVICES_ID_MIN, SERVICES_ID_MAX = 12, 25

# afi.sql ne contient que gouv_id, sans le nom. Cette correspondance est déduite des
# noms de zones de chaque gouv_id (ex. 20 : « Ghriba Sfax », « Thyna »). À confirmer.
GOUVERNORATS = {
    1: "Tunis", 2: "Ariana", 3: "Ben Arous", 4: "Manouba", 5: "Béja", 6: "Bizerte",
    7: "Gabès", 8: "Gafsa", 9: "Jendouba", 10: "Kairouan", 11: "Kasserine", 12: "Kébili",
    13: "Le Kef", 14: "Mahdia", 15: "Médenine", 16: "Monastir", 17: "Nabeul",
    18: "Sidi Bouzid", 19: "Siliana", 20: "Sfax", 21: "Sousse", 22: "Tataouine",
    23: "Tozeur", 24: "Zaghouan",
}


def _config() -> dict:
    with open(RACINE / "config.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def _lire(table: str) -> pd.DataFrame:
    """Lit donnees/csv/<table>.csv."""
    return pd.read_csv(RACINE / _config()["chemins"]["csv"] / f"{table}.csv", encoding="utf-8")


def _lignes(df: pd.DataFrame, colonnes: list[str]) -> list[dict[str, Any]]:
    """Garde seulement les colonnes autorisées et remplace les cases vides par None."""
    garde = [c for c in colonnes if c in df.columns]
    propre = df[garde].astype(object).where(df[garde].notna(), None)
    return propre.to_dict(orient="records")


def _simple(texte: Any) -> str:
    """Minuscules et sans accents : « Gabès » et « gabes » deviennent identiques."""
    decompose = unicodedata.normalize("NFD", str(texte))
    return "".join(c for c in decompose if unicodedata.category(c) != "Mn").lower().strip()


def _contient(serie: pd.Series, texte: str) -> pd.Series:
    """Vrai si un mot de la case commence par le texte (« port » ne trouve pas « aéroport »)."""
    motif = r"(?:^|[^a-z0-9])" + re.escape(_simple(texte))
    return serie.fillna("").astype(str).map(_simple).str.contains(motif, regex=True)


def _gouv_id(gouvernorat: Any) -> Optional[int]:
    """Transforme un nom de gouvernorat (ou son numéro) en gouv_id."""
    if str(gouvernorat).strip().isdigit():
        return int(gouvernorat)
    for gid, nom in GOUVERNORATS.items():
        if _simple(nom) == _simple(gouvernorat):
            return gid
    return None


def _lots_disponibles(lots: pd.DataFrame) -> pd.DataFrame:
    """Garde les lots dont LOT_ETAT est dans config.yaml (lots.etats_disponibles).

    Liste vide = valeurs pas encore envoyées par P2 : aucun filtre n'est appliqué.
    """
    etats = _config().get("lots", {}).get("etats_disponibles") or []
    return lots[lots["LOT_ETAT"].isin(etats)] if etats else lots


def rechercher_zones(
    gouvernorat: Optional[str] = None,
    surface_min: Optional[float] = None,
    prix_max: Optional[float] = None,
    dev_regional: Optional[bool] = None,
    commodite: Optional[str] = None,
) -> dict[str, Any]:
    """Les 5 meilleures zones, triées par prix. Un critère laissé à None est ignoré."""
    zones = _lire("zones")

    if gouvernorat is not None:
        gid = _gouv_id(gouvernorat)
        if gid is None:
            return {"ok": False, "erreur": f"Gouvernorat inconnu : {gouvernorat}"}
        zones = zones[zones["gouv_id"] == gid]

    if prix_max is not None:
        zones = zones[zones["prixunitaire"] <= prix_max]

    if dev_regional is not None:
        zones = zones[zones["zone_devReg"] == (1 if dev_regional else 0)]

    if surface_min is not None:
        lots = _lots_disponibles(_lire("lots"))
        assez_grands = lots[lots["LOT_SUP_LOTIS"] >= surface_min]["ZONE_ID"].astype(str)
        zones = zones[zones["code_zone"].astype(str).isin(set(assez_grands))]

    if commodite is not None:
        commodites = _lire("zone_commodites")
        services = _lire("zone_services")
        ids = set(commodites[_contient(commodites["zc_libelle_francais"], commodite)]["code_zone"])
        ids |= set(services[_contient(services["categorie"], commodite)]["code_zone"])
        ids |= set(services[_contient(services["nom"], commodite)]["code_zone"])
        zones = zones[zones["code_zone"].isin(ids)]

    # Triées par prix ; un prix à 0 veut dire « non renseigné », donc en dernier.
    zones = zones.sort_values("prixunitaire", key=lambda s: s.where(s > 0), na_position="last")
    resultat = _lignes(zones.head(5), COLONNES_ZONE)
    for zone in resultat:
        zone["gouvernorat"] = GOUVERNORATS.get(zone["gouv_id"])
    return {"ok": True, "nombre": len(resultat), "zones": resultat}


def lister_lots(
    zone_id: int,
    surface_min: Optional[float] = None,
    surface_max: Optional[float] = None,
) -> dict[str, Any]:
    """Les lots disponibles d'une zone, entre surface_min et surface_max (m²)."""
    lots = _lire("lots")
    lots = _lots_disponibles(lots[lots["ZONE_ID"].astype(str) == str(zone_id)])
    if surface_min is not None:
        lots = lots[lots["LOT_SUP_LOTIS"] >= surface_min]
    if surface_max is not None:
        lots = lots[lots["LOT_SUP_LOTIS"] <= surface_max]
    resultat = _lignes(lots.sort_values("LOT_SUP_LOTIS"), COLONNES_LOT)
    return {"ok": True, "zone_id": int(zone_id), "nombre": len(resultat), "lots": resultat}


def details_zone(zone_id: int) -> dict[str, Any]:
    """Prix, surface, commodités et services proches d'une zone."""
    zones = _lire("zones")
    zone = zones[zones["code_zone"].astype(str) == str(zone_id)]
    if zone.empty:
        return {"ok": False, "erreur": f"Zone inconnue : {zone_id}"}

    def meme_zone(table: str) -> pd.DataFrame:
        df = _lire(table)
        return df[df["code_zone"].astype(str) == str(zone_id)]

    fiche = _lignes(zone, COLONNES_ZONE)[0]
    fiche["gouvernorat"] = GOUVERNORATS.get(fiche["gouv_id"])
    return {
        "ok": True,
        "zone": fiche,
        "commodites": _lignes(meme_zone("zone_commodites"), COLONNES_COMMODITE),
        "services_proches": _lignes(meme_zone("zone_services"), COLONNES_SERVICE_PROCHE),
    }


def service_afi(nom: str) -> dict[str, Any]:
    """La fiche d'un service de l'AFI (entrées 12 à 25 de chatbot_connaissances)."""
    fiches = _lire("chatbot_connaissances")
    fiches = fiches[fiches["id"].between(SERVICES_ID_MIN, SERVICES_ID_MAX)]
    trouve = fiches[_contient(fiches["question"], nom) | _contient(fiches["mots_cles"], nom)]
    if trouve.empty:
        return {
            "ok": False,
            "erreur": f"Service inconnu : {nom}",
            "services_disponibles": fiches["question"].tolist(),
        }
    fiche = trouve.iloc[0]
    return {
        "ok": True,
        "service": fiche["question"],
        "fiche": fiche["reponse"],
        "source": f"chatbot_connaissances:{int(fiche['id'])}",
        "source_libelle": "FAQ officielle de l'AFI",
    }


def contact_afi() -> dict[str, Any]:
    """Téléphones, e-mail et adresse de l'AFI (fiche « contact » de chatbot_connaissances)."""
    fiches = _lire("chatbot_connaissances")
    trouve = fiches[_contient(fiches["mots_cles"], "contact")]
    if trouve.empty:
        return {"ok": False, "erreur": "Fiche de contact introuvable"}
    fiche = trouve.iloc[0]
    return {
        "ok": True,
        "contact": fiche["reponse"],
        "source": f"chatbot_connaissances:{int(fiche['id'])}",
        "source_libelle": "FAQ officielle de l'AFI",
    }
