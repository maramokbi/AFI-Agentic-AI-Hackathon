"""Outils de l'agent (P3) branchés sur la base Dalila, prêts à remplacer agent/outils.py.

Mêmes noms, mêmes paramètres et mêmes clés de résultat que les outils CSV de la branche p3-agent
(`rechercher_zones`, `lister_lots`, `details_zone`, `service_afi`, `contact_afi`) : les gabarits de
réponse de P3 marchent sans changement. Les règles de P2 sont appliquées ici une fois pour toutes :
  - un lot est disponible seulement si son étape est confirmée disponible (v_lots.disponible) ;
  - on ne liste que les zones visibles sur la carte (les zones cachées recoupent les visibles) ;
  - aucun nom de promoteur n'existe dans la base.
Deux outils de plus : `rechercher_documents` (règles, démarches, avantages, avec un verdict de
pertinence) et `regles_zone` (urbanisme d'une zone, phrase exacte et lien PDF à la page).

Quand un outil ne trouve rien, il le signale à l'admin (questions à traiter). Pour que le
signalement garde la question du visiteur, P3 entoure sa réponse de `contexte_question` :

    from donnees import outils_agent as outils
    with outils.contexte_question(message, question_fr, lang, session_id, history):
        resultat = agent.repondre(question_fr, history)

Dans agent/agent.py : `from donnees import outils_agent as outils` à la place de `from agent import outils`,
et ajouter `outils.OUTILS_OLLAMA` à la liste OUTILS.
"""
from __future__ import annotations

import contextlib
import contextvars
import re
import threading
import unicodedata
from typing import Any, Optional

from donnees.reglages import config, connexion_lecture

SERVICES_ID_MIN, SERVICES_ID_MAX = 12, 25
SOURCE_FAQ = "FAQ officielle de l'AFI"   # libellé montré au visiteur ; l'identifiant reste dans « source »
_question: contextvars.ContextVar[dict | None] = contextvars.ContextVar("question_dalila", default=None)


# ---------------------------------------------------------------- outils communs
def _simple(texte: Any) -> str:
    d = unicodedata.normalize("NFD", str(texte or ""))
    return "".join(c for c in d if unicodedata.category(c) != "Mn").lower().strip()


def _contient(valeur: Any, texte: str) -> bool:
    """Vrai si un mot de la valeur commence par le texte (« port » ne trouve pas « aéroport »)."""
    return bool(re.search(r"(?:^|[^a-z0-9])" + re.escape(_simple(texte)), _simple(valeur)))


def _json(v: Any) -> Any:
    """Decimal et dates de Postgres → types JSON (P3 envoie les résultats au LLM en JSON)."""
    from datetime import date, datetime
    from decimal import Decimal

    if isinstance(v, Decimal):
        return int(v) if v == v.to_integral_value() else float(v)
    if isinstance(v, (date, datetime)):
        return v.isoformat()
    return v


def _lignes(sql: str, params: tuple = ()) -> list[dict]:
    with connexion_lecture().cursor() as cur:
        cur.execute(sql, params)
        noms = [c.name for c in cur.description]
        return [{n: _json(x) for n, x in zip(noms, l)} for l in cur.fetchall()]


def _gouvernorat(nom: Any) -> Optional[dict]:
    if nom is None:
        return None
    if str(nom).strip().isdigit():
        r = _lignes("SELECT id, nom_fr FROM dalila.gouvernorats WHERE id = %s", (int(nom),))
        return r[0] if r else None
    gouvernorats = _lignes("SELECT id, nom_fr, nom_ar FROM dalila.gouvernorats")
    for g in gouvernorats:
        if _simple(nom) in (_simple(g["nom_fr"]), _simple(g["nom_ar"])):
            return g
    # forme mal écrite ou tunisienne (« gaseline », « binzart », « kef ») : résolveur commun
    from donnees.entites import resoudre_lieux

    compris = next((l["nom"] for l in resoudre_lieux(str(nom)) if l["type"] == "gouvernorat"), None)
    return next((g for g in gouvernorats if g["nom_fr"] == compris), None)


