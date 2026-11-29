"""Gestion centralisée des jeux de données de l'AFI (espace Admin) et synchronisation de toute la plateforme.

Principe : une seule source de vérité par jeu de données, la version active (table jeu_donnees + ligne_source).
- Import / remplacement : le fichier est lu, comparé à la version active (aperçu des écarts), puis appliqué sur
  confirmation : nouvelle version, ancienne archivée.
- Modification d'une ligne, ajout, suppression, restauration : nouvelle version également (historique linéaire).
- Après chaque nouvelle version, les marchés, lots et étapes du tableau de suivi sont reconstruits à partir des
  lignes ; les étapes saisies dans Rafik par les agents sont conservées. Échéances, alertes, tableaux de bord et
  outils de Rafik relisent la base à chaque requête : ils voient les nouvelles données immédiatement.
- `version_donnees()` change à chaque nouvelle version : l'interface la surveille et se recharge.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import secrets
import shutil
import time
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy import delete, func, select

from .config import reglages
from .db import session
from .ingest import excel, plan, tableaux
from .ingest.tableaux import ErreurFichier
from .models import Evenement, JeuDonnees, Journal, LigneSource, Lot, Marche

JEUX = {
    "suivi": {"libelle": "Tableau de suivi des marchés", "libelle_ar": "جدول متابعة الصفقات",
              "description": "Appels d'offres et consultations : étapes datées, commissions, titulaires, montants. "
                             "Source des marchés, échéances, alertes et indicateurs.",
              "fichier_config": "excel_marches"},
    "plan": {"libelle": "Plan prévisionnel annuel", "libelle_ar": "المخطط التقديري السنوي للصفقات",
             "description": "Appels d'offres et consultations programmés : coût estimé, financement, calendrier "
                            "prévisionnel par étape. Comparé au tableau de suivi (prévu / réalisé).",
             "fichier_config": "excel_plan"},
}
_ATTENTE: dict[str, dict] = {}   # fichiers analysés en attente de confirmation (jeton → contenu)
_DUREE_ATTENTE_S = 3600


class ErreurDonnees(ValueError):
    pass


# --------------------------------------------------------------------------- lecture de la version active
def _actif(s, code: str) -> JeuDonnees | None:
    return s.execute(select(JeuDonnees).where(JeuDonnees.code == code, JeuDonnees.actif)).scalar_one_or_none()


def _grilles(s, jeu: JeuDonnees) -> dict[str, dict[int, dict]]:
    g: dict[str, dict[int, dict]] = {f["code"]: {} for f in (jeu.structure or {}).get("feuilles", [])}
    for l in s.execute(select(LigneSource).where(LigneSource.jeu_id == jeu.id).order_by(LigneSource.ligne)).scalars():
        g.setdefault(l.feuille, {})[l.ligne] = dict(l.valeurs)
    return g


def actif(code: str) -> tuple[dict | None, dict[str, dict[int, dict]]]:
    """(description de la version active, grilles) ; (None, {}) si le jeu n'a jamais été chargé."""
    with session() as s:
        j = _actif(s, code)
        if not j:
            return None, {}
        return _decrire(j), _grilles(s, j)


def version_donnees() -> int:
    """Change à chaque nouvelle version d'un jeu de données (l'interface la surveille)."""
    with session() as s:
        return s.execute(select(func.coalesce(func.max(JeuDonnees.id), 0))).scalar()


def _decrire(j: JeuDonnees) -> dict:
    return {"id": j.id, "code": j.code, "version": j.version, "origine": j.origine, "nom_fichier": j.nom_fichier,
            "format": j.format, "empreinte": j.empreinte, "actif": j.actif, "cree_le": j.cree_le,
            "cree_par": j.cree_par, "commentaire": j.commentaire, "lignes": j.lignes,
            "resume": j.resume or {}, "fichier_conserve": bool(j.chemin and Path(j.chemin).exists())}


