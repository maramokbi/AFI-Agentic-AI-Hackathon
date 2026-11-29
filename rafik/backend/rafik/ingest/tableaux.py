"""Lecture et écriture des tableaux de l'AFI, cellule par cellule, en gardant leur structure d'origine.

Deux jeux de données :
- « suivi » : tableau de suivi des marchés (feuille « آجال الصفقات », en-têtes lignes 6-7, données dès la ligne 8) ;
- « plan »  : plan prévisionnel annuel (feuilles « طلبات العروض » et « الإستشارات », en-têtes lignes 7-8, données dès 9).

Une grille est un dictionnaire {numéro de ligne: {lettre de colonne: valeur}}. Les valeurs sont gardées telles
qu'Excel les montre (dates au format jj/mm/aaaa [hh:mm], nombres, textes) : la grille se stocke en JSON, se réexporte à
l'identique et se relit par le même code que le fichier d'origine (ingest/excel.py).
"""
from __future__ import annotations

import csv
import datetime as dt
import io
import re
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import column_index_from_string, get_column_letter

Grille = dict[int, dict[str, Any]]

# description des feuilles : (code, nom de la feuille, ligne des groupes, ligne des titres, 1re ligne de données,
# première et dernière colonne, colonne qui identifie une ligne de données)
FEUILLES = {
    "suivi": [("suivi", "آجال الصفقات", 6, 7, 8, "B", "AL", ("B", "C"))],
    "plan": [("ao", "طلبات العروض", 7, 8, 9, "A", "P", ("A",)),
             ("cs", "الإستشارات", 7, 8, 9, "A", "N", ("A",))],
}
LIBELLES_FEUILLES = {"suivi": "Tableau de suivi des marchés", "ao": "Appels d'offres (طلبات العروض)",
                     "cs": "Consultations (الإستشارات)"}
_DATE = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})(?:\s+(\d{1,2}):(\d{2}))?$")


class ErreurFichier(ValueError):
    """Fichier illisible ou qui ne ressemble pas au tableau attendu : message destiné à l'administrateur."""


# --------------------------------------------------------------------------- cellules
def cellule(v: Any) -> Any:
    """Valeur Excel → valeur JSON, sous la forme qu'un agent de l'AFI lit dans le tableau."""
    if v is None:
        return None
    if isinstance(v, dt.datetime):
        return v.strftime("%d/%m/%Y %H:%M") if (v.hour or v.minute) else v.strftime("%d/%m/%Y")
    if isinstance(v, dt.date):
        return v.strftime("%d/%m/%Y")
    if isinstance(v, float) and v.is_integer() and abs(v) < 1e12:
        return int(v)
    if isinstance(v, str):
        s = v.strip()
        return s or None
    return v


def en_date(v: Any) -> dt.datetime | None:
    """« 19/05/2026 09:30 » → datetime (pour l'export Excel et les tris)."""
    if not isinstance(v, str):
        return None
    m = _DATE.match(v.strip())
    if not m:
        return None
    try:
        return dt.datetime(int(m[3]), int(m[2]), int(m[1]), int(m[4] or 0), int(m[5] or 0))
    except ValueError:
        return None


def _texte(v: Any) -> str:
    return re.sub(r"\s+", " ", str(v or "")).strip()


def cle_titre(v: Any) -> str:
    """Titre de colonne normalisé pour rapprocher les en-têtes d'un CSV de ceux du tableau."""
    return re.sub(r"[^\w]+", "", _texte(v).lower().replace("’", "'"))


