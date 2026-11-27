"""S5 - Translitteration prudente de l'arabizi tunisien vers l'ecriture arabe.

Principes :
- Les formes exactes du dictionnaire CSV sont prioritaires.
- Les expressions de plusieurs mots sont remplacees avant le traitement mot a mot.
- Les mots latins ordinaires (terrain, Sfax, projet), les nombres et les unites
  sont conserves.
- Quelques formes tres courantes et ambigues (f, men, etc.) sont gerees ici
  pour que la translitteration fonctionne meme si elles manquent du CSV.

Format attendu du CSV : forme,arabe,type
Le type peut notamment etre "lieu", "expression" ou "mot".
"""

import csv
import re
from pathlib import Path

CHIFFRES = {
    "2": "ء",
    "3": "ع",
    "5": "خ",
    "6": "ط",
    "7": "ح",
    "8": "غ",
    "9": "ق",
}

# Les groupes doivent etre testes avant les lettres individuelles.
GROUPES = (
    ("ch", "ش"),
    ("kh", "خ"),
    ("gh", "غ"),
    ("dh", "ذ"),
    ("th", "ث"),
    ("ou", "و"),
)

LETTRES = {
    "b": "ب", "t": "ت", "j": "ج", "d": "د", "r": "ر",
    "z": "ز", "s": "س", "f": "ف", "k": "ك", "l": "ل",
    "m": "م", "n": "ن", "h": "ه", "w": "و", "y": "ي",
    "g": "ڨ", "q": "ق",
}

VOYELLES = "aeiou"

# Correspondances frequentes utiles a la translitteration.
# Le CSV reste la source principale et peut completer ces formes.
FORMES_COURANTES = {
    "f": "ف",
    "fi": "في",
    "men": "من",
    "mel": "من ال",
    "mina": "ميناء",
    "9rib": "قريب",
    "wtha2e9": "وثائق",
    "matlouba": "مطلوبة",
    "ardh": "أرض",
}

EXPRESSIONS_COURANTES = {
    "3in drahem": "عين دراهم",
    "3in draham": "عين دراهم",
}

TOKEN_RE = re.compile(r"[A-Za-z0-9]+(?:['’-][A-Za-z0-9]+)*")


def charger_dictionnaire(chemin=None):
    """Charge le CSV et renvoie trois dictionnaires : mots, lieux, expressions."""
    if chemin is None:
        chemin = Path(__file__).with_name("dictionnaire_arabizi.csv")
    else:
        chemin = Path(chemin)

    mots = {}
    lieux = {}
    expressions = {}

    if not chemin.exists():
        return mots, lieux, expressions

    with chemin.open(encoding="utf-8-sig", newline="") as fichier:
        lecteur = csv.DictReader(fichier)
        colonnes = set(lecteur.fieldnames or [])
        requises = {"forme", "arabe", "type"}
        if not requises.issubset(colonnes):
            raise ValueError(
                "CSV invalide : les colonnes forme,arabe,type sont requises."
            )

        for ligne in lecteur:
            forme = (ligne.get("forme") or "").strip().lower()
            arabe = (ligne.get("arabe") or "").strip()
            type_forme = (ligne.get("type") or "mot").strip().lower()

            if not forme or not arabe:
                continue

            if " " in forme or type_forme == "expression":
                expressions[forme] = arabe
            elif type_forme == "lieu":
                lieux[forme] = arabe
            else:
                mots[forme] = arabe

    return mots, lieux, expressions


MOTS, LIEUX, EXPRESSIONS = charger_dictionnaire()
LIEUX["sfa9s"] = "صفاقس"

# Les formes courantes sont des valeurs de secours : le CSV peut les remplacer.
MOTS = {**FORMES_COURANTES, **MOTS}
EXPRESSIONS = {**EXPRESSIONS_COURANTES, **EXPRESSIONS}


def est_nombre_ou_unite(mot):
    """Indique si le token est un nombre ou une unite de surface/distance."""
    m = mot.lower()
    if re.fullmatch(r"\d+(?:[.,]\d+)?", m):
        return True
    return bool(re.fullmatch(r"(?:km|m)(?:²|2|3)?", m))


def est_arabizi(mot):
    """Reconnaît un mot arabizi sans convertir les mots latins ordinaires."""
    m = mot.lower()

    if m in MOTS or m in LIEUX:
        return True
    if est_nombre_ou_unite(m):
        return False

    return any(chiffre in m for chiffre in CHIFFRES) and any(
        caractere.isalpha() for caractere in m
    )


def convertir_mot(mot):
    """Convertit un token isolé ; conserve les mots inconnus non-arabizi."""
    m = mot.lower()

    if m in MOTS:
        return MOTS[m]
    if m in LIEUX:
        return LIEUX[m]
    if est_nombre_ou_unite(m):
        return mot
    if not est_arabizi(m):
        return mot

    resultat = []
    i = 0

    while i < len(m):
        groupe_trouve = None
        for groupe, arabe in GROUPES:
            if m.startswith(groupe, i):
                groupe_trouve = (groupe, arabe)
                break

        if groupe_trouve:
            groupe, arabe = groupe_trouve
            resultat.append(arabe)
            i += len(groupe)
            continue

        caractere = m[i]

        if caractere in CHIFFRES:
            resultat.append(CHIFFRES[caractere])
        elif caractere in LETTRES:
            resultat.append(LETTRES[caractere])
        elif caractere in VOYELLES:
            # Approximation uniquement pour les mots absents du dictionnaire.
            if i == 0:
                resultat.append("ا")
            elif i == len(m) - 1 and caractere == "a":
                resultat.append("ة")
            elif i == len(m) - 1 and caractere == "i":
                resultat.append("ي")
        else:
            resultat.append(caractere)

        i += 1

    return "".join(resultat)


def remplacer_expressions(texte):
    """Remplace les expressions connues avant de découper le texte en tokens."""
    dictionnaire = {**MOTS, **LIEUX, **EXPRESSIONS}
    expressions = [forme for forme in dictionnaire if " " in forme.strip()]

    if not expressions:
        return texte

    # Plus longue expression d'abord pour éviter les correspondances partielles.
    expressions.sort(key=len, reverse=True)
    motif = re.compile(
        r"(?<![A-Za-z0-9])("
        + "|".join(re.escape(forme) for forme in expressions)
        + r")(?![A-Za-z0-9])",
        re.IGNORECASE,
    )

    return motif.sub(
        lambda match: dictionnaire[match.group(0).lower()],
        texte,
    )


def _convertir_segment(texte):
    """Convertit les tokens d'un segment en conservant espaces et ponctuation."""
    morceaux = re.findall(r"[A-Za-z0-9]+(?:['’-][A-Za-z0-9]+)*|[^A-Za-z0-9]+", texte)
    return "".join(
        convertir_mot(morceau) if re.fullmatch(
            r"[A-Za-z0-9]+(?:['’-][A-Za-z0-9]+)*", morceau
        ) else morceau
        for morceau in morceaux
    )


def arabizi_vers_arabe(texte):
    """Translittère l'arabizi vers l'alphabet arabe sans traduire le français."""
    if not isinstance(texte, str):
        raise TypeError("texte doit être une chaîne de caractères")

    texte = remplacer_expressions(texte)
    return _convertir_segment(texte)


# Alias pratique si un autre module utilise ce nom.
convertir_texte = arabizi_vers_arabe