def etat_public() -> dict:
    """Ce que voient les employés : quelle version de chaque jeu alimente la plateforme."""
    with session() as s:
        return {code: (lambda j: {"version": j.version, "mis_a_jour_le": j.cree_le, "origine": j.origine,
                                  "nom_fichier": j.nom_fichier, "lignes": j.lignes} if j else None)(_actif(s, code))
                for code in JEUX}


def historique(code: str) -> list[dict]:
    with session() as s:
        return [_decrire(j) for j in s.execute(select(JeuDonnees).where(JeuDonnees.code == code)
                                               .order_by(JeuDonnees.version.desc())).scalars()]


def liste() -> list[dict]:
    with session() as s:
        out = []
        for code, info in JEUX.items():
            j = _actif(s, code)
            n = s.execute(select(func.count()).select_from(JeuDonnees).where(JeuDonnees.code == code)).scalar()
            out.append({"code": code, **{k: v for k, v in info.items() if k != "fichier_config"},
                        "actif": _decrire(j) if j else None, "versions": n,
                        "feuilles": [{"code": f["code"], "libelle": f["libelle"], "nom": f["nom"]}
                                     for f in ((j.structure or {}).get("feuilles", []) if j else [])]})
        return out


# --------------------------------------------------------------------------- lecture d'un fichier
def _lire_fichier(code: str, contenu: bytes, nom: str) -> tuple[dict, dict, str]:
    if code not in JEUX:
        raise ErreurDonnees(f"Jeu de données inconnu : {code}")
    ext = Path(nom or "").suffix.lower()
    if ext in (".xlsx", ".xlsm") or contenu[:2] == b"PK":
        structure, grilles = tableaux.lire_xlsx(code, contenu)
        return structure, grilles, "xlsx"
    if ext in (".csv", ".txt"):
        with session() as s:
            ja = _actif(s, code)
            structure = ja.structure if ja else None
        return structure, tableaux.lire_csv(code, contenu, structure), "csv"
    if ext == ".xls":
        raise ErreurFichier("Format .xls (Excel 97-2003) non pris en charge : enregistrez le fichier en .xlsx.")
    raise ErreurFichier("Format non reconnu : importez un classeur .xlsx ou un fichier .csv.")


def _avertissements(code: str, grilles: dict) -> list[str]:
    av: list[str] = []
    if code == "suivi":
        g = grilles.get("suivi", {})
        dates = {"L": "Date d'insertion sur le plan", "N": "Date réelle d'insertion sur TUNEPS",
                 "O": "Date d'ouverture sur TUNEPS", "Q": "Date d'envoi pour évaluation",
                 "S": "Date de réception du rapport", "AB": "Date de soumission à la commission",
                 "AF": "Date du conseil d'administration", "AH": "Date de signature PDG",
                 "AI": "Date d'enregistrement"}
        for r, v in sorted(g.items()):
            for c, lib in dates.items():
                x = v.get(c)
                if x not in (None, "", "/") and not isinstance(x, (int, float)) and excel._date(x)[0] is None \
                        and "غير مبرمج" not in str(x):
                    av.append(f"Ligne {r} : « {lib} » illisible ({str(x)[:30]}) — la date sera ignorée.")
        sans_ref = [r for r, v in g.items() if not v.get("C") and v.get("D")]
        if sans_ref:
            av.append(f"{len(sans_ref)} ligne(s) sans « Référence AO/CS » (consultations pas encore lancées) : "
                      f"visibles dans le tableau, sans fiche marché.")
    return av[:40]


# --------------------------------------------------------------------------- comparaison avec la version active
def _cle_suivi(m: dict) -> dict:
    return {
        "Objet": m["objet_ar"], "Nature d'AO": m["procedure"], "Délai contractuel (j)": m["delai_execution_j"],
        "Plan prévisionnel": m["plan_statut"], "N° CA": m["numero_ca"], "N° commission": m["numero_cicm"],
        "Avis commission": m["observation_cicm"],
        **{f"Étape : {e['type']}": e["date"].isoformat() for e in m["evenements"]},
        **{f"Lot {l['numero']}": f"{l['titulaire'] or ('infructueux' if l['infructueux'] else '—')} · "
                                 f"{l['montant'] if l['montant'] is not None else '—'}" for l in m["lots"]},
    }


