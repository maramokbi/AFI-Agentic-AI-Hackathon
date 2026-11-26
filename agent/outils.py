"""Outils de l'agent Dalila (M4) : lecture des CSV de l'AFI avec pandas.

Règles (contracts.md, section 5) :
- chaque outil renvoie un dictionnaire ;
- aucun outil ne renvoie le nom d'un promoteur : seules les colonnes des listes
  blanches ci-dessous peuvent sortir.

Les CSV sont lus dans donnees/csv (fournis par P2). Si un fichier manque, l'outil lit
le fichier FICTIF du même nom dans donnees/exemple et le signale par "exemple": True.
"""

from pathlib import Path
from typing import Any, Optional

import pandas as pd
import yaml

RACINE = Path(__file__).resolve().parent.parent

# Listes blanches : seules ces colonnes peuvent sortir d'un outil.
COLONNES_ZONE = [
    "code_zone", "zone_libelle_francais", "zone_libelle_arabe", "gouv_id",
    "zone_sup_total", "zone_sup_amenager", "zone_devReg", "prixunitaire",
    "zone_long", "zone_lat",
]
COLONNES_LOT = ["LOT_ID", "ZONE_ID", "LOT_NUM", "LOT_SUP_LOTIS", "LOT_ETAT"]
COLONNES_COMMODITE = ["zc_libelle_francais", "zc_distance", "zc_unite"]
COLONNES_SERVICE_PROCHE = ["categorie", "nom", "distance_km"]
COLONNES_SERVICE_AFI = ["nom", "conditions", "pieces", "frais", "lieu_depot", "lien"]