def _signaler(type_: str, sujet: str | None = None, **kw) -> None:
    """Signale à l'admin (en arrière-plan) avec la question du visiteur en cours, si P3 l'a donnée."""
    from donnees.signalements import signaler

    q = _question.get() or {}
    signaler(q.get("message") or sujet or "", q.get("question_fr"), q.get("lang"), type=type_,
             personne=q.get("personne"), sujet=sujet, **kw)


@contextlib.contextmanager
def contexte_question(message: str, question_fr: str | None = None, lang: str | None = None,
                      personne: str | None = None, history: list[dict] | None = None):
    """Garde la question du visiteur pendant la réponse ; signale aussi un visiteur perdu."""
    from donnees.signalements import est_incompris, signaler

    jeton = _question.set({"message": message, "question_fr": question_fr, "lang": lang, "personne": personne})
    if est_incompris(message):
        precedente = next((h.get("content") for h in reversed(history or []) if h.get("role") == "user"), None)
        signaler(precedente or message, None, lang, type="incompris", personne=personne,
                 details={"message": message})
    elif history:
        threading.Thread(target=_question_repetee, args=(message, history, lang, personne), daemon=True).start()
    try:
        yield
    finally:
        _question.reset(jeton)


def _question_repetee(message: str, history: list[dict], lang: str | None, personne: str | None) -> None:
    """Le visiteur repose presque la même question : la réponse précédente ne l'a pas aidé."""
    try:
        from donnees.indexation import vecteurs
        from donnees.signalements import signaler

        avant = next((h.get("content") for h in reversed(history) if h.get("role") == "user"), None)
        if not avant or avant.strip() == message.strip():
            return
        a, b = vecteurs([avant, message])
        if float(a @ b) >= 0.88:
            signaler(message, None, lang, type="incompris", personne=personne,
                     details={"raison": "question reformulée", "precedente": avant}, attendre=True)
    except Exception as e:  # noqa: BLE001
        print(f"contrôle de répétition ignoré : {e}")


TYPES_DISTANCE = ("aeroport", "port", "gare", "autoroute", "route")
_MOTS_COMMODITE = [("aeroport", r"a[eé]roport|airport|matar|مطار|flughafen|havaliman"), ("port", r"\bports?\b|mina|ميناء|hafen|liman"),
                   ("gare", r"gare|train|ferroviaire|محطة|qitar|bahnhof"), ("autoroute", r"autoroute|highway|طريق سيارة|autobahn"),
                   ("route", r"route nationale|\brn\b|\bgp\b"), ("electricite", r"[eé]lectricit|kva|كهرباء|ka7raba|strom"),
                   ("eau", r"\beau\b|water|ماء|wasser"), ("gaz", r"\bgaz\b|\bgas\b|غاز"),
                   ("telephone", r"t[eé]l[eé]phon|fibre|internet"), ("assainissement", r"assainiss|[eé]gout|onas|تطهير"),
                   ("gmg", r"\bgmg\b|groupement de maintenance")]


def type_commodite(texte: str) -> str | None:
    """« près d'un port », « matar », « ميناء » → port ; None si ce n'est pas une commodité connue."""
    t = _simple(texte)
    return next((ty for ty, motif in _MOTS_COMMODITE if re.search(motif, t)), None)


def _zone_p3(z: dict) -> dict:
    """Une ligne de v_zones avec les clés des outils CSV de P3, plus les champs utiles de P2."""
    return {
        "code_zone": z["code_zone"], "zone_libelle_francais": z["nom_fr"], "zone_libelle_arabe": z["nom_ar"],
        "gouv_id": z["gouv_id"], "gouvernorat": z["gouvernorat"], "prixunitaire": z["prix_m2"],
        "zone_sup_total": z["superficie_totale_m2"], "zone_sup_amenager": z["superficie_amenagee_m2"],
        "zone_devReg": 1 if z["dev_regional"] else 0,
        "nb_lots_disponibles": z["nb_lots_disponibles"],
        "plus_grand_lot_disponible_m2": z["plus_grand_lot_disponible_m2"],
        "cahier_charges_url": z["cahier_charges_url"],
    }