def _ecarts_suivi(ancien: dict, nouveau: dict) -> dict:
    a = {m["reference"]: _cle_suivi(m) for m in excel.lire_grille(ancien.get("suivi", {}))} if ancien else {}
    n = {m["reference"]: _cle_suivi(m) for m in excel.lire_grille(nouveau.get("suivi", {}))}
    modifies = []
    for ref in sorted(set(a) & set(n)):
        champs = sorted(set(a[ref]) | set(n[ref]))
        diff = [{"champ": c, "avant": a[ref].get(c), "apres": n[ref].get(c)} for c in champs
                if str(a[ref].get(c)) != str(n[ref].get(c))]
        if diff:
            modifies.append({"reference": ref, "changements": diff})
    return {"ajoutes": sorted(set(n) - set(a)), "retires": sorted(set(a) - set(n)), "modifies": modifies,
            "marches_avant": len(a), "marches_apres": len(n)}


def _ecarts_lignes(ancien: dict, nouveau: dict) -> dict:
    av = {(f, r): v for f, g in (ancien or {}).items() for r, v in g.items()}
    nv = {(f, r): v for f, g in nouveau.items() for r, v in g.items()}
    cellules = sum(1 for k in set(av) & set(nv) for c in set(av[k]) | set(nv[k])
                   if str(av[k].get(c)) != str(nv[k].get(c)))
    return {"lignes_avant": len(av), "lignes_apres": len(nv), "lignes_ajoutees": len(set(nv) - set(av)),
            "lignes_retirees": len(set(av) - set(nv)),
            "lignes_modifiees": sum(1 for k in set(av) & set(nv) if av[k] != nv[k]), "cellules_modifiees": cellules}


def _etapes_saisies_orphelines(nouveau: dict) -> list[dict]:
    refs = {m["reference"] for m in excel.lire_grille(nouveau.get("suivi", {}))}
    with session() as s:
        rows = s.execute(select(Marche.reference, Evenement.type, Evenement.date).join(Evenement)
                         .where(Evenement.source == "saisie", Marche.simule.is_(False))).all()
    return [{"reference": r, "type": t, "date": d} for r, t, d in rows if r not in refs]


# --------------------------------------------------------------------------- import en deux temps
def analyser(code: str, contenu: bytes, nom: str) -> dict:
    """Lit le fichier, le compare à la version active ; rien n'est modifié. Renvoie un jeton pour l'appliquer."""
    if not contenu:
        raise ErreurFichier("Fichier vide.")
    if len(contenu) > 20 * 1024 * 1024:
        raise ErreurFichier("Fichier trop volumineux (20 Mo au maximum).")
    structure, grilles, fmt = _lire_fichier(code, contenu, nom)
    actuel, g_actuel = actif(code)
    resume = _resume(code, structure, grilles)
    apercu = {"code": code, "nom_fichier": nom, "format": fmt, "resume": resume,
              "avertissements": _avertissements(code, grilles), "lignes": _ecarts_lignes(g_actuel, grilles),
              "version_active": actuel["version"] if actuel else None,
              "identique": bool(actuel and actuel.get("empreinte") == hashlib.sha256(contenu).hexdigest())}
    if code == "suivi":
        apercu["marches"] = _ecarts_suivi(g_actuel, grilles)
        apercu["etapes_saisies_orphelines"] = _etapes_saisies_orphelines(grilles)
    maintenant = time.time()
    for j in [j for j, v in _ATTENTE.items() if maintenant - v["t"] > _DUREE_ATTENTE_S]:
        _ATTENTE.pop(j, None)
    jeton = secrets.token_urlsafe(16)
    _ATTENTE[jeton] = {"t": maintenant, "code": code, "nom": nom, "format": fmt, "contenu": contenu,
                       "structure": structure, "grilles": grilles}
    return {**apercu, "jeton": jeton}