# --------------------------------------------------------------------------- en-têtes
def _entetes(ws, lg: int, lt: int, c0: str, c1: str) -> list[dict]:
    """Colonnes d'une feuille : titre (ligne lt), groupe (ligne lg) ; une fusion horizontale dans la ligne des titres
    regroupe plusieurs colonnes Excel sous un seul titre (ex. « Progression des procédures » sur H:K)."""
    i0, i1 = column_index_from_string(c0), column_index_from_string(c1)
    fusions = list(ws.merged_cells.ranges)

    def fusion(ligne: int, col: int):
        for r in fusions:
            if r.min_row <= ligne <= r.max_row and r.min_col <= col <= r.max_col:
                return r
        return None

    colonnes: list[dict] = []
    deja: set[int] = set()
    for c in range(i0, i1 + 1):
        if c in deja:
            continue
        f_t = fusion(lt, c)
        vertical = f_t is not None and f_t.min_row <= lg  # titre fusionné sur les deux lignes d'en-tête
        if vertical:
            titre = ws.cell(f_t.min_row, f_t.min_col).value
            groupe = None
            lettres = [get_column_letter(x) for x in range(f_t.min_col, f_t.max_col + 1)]
        else:
            if f_t is not None:
                titre = ws.cell(lt, f_t.min_col).value
                lettres = [get_column_letter(x) for x in range(f_t.min_col, f_t.max_col + 1)]
            else:
                titre = ws.cell(lt, c).value
                lettres = [get_column_letter(c)]
            f_g = fusion(lg, c)
            groupe = ws.cell(lg, f_g.min_col).value if f_g else ws.cell(lg, c).value
            if not titre and groupe and not f_g:  # en-tête sur la seule ligne des groupes
                titre, groupe = groupe, None
        for lt_ in lettres:
            deja.add(column_index_from_string(lt_))
        if not _texte(titre) and not _texte(groupe):
            continue
        colonnes.append({"cle": lettres[0], "lettres": lettres, "titre": _texte(titre) or lettres[0],
                         "groupe": _texte(groupe) or None})
    # une colonne qui répète la référence et l'objet en fin de tableau (lecture d'un tableau très large) est un doublon
    vus: dict[str, int] = {}
    for col in colonnes:
        k = cle_titre(col["titre"])
        vus[k] = vus.get(k, 0) + 1
        col["doublon"] = vus[k] > 1 and k in (cle_titre("Référence AO/CS"), cle_titre("Objet"))
    return colonnes


def _feuille(wb, nom: str, position: int):
    if nom in wb.sheetnames:
        return wb[nom]
    if position < len(wb.worksheets):
        return wb.worksheets[position]
    raise ErreurFichier(f"Feuille « {nom} » introuvable dans le classeur.")


# --------------------------------------------------------------------------- lecture
def lire_xlsx(code: str, contenu: bytes) -> tuple[dict, dict[str, Grille]]:
    """Renvoie (structure, {feuille: grille}) pour un classeur de l'AFI."""
    try:
        wb = openpyxl.load_workbook(io.BytesIO(contenu), data_only=True)
    except Exception as e:  # noqa: BLE001 - tout fichier illisible est refusé avec un message clair
        raise ErreurFichier(f"Le fichier n'est pas un classeur Excel lisible (.xlsx) : {e}") from e
    structure: dict = {"feuilles": []}
    grilles: dict[str, Grille] = {}
    for i, (cf, nom, lg, lt, debut, c0, c1, ident) in enumerate(FEUILLES[code]):
        ws = _feuille(wb, nom, i)
        colonnes = _entetes(ws, lg, lt, c0, c1)
        titre = next((_texte(ws.cell(r, c).value) for r in range(1, lg) for c in range(1, 40)
                      if len(_texte(ws.cell(r, c).value)) > 25), None)
        lettres = [l for col in colonnes for l in col["lettres"]]
        grille: Grille = {}
        derniere = 0
        for r in range(debut, ws.max_row + 1):
            ligne = {l: cellule(ws.cell(r, column_index_from_string(l)).value) for l in lettres}
            ligne = {k: v for k, v in ligne.items() if v is not None}
            if any(ligne.get(x) not in (None, "") for x in ident):
                if code == "plan" and not isinstance(ligne.get("A"), (int, float)):
                    continue  # notes de bas de tableau
                grille[r] = ligne
                derniere = r
            elif derniere and r - derniere > 3:
                break  # fin du tableau (le tableau de bord en bas de feuille n'est pas une donnée)
        structure["feuilles"].append({"code": cf, "nom": ws.title, "libelle": LIBELLES_FEUILLES[cf], "titre": titre,
                                      "ligne_groupes": lg, "ligne_titres": lt, "debut": debut, "colonnes": colonnes})
        grilles[cf] = grille
    if code == "suivi" and not any(cle_titre(c["titre"]) == cle_titre("Référence AO/CS")
                                   for c in structure["feuilles"][0]["colonnes"]):
        raise ErreurFichier("Colonne « Référence AO/CS » introuvable : ce fichier n'a pas la structure du tableau de "
                            "suivi des marchés de l'AFI (en-têtes attendus en ligne 7).")
    if code == "plan" and not any(cle_titre(c["titre"]) == cle_titre("الموضوع")
                                  for c in structure["feuilles"][0]["colonnes"]):
        raise ErreurFichier("Colonne « الموضوع » introuvable : ce fichier n'a pas la structure du plan prévisionnel.")
    return structure, grilles