# ---------------------------------------------------------------- outils de P3, sur la base
def rechercher_zones(gouvernorat: Optional[str] = None, surface_min: Optional[float] = None,
                     prix_max: Optional[float] = None, dev_regional: Optional[bool] = None,
                     commodite: Optional[str] = None) -> dict[str, Any]:
    """Les 5 meilleures zones visibles sur la carte, triées par prix. Un critère à None est ignoré."""
    conditions, params = ["z.visible_carte"], []
    g = None
    if gouvernorat is not None:
        g = _gouvernorat(gouvernorat)
        if g is None:
            return {"ok": False, "erreur": f"Gouvernorat inconnu : {gouvernorat}"}
        conditions.append("z.gouv_id = %s"); params.append(g["id"])
    if prix_max is not None:
        conditions.append("z.prix_m2 <= %s"); params.append(prix_max)
    if dev_regional is not None:
        conditions.append("z.dev_regional = %s"); params.append(bool(dev_regional))
    if surface_min is not None:
        conditions.append("""EXISTS (SELECT 1 FROM dalila.v_lots l WHERE l.code_zone = z.code_zone
                             AND l.disponible AND l.superficie_m2 >= %s)"""); params.append(surface_min)
    zones = _lignes(f"SELECT * FROM dalila.v_zones z WHERE {' AND '.join(conditions)} "
                    f"ORDER BY z.prix_m2 NULLS LAST, z.nom_fr", tuple(params))
    proximite = {}
    if commodite is not None:
        type_c = type_commodite(commodite)
        if type_c in TYPES_DISTANCE:   # « près d'un port » : distance réelle au port, la plus proche d'abord
            rayon = config()["recherche"].get("rayon_km", 30)
            proximite = {r["code_zone"]: r for r in _lignes(
                "SELECT code_zone, lieu, distance_km FROM dalila.v_commodites WHERE type = %s AND distance_km <= %s",
                (type_c, rayon))}
            zones = sorted((z for z in zones if z["code_zone"] in proximite),
                           key=lambda z: (proximite[z["code_zone"]]["distance_km"], z["prix_m2"] is None, z["prix_m2"] or 0))
        elif type_c:                   # équipement : la zone l'a-t-elle ?
            avec = {r["code_zone"] for r in _lignes(
                "SELECT code_zone FROM dalila.v_commodites WHERE type = %s AND valeur IS NOT NULL "
                "AND valeur NOT IN ('non précisé', 'non actif', 'non constitué', 'zone non assainie')", (type_c,))}
            zones = [z for z in zones if z["code_zone"] in avec]
        else:                          # banque, hôpital, hôtel… : services de proximité
            avec = {r["code_zone"] for r in _lignes("SELECT code_zone, categorie AS t FROM dalila.services_proximite "
                                                    "UNION ALL SELECT code_zone, nom FROM dalila.services_proximite")
                    if _contient(r["t"], commodite)}
            zones = [z for z in zones if z["code_zone"] in avec]
    resultat = {"ok": True, "nombre": min(len(zones), 5), "zones": [_zone_p3(z) for z in zones[:5]]}
    if g is not None:
        resultat["gouvernorat_compris"] = g["nom_fr"]   # nom officiel retenu (« gaseline » → Kasserine)
    for z in resultat["zones"]:
        if z["code_zone"] in proximite:
            p = proximite[z["code_zone"]]
            z["proximite"] = {"commodite": commodite, "lieu": p["lieu"], "distance_km": p["distance_km"]}
    if not zones:
        # la donnée existe mais rien ne répond : besoin à remonter à l'AFI, et une piste pour le visiteur
        sujet = ("lot disponible ≥ " + f"{surface_min:g} m²" if surface_min else "zone")             + (f" à {g['nom_fr']}" if g else "") + (f", prix ≤ {prix_max:g} DT/m²" if prix_max else "")             + (f", près de : {commodite}" if commodite else "") + (", développement régional" if dev_regional else "")
        _signaler("demande_non_satisfaite", sujet,
                  details={"outil": "rechercher_zones", "gouvernorat": gouvernorat, "surface_min": surface_min,
                           "prix_max": prix_max, "commodite": commodite})
        if surface_min is not None:
            proche = _lignes(f"""SELECT l.code_zone, z.nom_fr, l.superficie_m2 FROM dalila.v_lots l
                                 JOIN dalila.v_zones z USING (code_zone)
                                 WHERE z.visible_carte AND l.disponible {'AND z.gouv_id = %s' if g else ''}
                                 ORDER BY l.superficie_m2 DESC NULLS LAST LIMIT 1""", (g["id"],) if g else ())
            if proche:
                resultat["plus_grand_lot_disponible"] = {"code_zone": proche[0]["code_zone"],
                                                         "zone_libelle_francais": proche[0]["nom_fr"],
                                                         "superficie_m2": proche[0]["superficie_m2"]}
        resultat["statut_inconnu"] = _lignes(
            f"""SELECT count(*) AS n FROM dalila.v_lots l JOIN dalila.v_zones z USING (code_zone)
                WHERE z.visible_carte AND l.statut_inconnu {'AND z.gouv_id = %s' if g else ''}""",
            (g["id"],) if g else ())[0]["n"]
    return resultat