def appliquer(jeton: str, par: str, commentaire: str | None = None) -> dict:
    a = _ATTENTE.pop(jeton, None)
    if not a:
        raise ErreurDonnees("Aperçu expiré ou déjà appliqué : analysez de nouveau le fichier.")
    empreinte = hashlib.sha256(a["contenu"]).hexdigest()
    dossier = reglages().dossier_sources / a["code"]
    dossier.mkdir(parents=True, exist_ok=True)
    horo = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    chemin = dossier / f"{horo}_{empreinte[:10]}.{a['format']}"
    chemin.write_bytes(a["contenu"])
    return creer_version(a["code"], "import", a["structure"], a["grilles"], par, commentaire=commentaire,
                         nom_fichier=a["nom"], fmt=a["format"], empreinte=empreinte, chemin=str(chemin))


# --------------------------------------------------------------------------- versions
def _resume(code: str, structure: dict, grilles: dict) -> dict:
    r: dict[str, Any] = {"feuilles": {f["code"]: len(grilles.get(f["code"], {})) for f in structure["feuilles"]}}
    if code == "suivi":
        ms = excel.lire_grille(grilles.get("suivi", {}))
        r.update({"marches": len(ms), "lots": sum(len(m["lots"]) for m in ms),
                  "lignes_sans_reference": sum(1 for v in grilles.get("suivi", {}).values() if not v.get("C"))})
    else:
        ls = plan.lignes(structure, grilles)
        r.update({"lignes_plan": len(ls), "cout_total_kdt": round(sum(l["cout_kdt"] or 0 for l in ls), 3)})
    return r


def creer_version(code: str, origine: str, structure: dict, grilles: dict, par: str, *, commentaire=None,
                  nom_fichier=None, fmt=None, empreinte=None, chemin=None) -> dict:
    """Nouvelle version active + synchronisation de la plateforme, dans une seule transaction."""
    resume = _resume(code, structure, grilles)
    with session() as s:
        ancien = _actif(s, code)
        n = (s.execute(select(func.max(JeuDonnees.version)).where(JeuDonnees.code == code)).scalar() or 0) + 1
        if ancien:
            ancien.actif = False
        j = JeuDonnees(code=code, version=n, origine=origine, nom_fichier=nom_fichier, format=fmt, empreinte=empreinte,
                       chemin=chemin, actif=True, cree_par=par, commentaire=commentaire,
                       lignes=sum(len(g) for g in grilles.values()), structure=structure, resume=resume)
        s.add(j)
        s.flush()
        for feuille, g in grilles.items():
            for ligne, valeurs in g.items():
                s.add(LigneSource(jeu_id=j.id, feuille=feuille, ligne=int(ligne), valeurs=valeurs))
        sync = synchroniser(s, code, grilles)
        s.add(Journal(role="admin_donnees", action=f"donnees_{origine}", objet=f"{JEUX[code]['libelle']} v{n}",
                      details={"par": par, "fichier": nom_fichier, "commentaire": commentaire, "resume": resume,
                               "synchronisation": sync, "version_precedente": ancien.version if ancien else None}))
        res = {"version": _decrire(j), "synchronisation": sync}
    from .moteur import calendrier
    calendrier.vider_cache()
    return res


def synchroniser(s, code: str, grilles: dict) -> dict:
    """Reconstruit ce qui dépend du jeu : pour le suivi, les marchés réels (les étapes saisies sont conservées)."""
    if code != "suivi":
        return {"plan": "relu à chaque requête"}
    reels = excel.lire_grille(grilles.get("suivi", {}))
    saisies: dict[str, list[dict]] = {}
    for ref, e in s.execute(select(Marche.reference, Evenement).join(Evenement)
                            .where(Evenement.source == "saisie", Marche.simule.is_(False))).all():
        saisies.setdefault(ref, []).append({"type": e.type, "date": e.date, "heure": e.heure, "detail": e.detail,
                                            "piece": e.piece, "saisi_par": e.saisi_par, "valide_par": e.valide_par})
    s.execute(delete(Marche).where(Marche.simule.is_(False)))
    s.flush()
    conservees = 0
    for m in reels:
        mm = ajouter_marche_reel(s, m)
        for e in saisies.pop(m["reference"], []):
            mm.evenements.append(Evenement(source="saisie", **e))
            conservees += 1
    return {"marches": len(reels), "lots": sum(len(m["lots"]) for m in reels), "etapes_saisies_conservees": conservees,
            "etapes_saisies_perdues": sum(len(v) for v in saisies.values())}