def _config() -> dict:
    with open(RACINE / "config.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def _lire(nom: str) -> tuple[pd.DataFrame, bool]:
    """Lit <nom>.csv. Renvoie (tableau, exemple) ; exemple=True si données fictives."""
    chemins = _config()["chemins"]
    reel = RACINE / chemins["csv"] / f"{nom}.csv"
    if reel.exists():
        return pd.read_csv(reel, encoding="utf-8"), False
    return pd.read_csv(RACINE / chemins["exemple"] / f"{nom}.csv", encoding="utf-8"), True


def _lignes(df: pd.DataFrame, colonnes: list[str]) -> list[dict[str, Any]]:
    """Garde seulement les colonnes autorisées et remplace les cases vides par None."""
    garde = [c for c in colonnes if c in df.columns]
    propre = df[garde].astype(object).where(df[garde].notna(), None)
    return propre.to_dict(orient="records")


def _contient(serie: pd.Series, texte: str) -> pd.Series:
    """Recherche de texte sans tenir compte des majuscules."""
    return serie.fillna("").astype(str).str.contains(str(texte), case=False, regex=False)


def _gouv_id(gouvernorat: Any) -> tuple[Optional[int], bool]:
    """Transforme un nom (ou un numéro) de gouvernorat en gouv_id."""
    if isinstance(gouvernorat, int) or str(gouvernorat).strip().isdigit():
        return int(gouvernorat), False
    table, exemple = _lire("gouvernorats")
    trouve = table[_contient(table["gouvernorat"], str(gouvernorat).strip())]
    if trouve.empty:
        return None, exemple
    return int(trouve.iloc[0]["gouv_id"]), exemple


def rechercher_zones(
    gouvernorat: Optional[str] = None,
    surface_min: Optional[float] = None,
    prix_max: Optional[float] = None,
    dev_regional: Optional[bool] = None,
    commodite: Optional[str] = None,
) -> dict[str, Any]:
    """Cherche des zones. Chaque critère laissé à None est ignoré.

    - gouvernorat : nom ou numéro du gouvernorat ;
    - surface_min : la zone doit avoir au moins un lot de cette surface (m²) ;
    - prix_max : prix unitaire maximum de la zone ;
    - dev_regional : True = zones de développement régional seulement ;
    - commodite : texte cherché dans les commodités et services proches (ex. « port »).
    """
    zones, exemple = _lire("zones")

    if gouvernorat is not None:
        gid, ex = _gouv_id(gouvernorat)
        exemple = exemple or ex
        if gid is None:
            return {"ok": False, "erreur": f"Gouvernorat inconnu : {gouvernorat}", "exemple": exemple}
        zones = zones[zones["gouv_id"] == gid]

    if prix_max is not None:
        zones = zones[zones["prixunitaire"] <= prix_max]

    if dev_regional is not None:
        zones = zones[zones["zone_devReg"] == (1 if dev_regional else 0)]

    if surface_min is not None:
        lots, ex = _lire("lots")
        exemple = exemple or ex
        assez_grands = lots[lots["LOT_SUP_LOTIS"] >= surface_min]["ZONE_ID"].astype(str)
        zones = zones[zones["code_zone"].astype(str).isin(set(assez_grands))]

    if commodite is not None:
        commodites, ex1 = _lire("zone_commodites")
        services, ex2 = _lire("zone_services")
        exemple = exemple or ex1 or ex2
        ids = set(commodites[_contient(commodites["zc_libelle_francais"], commodite)]["code_zone"])
        ids |= set(services[_contient(services["categorie"], commodite)]["code_zone"])
        ids |= set(services[_contient(services["nom"], commodite)]["code_zone"])
        zones = zones[zones["code_zone"].isin(ids)]

    resultat = _lignes(zones.sort_values("prixunitaire"), COLONNES_ZONE)
    return {"ok": True, "nombre": len(resultat), "zones": resultat, "exemple": exemple}


def lister_lots(
    zone_id: int,
    surface_min: Optional[float] = None,
    surface_max: Optional[float] = None,
) -> dict[str, Any]:
    """Liste les lots d'une zone, avec une surface entre surface_min et surface_max (m²)."""
    lots, exemple = _lire("lots")
    lots = lots[lots["ZONE_ID"].astype(str) == str(zone_id)]
    if surface_min is not None:
        lots = lots[lots["LOT_SUP_LOTIS"] >= surface_min]
    if surface_max is not None:
        lots = lots[lots["LOT_SUP_LOTIS"] <= surface_max]
    resultat = _lignes(lots.sort_values("LOT_SUP_LOTIS"), COLONNES_LOT)
    return {"ok": True, "zone_id": int(zone_id), "nombre": len(resultat), "lots": resultat, "exemple": exemple}


def details_zone(zone_id: int) -> dict[str, Any]:
    """Fiche d'une zone : caractéristiques, commodités, services proches, nombre de lots."""
    zones, ex1 = _lire("zones")
    zone = zones[zones["code_zone"].astype(str) == str(zone_id)]
    if zone.empty:
        return {"ok": False, "erreur": f"Zone inconnue : {zone_id}", "exemple": ex1}

    commodites, ex2 = _lire("zone_commodites")
    services, ex3 = _lire("zone_services")
    lots, ex4 = _lire("lots")

    def meme_zone(df: pd.DataFrame, colonne: str) -> pd.DataFrame:
        return df[df[colonne].astype(str) == str(zone_id)]

    return {
        "ok": True,
        "zone": _lignes(zone, COLONNES_ZONE)[0],
        "commodites": _lignes(meme_zone(commodites, "code_zone"), COLONNES_COMMODITE),
        "services_proches": _lignes(meme_zone(services, "code_zone"), COLONNES_SERVICE_PROCHE),
        "nombre_lots": int(len(meme_zone(lots, "ZONE_ID"))),
        "exemple": ex1 or ex2 or ex3 or ex4,
    }


def service_afi(nom: str) -> dict[str, Any]:
    """Fiche d'un service de l'AFI : conditions, pièces, frais, lieu de dépôt, lien."""
    services, exemple = _lire("services_afi")
    trouve = services[_contient(services["nom"], nom)]
    if trouve.empty:
        return {
            "ok": False,
            "erreur": f"Service inconnu : {nom}",
            "services_disponibles": services["nom"].tolist(),
            "exemple": exemple,
        }
    return {"ok": True, "service": _lignes(trouve, COLONNES_SERVICE_AFI)[0], "exemple": exemple}


def contact_afi() -> dict[str, Any]:
    """Coordonnées de l'AFI, lues dans config.yaml (section contact)."""
    contact = _config().get("contact", {})
    complet = all(v != "A_COMPLETER" for v in contact.values())
    return {"ok": True, "contact": contact, "complet": complet}