def lister_lots(zone_id: int, surface_min: Optional[float] = None,
                surface_max: Optional[float] = None) -> dict[str, Any]:
    """Les lots disponibles d'une zone, entre surface_min et surface_max (m²), du plus petit au plus grand."""
    lots = _lignes("""SELECT lot_id, code_zone, numero, superficie_m2, etape FROM dalila.v_lots
                      WHERE code_zone = %s AND disponible AND (%s::numeric IS NULL OR superficie_m2 >= %s)
                        AND (%s::numeric IS NULL OR superficie_m2 <= %s)
                      ORDER BY superficie_m2 NULLS LAST, numero""",
                   (int(zone_id), surface_min, surface_min, surface_max, surface_max))
    inconnus = _lignes("SELECT count(*) AS n FROM dalila.v_lots WHERE code_zone = %s AND statut_inconnu",
                       (int(zone_id),))[0]["n"]
    resultat = {"ok": True, "zone_id": int(zone_id), "nombre": len(lots), "statut_inconnu": inconnus,
                "lots": [{"LOT_ID": l["lot_id"], "ZONE_ID": l["code_zone"], "LOT_NUM": l["numero"],
                          "LOT_SUP_LOTIS": l["superficie_m2"], "LOT_ETAT": l["etape"]} for l in lots]}
    if not lots:
        zone = _lignes("SELECT nom_fr FROM dalila.zones WHERE code_zone = %s", (int(zone_id),))
        nom = zone[0]["nom_fr"] if zone else str(zone_id)
        borne = f" ≥ {surface_min:g} m²" if surface_min else ""
        _signaler("demande_non_satisfaite", f"lot disponible{borne} à {nom}", code_zone=int(zone_id),
                  details={"outil": "lister_lots", "surface_min": surface_min, "surface_max": surface_max})
    return resultat


def details_zone(zone_id: int) -> dict[str, Any]:
    """Prix, surface, commodités, services proches et lien du cahier des charges d'une zone."""
    zone = _lignes("SELECT * FROM dalila.v_zones WHERE code_zone = %s", (int(zone_id),))
    if not zone:
        return {"ok": False, "erreur": f"Zone inconnue : {zone_id}"}
    # mêmes clés que les CSV de P3 (zc_*), mais lisibles : « Port (La Goulette) : 140 km », « Électricité : 100 kVA/ha »
    commodites = _lignes("""SELECT CASE WHEN lieu IS NOT NULL THEN libelle || ' (' || lieu || ')' ELSE libelle END
                                   AS zc_libelle_francais,
                                   coalesce(distance_km::text, '') AS zc_distance,
                                   CASE WHEN distance_km IS NOT NULL THEN 'km' ELSE coalesce(valeur, '') END AS zc_unite,
                                   type, lieu, distance_km, valeur
                            FROM dalila.v_commodites WHERE code_zone = %s
                            ORDER BY distance_km IS NULL, distance_km, libelle""", (int(zone_id),))
    services = _lignes("""SELECT categorie, nom, distance_km FROM dalila.services_proximite
                          WHERE code_zone = %s ORDER BY distance_km NULLS LAST LIMIT 15""", (int(zone_id),))
    nb_regles = _lignes("SELECT count(*) AS n FROM dalila.regles_zone WHERE code_zone = %s", (int(zone_id),))[0]["n"]
    return {"ok": True, "zone": _zone_p3(zone[0]), "commodites": commodites, "services_proches": services,
            "nb_regles": nb_regles}