def ajouter_marche_reel(s, m: dict) -> Marche:
    mm = Marche(reference=m["reference"], objet_ar=m["objet_ar"], nature=m["nature"], nature_deduite=True,
                procedure=m["procedure"], delai_execution_j=m["delai_execution_j"], plan_statut=m["plan_statut"],
                numero_ca=m["numero_ca"], numero_cicm=m["numero_cicm"], observation_cicm=m["observation_cicm"],
                relance=m["relance"], source=m["source"], simule=False, donnees_excel=m["donnees_excel"])
    for l in m["lots"]:
        mm.lots.append(Lot(numero=l["numero"], titulaire=l["titulaire"],
                           montant=Decimal(str(l["montant"])) if l["montant"] is not None else None,
                           infructueux=l["infructueux"]))
    for e in m["evenements"]:
        mm.evenements.append(Evenement(type=e["type"], date=e["date"], heure=e["heure"], detail=e["detail"],
                                       source="excel", saisi_par="import Excel AFI"))
    s.add(mm)
    return mm


def amorcer(par: str = "système (fichier de configuration)") -> dict:
    """Crée la version 1 d'un jeu jamais chargé, à partir du fichier indiqué dans la configuration (.env)."""
    fait = {}
    for code, info in JEUX.items():
        with session() as s:
            if _actif(s, code):
                continue
        chemin = getattr(reglages(), info["fichier_config"])
        if not chemin or not Path(chemin).exists():
            fait[code] = "fichier absent"
            continue
        contenu = Path(chemin).read_bytes()
        structure, grilles = tableaux.lire_xlsx(code, contenu)
        dossier = reglages().dossier_sources / code
        dossier.mkdir(parents=True, exist_ok=True)
        copie = dossier / f"initial_{hashlib.sha256(contenu).hexdigest()[:10]}.xlsx"
        shutil.copyfile(chemin, copie)
        creer_version(code, "initial", structure, grilles, par, nom_fichier=Path(chemin).name, fmt="xlsx",
                      empreinte=hashlib.sha256(contenu).hexdigest(), chemin=str(copie),
                      commentaire="Chargement initial depuis le fichier de configuration")
        fait[code] = "chargé"
    return fait


# --------------------------------------------------------------------------- modifications de lignes
def _copie_active(code: str) -> tuple[dict, dict, dict]:
    j, g = actif(code)
    if not j:
        raise ErreurDonnees("Aucune version active : importez d'abord le fichier.")
    with session() as s:
        structure = _actif(s, code).structure
    return j, structure, {f: {r: dict(v) for r, v in x.items()} for f, x in g.items()}


def _lettres(structure: dict, feuille: str) -> set[str]:
    for f in structure["feuilles"]:
        if f["code"] == feuille:
            return {l for c in f["colonnes"] for l in c["lettres"]}
    raise ErreurDonnees(f"Feuille inconnue : {feuille}")


def _nettoyer(v: Any) -> Any:
    if v is None:
        return None
    if isinstance(v, str):
        v = v.strip()
        return v or None
    return v