def _decoder(contenu: bytes) -> str:
    for enc in ("utf-8-sig", "cp1256", "cp1252"):
        try:
            return contenu.decode(enc)
        except UnicodeDecodeError:
            continue
    raise ErreurFichier("Encodage du CSV non reconnu : enregistrez-le en « CSV UTF-8 ».")


def lire_csv(code: str, contenu: bytes, structure: dict) -> dict[str, Grille]:
    """CSV avec une ligne d'en-têtes reprenant les titres du tableau (export de Rafik ou « Enregistrer sous CSV »).

    Les colonnes sont reconnues par leur titre, dans la structure de la version active : l'ordre peut changer, une
    colonne inconnue est ignorée. Pour le plan, une colonne « Feuille » (ao / cs) indique la feuille de chaque ligne.
    """
    if not structure:
        raise ErreurFichier("Importez d'abord le classeur Excel d'origine : il fixe la structure des colonnes.")
    texte = _decoder(contenu)
    premiere = next((l for l in texte.splitlines() if l.strip()), "")
    separateur = max(";,\t", key=premiere.count)  # seul le séparateur est deviné ; guillemets à la norme CSV
    lignes = list(csv.reader(io.StringIO(texte), delimiter=separateur))
    feuilles = {f["code"]: f for f in structure["feuilles"]}
    connus: dict[str, list[tuple[str, str]]] = {}
    for f in structure["feuilles"]:
        for c in f["colonnes"]:
            connus.setdefault(cle_titre(c["titre"]), []).append((f["code"], c["cle"]))
    # ligne d'en-têtes : la première qui contient au moins trois titres connus
    i_entete = next((i for i, l in enumerate(lignes[:15]) if sum(cle_titre(x) in connus for x in l) >= 3), None)
    if i_entete is None:
        raise ErreurFichier("Aucune ligne d'en-têtes reconnue : la première ligne du CSV doit reprendre les titres "
                            "des colonnes du tableau (ex. « Référence AO/CS », « Objet »).")
    entete = lignes[i_entete]
    i_feuille = next((i for i, x in enumerate(entete) if cle_titre(x) in ("feuille", "ورقة")), None)
    i_ligne = next((i for i, x in enumerate(entete) if cle_titre(x) in ("ligne", "lignexcel", "سطر")), None)
    grilles: dict[str, Grille] = {k: {} for k in feuilles}
    for donnees in lignes[i_entete + 1:]:
        if not any(x.strip() for x in donnees):
            continue
        fc = (donnees[i_feuille].strip().lower() if i_feuille is not None and i_feuille < len(donnees) else "") \
            or next(iter(feuilles))
        if fc not in feuilles:
            raise ErreurFichier(f"Feuille « {fc} » inconnue (valeurs possibles : {', '.join(feuilles)}).")
        rencontre: dict[str, int] = {}
        ligne: dict[str, Any] = {}
        for i, titre in enumerate(entete):
            k = cle_titre(titre)
            cibles = [c for f_, c in connus.get(k, []) if f_ == fc]
            if not cibles or i >= len(donnees):
                continue
            n = rencontre.get(k, 0)
            rencontre[k] = n + 1
            v = donnees[i].strip()
            if v and n < len(cibles):
                ligne[cibles[n]] = int(v) if re.fullmatch(r"-?\d{1,9}", v) else v
        if not ligne:
            continue
        g = grilles[fc]
        num = None
        if i_ligne is not None and i_ligne < len(donnees) and donnees[i_ligne].strip().isdigit():
            num = int(donnees[i_ligne])
        if num is None or num in g:
            num = max(g, default=feuilles[fc]["debut"] - 1) + 1
        g[num] = ligne
    if not any(grilles.values()):
        raise ErreurFichier("Le CSV ne contient aucune ligne de données.")
    return grilles


# --------------------------------------------------------------------------- écriture
_BLEU, _BLEU_CLAIR = "17598B", "E6E8F0"