def _fiche_par_mot_cle(fiches: list[dict], phrase: str) -> Optional[dict]:
    """Fiche dont un mot-clé (colonne mots_cles, séparés par des virgules) figure en entier dans la phrase.
    Le mot-clé le plus long l'emporte (« attestation de mainlevée » avant « attestation »)."""
    texte = f" {_simple(phrase)} "
    meilleur, longueur = None, 0
    for f in fiches:
        for mot in (f.get("mots_cles") or "").split(","):
            mot = _simple(mot).strip()
            if len(mot) >= 5 and len(mot) > longueur and re.search(rf"(?<![a-z0-9]){re.escape(mot)}(?![a-z0-9])", texte):
                meilleur, longueur = f, len(mot)
    return meilleur


def service_afi(nom: str) -> dict[str, Any]:
    """La fiche d'un service de l'AFI (connaissances 12 à 25) : conditions, pièces, frais, lieu, lien."""
    fiches = _lignes("SELECT id, question, reponse, mots_cles FROM dalila.connaissances "
                     "WHERE actif AND id BETWEEN %s AND %s ORDER BY id", (SERVICES_ID_MIN, SERVICES_ID_MAX))
    trouve = next((f for f in fiches if _contient(f["question"], nom) or _contient(f["mots_cles"], nom)), None)
    if trouve is None:   # un mot-clé de fiche cité dans la phrase (« atestation de main levée comment faire »)
        trouve = _fiche_par_mot_cle(fiches, nom)
    if trouve is None:   # pas le nom exact : recherche par le sens parmi les fiches de service
        from donnees.recherche import rechercher_documents

        # fiches de service : classement RRF seul (le reclassement léger n'est mesuré que sur les documents ;
        # vu : « atestation de main levée » donnait la fiche leasing avec lui)
        for r in rechercher_documents(nom, origines=["connaissance"], k=5, leger=False):
            if SERVICES_ID_MIN <= r["origine_id"] <= SERVICES_ID_MAX and r["verdict"] != "hors_sujet":
                trouve = next(f for f in fiches if f["id"] == r["origine_id"])
                break
    if trouve is None:
        _signaler("information_absente", f"service AFI : {nom}", details={"outil": "service_afi", "nom": nom})
        return {"ok": False, "erreur": f"Service inconnu : {nom}",
                "services_disponibles": [f["question"] for f in fiches]}
    return {"ok": True, "service": trouve["question"], "fiche": trouve["reponse"],
            "source": f"chatbot_connaissances:{trouve['id']}", "source_libelle": SOURCE_FAQ}


def contact_afi() -> dict[str, Any]:
    """Téléphones, e-mail et adresse de l'AFI (fiche « contact » de la FAQ)."""
    fiche = _lignes("SELECT id, reponse FROM dalila.connaissances WHERE actif AND mots_cles ILIKE '%%contact%%' "
                    "ORDER BY id LIMIT 1")
    if not fiche:
        return {"ok": False, "erreur": "Fiche de contact introuvable"}
    return {"ok": True, "contact": fiche[0]["reponse"], "source": f"chatbot_connaissances:{fiche[0]['id']}",
            "source_libelle": SOURCE_FAQ}