def modifier_ligne(code: str, feuille: str, ligne: int, valeurs: dict, par: str, commentaire: str | None = None) -> dict:
    j, structure, g = _copie_active(code)
    if ligne not in g.get(feuille, {}):
        raise ErreurDonnees(f"Ligne {ligne} introuvable.")
    permis = _lettres(structure, feuille)
    inconnues = set(valeurs) - permis
    if inconnues:
        raise ErreurDonnees(f"Colonnes inconnues : {', '.join(sorted(inconnues))}")
    avant = dict(g[feuille][ligne])
    for c, v in valeurs.items():
        v = _nettoyer(v)
        if v is None:
            g[feuille][ligne].pop(c, None)
        else:
            g[feuille][ligne][c] = v
    if g[feuille][ligne] == avant:
        raise ErreurDonnees("Aucune valeur modifiée.")
    detail = {c: {"avant": avant.get(c), "apres": g[feuille][ligne].get(c)} for c in valeurs
              if avant.get(c) != g[feuille][ligne].get(c)}
    return creer_version(code, "edition", structure, g, par,
                         commentaire=commentaire or f"Ligne {ligne} modifiée ({', '.join(detail)})",
                         nom_fichier=j["nom_fichier"], fmt=None) | {"modifications": detail}


def ajouter_ligne(code: str, feuille: str, valeurs: dict, par: str, commentaire: str | None = None) -> dict:
    _, structure, g = _copie_active(code)
    permis = _lettres(structure, feuille)
    v = {c: _nettoyer(x) for c, x in valeurs.items() if c in permis and _nettoyer(x) is not None}
    if not v:
        raise ErreurDonnees("La nouvelle ligne est vide.")
    debut = next(f["debut"] for f in structure["feuilles"] if f["code"] == feuille)
    n = max(g.get(feuille, {}), default=debut - 1) + 1
    g.setdefault(feuille, {})[n] = v
    return creer_version(code, "edition", structure, g, par, commentaire=commentaire or f"Ligne {n} ajoutée") | {"ligne": n}


def supprimer_ligne(code: str, feuille: str, ligne: int, par: str, commentaire: str | None = None) -> dict:
    _, structure, g = _copie_active(code)
    if ligne not in g.get(feuille, {}):
        raise ErreurDonnees(f"Ligne {ligne} introuvable.")
    g[feuille].pop(ligne)
    return creer_version(code, "edition", structure, g, par, commentaire=commentaire or f"Ligne {ligne} supprimée")


def restaurer(code: str, version: int, par: str) -> dict:
    with session() as s:
        j = s.execute(select(JeuDonnees).where(JeuDonnees.code == code, JeuDonnees.version == version)).scalar_one_or_none()
        if not j:
            raise ErreurDonnees(f"Version {version} introuvable.")
        if j.actif:
            raise ErreurDonnees("Cette version est déjà active.")
        structure, grilles = j.structure, _grilles(s, j)
        info = {"nom_fichier": j.nom_fichier, "fmt": j.format, "empreinte": j.empreinte, "chemin": j.chemin}
    return creer_version(code, "restauration", structure, grilles, par,
                         commentaire=f"Restauration de la version {version}", **info)


# --------------------------------------------------------------------------- export
def exporter(code: str, fmt: str, version: int | None = None) -> tuple[bytes, str, str]:
    with session() as s:
        q = select(JeuDonnees).where(JeuDonnees.code == code)
        j = s.execute(q.where(JeuDonnees.version == version) if version else q.where(JeuDonnees.actif)).scalar_one_or_none()
        if not j:
            raise ErreurDonnees("Aucune donnée à exporter.")
        structure, grilles, v = j.structure, _grilles(s, j), j.version
    base = f"rafik_{code}_v{v}_{dt.date.today():%Y%m%d}"
    if fmt == "csv":
        return tableaux.ecrire_csv(structure, grilles), f"{base}.csv", "text/csv; charset=utf-8"
    return (tableaux.ecrire_xlsx(structure, grilles), f"{base}.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


# --------------------------------------------------------------------------- lecture pour les vues employés
def structure_et_lignes(code: str) -> tuple[dict | None, dict, dict]:
    """(structure, grilles, description de la version) de la version active."""
    with session() as s:
        j = _actif(s, code)
        if not j:
            return None, {}, {}
        return j.structure, _grilles(s, j), _decrire(j)
