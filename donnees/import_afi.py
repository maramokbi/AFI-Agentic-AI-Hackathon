"""Importe le dump MariaDB `afi.sql` (phpMyAdmin) dans le schéma PostgreSQL `afi`.

Pas besoin de MariaDB : le dump est lu et converti en Python.
Le schéma `afi` est une copie brute, recréée à chaque import. Les données propres
pour l'agent sont dans le schéma `dalila` (voir sql/02_dalila_remplir.sql).

    python -m donnees.import_afi                  # chemin de config.yaml
    python -m donnees.import_afi chemin/afi.sql
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

from donnees.reglages import chemin, connexion

ECHAPPEMENTS = {"0": "\0", "'": "'", '"': '"', "b": "\b", "n": "\n", "r": "\r",
                "t": "\t", "Z": "\x1a", "\\": "\\", "%": "\\%", "_": "\\_"}
DATES_VIDES = {"0000-00-00", "0000-00-00 00:00:00"}


@dataclass
class Table:
    nom: str
    colonnes: list[tuple[str, str]] = field(default_factory=list)  # (nom, type pg)
    cle: list[str] = field(default_factory=list)
    lignes: list[list[str | None]] = field(default_factory=list)


def type_pg(type_mysql: str) -> str:
    t = type_mysql.lower()
    non_signe = "unsigned" in t
    base = re.match(r"[a-z]+", t).group(0)
    taille = re.search(r"\(([^)]*)\)", t)
    if base == "tinyint":
        return "smallint"
    if base in ("smallint", "mediumint"):
        return "integer"
    if base == "int":
        return "bigint" if non_signe else "integer"
    if base == "bigint":
        return "numeric(20)" if non_signe else "bigint"
    if base in ("varchar", "char"):
        return f"varchar({taille.group(1)})" if taille else "text"
    if base in ("text", "mediumtext", "longtext", "tinytext", "enum", "set", "json"):
        return "text"
    if base == "decimal":
        return f"numeric({taille.group(1)})" if taille else "numeric"
    if base in ("float", "double"):
        return "double precision"
    if base in ("datetime", "timestamp"):
        return "timestamp"
    if base == "date":
        return "date"
    if base in ("blob", "longblob", "mediumblob"):
        return "bytea"
    return "text"


def lire_valeurs(texte: str, debut: int) -> tuple[list[list[str | None]], int]:
    """Lit `(v1, v2), (v1, v2);` à partir de `debut`. Renvoie les lignes et la fin."""
    lignes: list[list[str | None]] = []
    i, n = debut, len(texte)
    while i < n:
        c = texte[i]
        if c == ";":
            return lignes, i + 1
        if c != "(":
            i += 1
            continue
        i += 1
        ligne: list[str | None] = []
        while True:
            while texte[i] in " \n\r\t":
                i += 1
            if texte[i] == "'":
                i += 1
                morceaux = []
                while True:
                    c = texte[i]
                    if c == "\\":
                        morceaux.append(ECHAPPEMENTS.get(texte[i + 1], texte[i + 1]))
                        i += 2
                    elif c == "'":
                        if texte[i + 1] == "'":
                            morceaux.append("'")
                            i += 2
                        else:
                            i += 1
                            break
                    else:
                        j = i
                        while texte[j] not in "\\'":
                            j += 1
                        morceaux.append(texte[i:j])
                        i = j
                valeur = "".join(morceaux)
                ligne.append(None if valeur in DATES_VIDES else valeur)
            else:
                j = i
                while texte[j] not in ",)":
                    j += 1
                brut = texte[i:j].strip()
                ligne.append(None if brut.upper() == "NULL" else brut)
                i = j
            while texte[i] in " \n\r\t":
                i += 1
            if texte[i] == ",":
                i += 1
                continue
            if texte[i] == ")":
                i += 1
                break
        lignes.append(ligne)
    return lignes, i


def lire_dump(texte: str) -> dict[str, Table]:
    tables: dict[str, Table] = {}
    for m in re.finditer(r"CREATE TABLE `(\w+)` \((.*?)\n\)[^;]*;", texte, re.S):
        table = Table(m.group(1))
        for ligne in m.group(2).splitlines():
            col = re.match(r"\s*`(\w+)`\s+([a-zA-Z]+(?:\([^)]*\))?(?:\s+UNSIGNED)?)", ligne)
            if col:
                table.colonnes.append((col.group(1).lower(), type_pg(col.group(2))))
        tables[table.nom] = table

    for m in re.finditer(r"ALTER TABLE `(\w+)`\s+ADD PRIMARY KEY \(([^)]*)\)", texte):
        if m.group(1) in tables:
            tables[m.group(1)].cle = [c.strip(" `").lower() for c in m.group(2).split(",")]

    for m in re.finditer(r"INSERT INTO `(\w+)` \(([^)]*)\) VALUES", texte):
        table = tables[m.group(1)]
        colonnes = [c.strip(" `").lower() for c in m.group(2).split(",")]
        lignes, _ = lire_valeurs(texte, m.end())
        ordre = [c for c, _ in table.colonnes]
        if colonnes != ordre:
            index = [colonnes.index(c) if c in colonnes else None for c in ordre]
            lignes = [[l[k] if k is not None else None for k in index] for l in lignes]
        table.lignes.extend(lignes)
    return tables


def importer(dump: Path) -> dict[str, int]:
    tables = lire_dump(dump.read_text(encoding="utf8"))
    comptes = {}
    with connexion() as conn, conn.cursor() as cur:
        cur.execute("DROP SCHEMA IF EXISTS afi CASCADE; CREATE SCHEMA afi;")
        for t in tables.values():
            cols = ", ".join(f'"{c}" {ty}' for c, ty in t.colonnes)
            cle = f', PRIMARY KEY ({", ".join(t.cle)})' if t.cle else ""
            cur.execute(f'CREATE TABLE afi."{t.nom}" ({cols}{cle})')
            noms = ", ".join(f'"{c}"' for c, _ in t.colonnes)
            with cur.copy(f'COPY afi."{t.nom}" ({noms}) FROM STDIN') as copie:
                for ligne in t.lignes:
                    copie.write_row(ligne)
            comptes[t.nom] = len(t.lignes)
    return comptes


if __name__ == "__main__":
    fichier = Path(sys.argv[1]) if len(sys.argv) > 1 else chemin("dump_sql")
    for nom, n in importer(fichier).items():
        print(f"afi.{nom:<24} {n:>6} lignes")