def ecrire_xlsx(structure: dict, grilles: dict[str, Grille]) -> bytes:
    """Classeur à la structure du tableau de l'AFI : titre, ligne des groupes (fusionnés), ligne des titres, données."""
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for f in structure["feuilles"]:
        ws = wb.create_sheet(f["nom"][:31])
        ws.sheet_view.rightToLeft = True
        lg, lt, debut = f["ligne_groupes"], f["ligne_titres"], f["debut"]
        if f.get("titre"):
            ws.cell(2, column_index_from_string(f["colonnes"][0]["cle"]), f["titre"]).font = Font(bold=True, size=13)
        entete = Font(bold=True, color="FFFFFF")
        fond, fond_g = PatternFill("solid", fgColor=_BLEU), PatternFill("solid", fgColor=_BLEU_CLAIR)
        centre = Alignment(horizontal="center", vertical="center", wrap_text=True)
        # groupes : une cellule fusionnée par suite de colonnes du même groupe
        groupes: list[tuple[str, int, int]] = []
        for c in f["colonnes"]:
            a, b = column_index_from_string(c["lettres"][0]), column_index_from_string(c["lettres"][-1])
            if c["groupe"] and groupes and groupes[-1][0] == c["groupe"] and groupes[-1][2] == a - 1:
                groupes[-1] = (c["groupe"], groupes[-1][1], b)
            elif c["groupe"]:
                groupes.append((c["groupe"], a, b))
            cell = ws.cell(lt, a, c["titre"])
            cell.font, cell.fill, cell.alignment = entete, fond, centre
            if b > a:
                ws.merge_cells(start_row=lt, start_column=a, end_row=lt, end_column=b)
            if not c["groupe"]:
                ws.merge_cells(start_row=lg, start_column=a, end_row=lt, end_column=b)
                ws.cell(lg, a, c["titre"]).font, ws.cell(lg, a).fill = entete, fond
                ws.cell(lg, a).alignment = centre
            ws.column_dimensions[get_column_letter(a)].width = 34 if cle_titre(c["titre"]) in (
                cle_titre("Objet"), cle_titre("الموضوع")) else 16
        for nom, a, b in groupes:
            cell = ws.cell(lg, a, nom)
            cell.font, cell.fill, cell.alignment = Font(bold=True, color=_BLEU), fond_g, centre
            if b > a:
                ws.merge_cells(start_row=lg, start_column=a, end_row=lg, end_column=b)
        ws.row_dimensions[lt].height = 48
        for r, ligne in sorted(grilles.get(f["code"], {}).items()):
            r = max(r, debut)
            for lettre, v in ligne.items():
                d = en_date(v)
                cell = ws.cell(r, column_index_from_string(lettre), d or v)
                if d:
                    cell.number_format = "dd/mm/yyyy hh:mm" if (d.hour or d.minute) else "dd/mm/yyyy"
                cell.alignment = Alignment(vertical="top", wrap_text=True)
        ws.freeze_panes = ws.cell(debut, 4 if f["code"] == "suivi" else 3)
    sortie = io.BytesIO()
    wb.save(sortie)
    return sortie.getvalue()


def ecrire_csv(structure: dict, grilles: dict[str, Grille]) -> bytes:
    """CSV UTF-8 (point-virgule, lisible par Excel en français) : une colonne par titre du tableau."""
    sortie = io.StringIO()
    w = csv.writer(sortie, delimiter=";")
    if len(structure["feuilles"]) > 1:  # plan : colonnes de la première feuille, puis celles propres à la seconde
        vus, cols = set(), []
        for f in structure["feuilles"]:
            for c in f["colonnes"]:
                k = cle_titre(c["titre"])
                if k not in vus:
                    vus.add(k)
                    cols.append(c["titre"])
        w.writerow(["Feuille", "Ligne"] + cols)
        for f in structure["feuilles"]:
            par_titre = {}
            for c in f["colonnes"]:
                par_titre.setdefault(cle_titre(c["titre"]), c)
            for r, ligne in sorted(grilles.get(f["code"], {}).items()):
                w.writerow([f["code"], r] + [_valeur_colonne(ligne, par_titre.get(cle_titre(t))) for t in cols])
    else:
        f = structure["feuilles"][0]
        w.writerow(["Ligne"] + [c["titre"] for c in f["colonnes"]])
        for r, ligne in sorted(grilles.get(f["code"], {}).items()):
            w.writerow([r] + [_valeur_colonne(ligne, c) for c in f["colonnes"]])
    return ("﻿" + sortie.getvalue()).encode("utf-8")


def _valeur_colonne(ligne: dict, col: dict | None) -> Any:
    if not col:
        return ""
    vs = [ligne.get(l) for l in col["lettres"] if ligne.get(l) not in (None, "")]
    return "" if not vs else vs[0] if len(vs) == 1 else " | ".join(str(v) for v in vs)