# ---------------------------------------------------------------- nouveaux outils
def rechercher_documents(question_fr: str, question_originale: Optional[str] = None,
                         code_zone: Optional[int] = None) -> dict[str, Any]:
    """Passages des cahiers des charges, de la FAQ et des pages web qui répondent à la question.

    verdict : pertinent (répondre en citant), incertain (répondre avec prudence), hors_sujet
    (dire qu'on ne sait pas et donner le contact de l'AFI). Signale à l'admin sauf si pertinent.
    """
    from donnees.recherche import rechercher_documents as chercher
    from donnees.signalements import classer

    res = chercher(question_fr, question_originale, code_zone)
    verdict = res[0]["verdict"] if res else "hors_sujet"
    sortie = {"ok": True, "verdict": verdict, "confiance": res[0]["confiance"] if res else None,
              "passages": [{"texte": r["texte"], "source": r["citation"], "url_page": r["url_page"],
                            "page": r["page_debut"], "origine": r["origine"], "code_zone": r["code_zone"],
                            "origine_id": r.get("origine_id"), "similarite": r.get("similarite"),
                            # provenance : fichier, adresse officielle, date d'extraction, statut OCR
                            "document_id": r.get("document_id"), "fichier": r.get("fichier"),
                            "source_officielle": r.get("source_officielle"), "extrait_le": r.get("extrait_le"),
                            "statut_validation": r.get("statut_validation")}
                           for r in (res if verdict != "hors_sujet" else [])]}
    if verdict != "pertinent":
        q = _question.get() or {}
        type_ = classer(q.get("message") or question_originale or question_fr, question_fr, verdict, code_zone)
        if type_:
            _signaler(type_, None, resultats=res, code_zone=code_zone)
        sortie["consigne"] = ("Aucune source sûre : dire que l'information n'est pas disponible et donner le contact de l'AFI."
                              if verdict == "hors_sujet" else
                              "Sources peu sûres : répondre avec prudence, citer la source, proposer le contact de l'AFI.")
        if type_ == "hors_perimetre":
            sortie["consigne"] = "Question hors du domaine de l'AFI : le dire poliment et proposer de l'aide sur les terrains, zones et démarches."
    return sortie


def regles_zone(code_zone: int, regles: Optional[list[str]] = None) -> dict[str, Any]:
    """Règles d'urbanisme d'une zone (COS, hauteur, retraits, activités…), phrase exacte + page + lien PDF."""
    from donnees.recherche import lien_page
    from donnees.recherche import regles_zone as lire

    lignes = lire(int(code_zone), regles)
    for r in lignes:
        r["url_page"] = lien_page({"url": r.get("url_publique"), "origine": "cahier_charges", "page_debut": r.get("page")})
    sortie = {"ok": True, "zone_id": int(code_zone), "nombre": len(lignes), "regles": lignes}
    if not lignes:
        zone = _lignes("SELECT nom_fr FROM dalila.zones WHERE code_zone = %s", (int(code_zone),))
        nom = zone[0]["nom_fr"] if zone else str(code_zone)
        sortie["document_manquant"] = True
        sortie["consigne"] = "Le cahier des charges de cette zone n'est pas disponible : orienter vers l'AFI."
        _signaler("document_manquant", f"cahier des charges de {nom}", code_zone=int(code_zone),
                  details={"outil": "regles_zone", "regles": regles})
    return sortie


def _outil(nom: str, description: str, parametres: dict, requis: list[str]) -> dict:
    return {"type": "function", "function": {"name": nom, "description": description,
            "parameters": {"type": "object", "properties": parametres, "required": requis}}}


# Les deux nouveaux outils au format « tools » d'Ollama, à ajouter à la liste OUTILS de P3.
OUTILS_OLLAMA = [
    _outil("rechercher_documents",
           "Pour toute question de texte : règles d'urbanisme, démarches, pièces à fournir, avantages, "
           "incitations, fonctionnement de l'AFI. Renvoie des passages avec leur source et un verdict. "
           "Si verdict = hors_sujet, ne rien inventer : donner le contact de l'AFI.",
           {"question_fr": {"type": "string", "description": "La question en français"},
            "question_originale": {"type": "string", "description": "Le message du visiteur tel quel"},
            "code_zone": {"type": "integer", "description": "Code de la zone si la question en cite une"}},
           ["question_fr"]),
    _outil("regles_zone",
           "Règles d'urbanisme d'une zone donnée (COS, CUF, hauteur maximale, retraits, clôtures, superficie "
           "minimale, espaces verts, stationnement, activités autorisées ou interdites), avec la phrase exacte et la page.",
           {"code_zone": {"type": "integer", "description": "Code de la zone"},
            "regles": {"type": "array", "items": {"type": "string"},
                       "description": "Filtre : cos, cuf, hauteur_max, retrait, clotures, superficie_min, "
                                      "espaces_verts, stationnement, activites_autorisees, activites_interdites"}},
           ["code_zone"]),
]

OUTILS = {"rechercher_zones": rechercher_zones, "lister_lots": lister_lots, "details_zone": details_zone,
          "service_afi": service_afi, "contact_afi": contact_afi,
          "rechercher_documents": rechercher_documents, "regles_zone": regles_zone}
