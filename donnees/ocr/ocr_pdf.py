"""OCR des PDF, page par page, avec reprise automatique.

Chaque page produit :
  donnees/sortie_ocr/pages/<empreinte>/<n>.png   image de la page (affichée dans l'admin)
  donnees/sortie_ocr/json/<empreinte>/<n>.json   résultat OCR (portable d'un PC à l'autre)
où <empreinte> = 16 premiers caractères du sha256 du PDF (identique sur tous les PC).

Commandes :
  # 1. Test sur 10 pages variées, compare les moteurs, écrit mesures/ocr_benchmark.md
  python -m donnees.ocr.ocr_pdf benchmark --pages 10

  # 2a. PC avec la base : OCR de tous les documents pas encore faits
  python -m donnees.ocr.ocr_pdf base --tous
  python -m donnees.ocr.ocr_pdf base --doc 12 --forcer         # refaire un document
  python -m donnees.ocr.ocr_pdf base --a-refaire               # pages demandées depuis l'admin

  # 2b. PC GPU sans la base : OCR d'un dossier, puis copier donnees/sortie_ocr/ sur le PC de la base
  python -m donnees.ocr.ocr_pdf dossier donnees/pdf
  python -m donnees.ocr.ocr_pdf charger                        # sur le PC de la base

Une page déjà faite n'est jamais refaite, sauf avec --forcer : on peut arrêter et relancer.
"""
from __future__ import annotations

import argparse
import json
import random
import statistics
import sys
import time
from pathlib import Path

from donnees.documents import empreinte_fichier
from donnees.reglages import RACINE, chemin, config

FAITES = ("fait", "a_verifier", "corrige")


def dossier_ocr() -> Path:
    return chemin("ocr")


def cle(sha256: str) -> str:
    return sha256[:16]


def fichier_json(sha256: str, numero: int) -> Path:
    return dossier_ocr() / "json" / cle(sha256) / f"{numero}.json"


def rendre_page(pdf: Path, numero: int, sha256: str, dpi: int) -> Path:
    import pymupdf as fitz

    image = dossier_ocr() / "pages" / cle(sha256) / f"{numero}.png"
    if not image.exists():
        image.parent.mkdir(parents=True, exist_ok=True)
        with fitz.open(pdf) as doc:
            # niveaux de gris : même qualité OCR, fichiers 3x plus légers
            doc[numero - 1].get_pixmap(dpi=dpi, colorspace=fitz.csGRAY).save(image)
    return image


def ocr_page(pdf: Path, numero: int, sha256: str, langues: str, moteur: str | None = None,
             forcer: bool = False) -> dict:
    """OCR d'une page avec cache JSON. Renvoie le résultat (voir moteur.lire_page)."""
    from donnees.ocr.moteur import lire_page

    reglage = config()["ocr"]
    moteur = moteur or reglage["moteur"]
    sortie = fichier_json(sha256, numero)
    if sortie.exists() and not forcer:
        resultat = json.loads(sortie.read_text(encoding="utf8"))
        if (resultat.get("moteur") == moteur and resultat.get("langues") == langues
                and not resultat.get("erreur")):
            return resultat
    image = rendre_page(pdf, numero, sha256, reglage["dpi"])
    try:
        resultat = lire_page(str(image), langues, moteur, reglage["appareil"])
        resultat["erreur"] = None
    except Exception as exc:  # une page ratée ne bloque pas les autres
        resultat = {"texte": "", "confiance": 0.0, "langue": None, "moteur": moteur,
                    "duree_s": 0, "erreur": f"{type(exc).__name__}: {exc}"}
    resultat.update(page=numero, sha256=sha256, langues=langues,
                    image=image.relative_to(dossier_ocr()).as_posix())
    sortie.parent.mkdir(parents=True, exist_ok=True)
    sortie.write_text(json.dumps(resultat, ensure_ascii=False, indent=1), encoding="utf8")
    return resultat


def statut_page(resultat: dict) -> str:
    if resultat.get("erreur"):
        return "erreur"
    seuil = config()["ocr"]["seuil_confiance"]
    return "fait" if resultat["confiance"] >= seuil and len(resultat["texte"]) > 20 else "a_verifier"


def enregistrer_page(cur, document_id: int, resultat: dict) -> None:
    cur.execute(
        """INSERT INTO dalila.pages (document_id, numero, image, texte_ocr, confiance, langue, moteur,
                                     statut, erreur, maj)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, now())
           ON CONFLICT (document_id, numero) DO UPDATE SET
             image = excluded.image, texte_ocr = excluded.texte_ocr, confiance = excluded.confiance,
             langue = excluded.langue, moteur = excluded.moteur, erreur = excluded.erreur, maj = now(),
             -- une page corrigée à la main reste « corrigé »
             statut = CASE WHEN dalila.pages.statut = 'corrige' THEN 'corrige' ELSE excluded.statut END""",
        (document_id, resultat["page"], resultat["image"], resultat["texte"], resultat["confiance"],
         resultat["langue"], resultat["moteur"], statut_page(resultat), resultat.get("erreur")),
    )


def maj_statut_document(cur, document_id: int) -> str:
    cur.execute(
        """SELECT d.nb_pages,
                  count(p.id) FILTER (WHERE p.statut IN ('fait', 'corrige')),
                  count(p.id) FILTER (WHERE p.statut IN ('a_verifier', 'erreur'))
           FROM dalila.documents d LEFT JOIN dalila.pages p ON p.document_id = d.id
           WHERE d.id = %s GROUP BY d.nb_pages""", (document_id,))
    nb_pages, ok, douteuses = cur.fetchone()
    statut = "ocr" if ok + douteuses < (nb_pages or 0) else ("a_verifier" if douteuses else "pret")
    cur.execute("UPDATE dalila.documents SET statut = %s, maj = now() WHERE id = %s", (statut, document_id))
    return statut


def traiter_document(conn, document_id: int, pages: list[int] | None = None, forcer: bool = False,
                     journal=print) -> str:
    with conn.cursor() as cur:
        cur.execute("SELECT fichier, sha256, nb_pages, langues_ocr FROM dalila.documents WHERE id = %s",
                    (document_id,))
        fichier, sha, nb_pages, langues = cur.fetchone()
        cur.execute("SELECT numero FROM dalila.pages WHERE document_id = %s AND statut = ANY(%s)",
                    (document_id, list(FAITES)))
        deja = {n for (n,) in cur.fetchall()}
    pdf = chemin("pdf") / fichier
    numeros = pages or list(range(1, nb_pages + 1))
    for n in numeros:
        if n in deja and not forcer:
            continue
        resultat = ocr_page(pdf, n, sha, langues, forcer=forcer)
        with conn.cursor() as cur:
            enregistrer_page(cur, document_id, resultat)
        conn.commit()  # commit par page : reprise possible à tout moment
        journal(f"  doc {document_id} page {n}/{nb_pages}  confiance {resultat['confiance']:.2f}  "
                f"{resultat['duree_s']}s {resultat.get('erreur') or ''}")
    with conn.cursor() as cur:
        statut = maj_statut_document(cur, document_id)
        cur.execute("INSERT INTO dalila.journal (table_nom, ligne_id, action, apres) VALUES "
                    "('documents', %s, 'ocr', jsonb_build_object('statut', %s::text))",
                    (str(document_id), statut))
    conn.commit()
    return statut


# ---------------------------------------------------------------- commandes
def cmd_base(args) -> None:
    from donnees.documents import inventaire
    from donnees.reglages import connexion

    inventaire()
    with connexion() as conn:
        with conn.cursor() as cur:
            if args.doc:
                cur.execute("SELECT id, %s::int[] FROM dalila.documents WHERE id = ANY(%s)",
                            (args.pages or None, args.doc))
            elif args.a_refaire:
                cur.execute("SELECT document_id, array_agg(numero) FROM dalila.pages "
                            "WHERE statut = 'a_faire' GROUP BY 1")
            else:
                cur.execute("SELECT id, NULL FROM dalila.documents WHERE actif AND statut IN "
                            "('nouveau', 'ocr', 'erreur') ORDER BY nb_pages")
            travail = cur.fetchall()
        for doc_id, pages in travail:
            print(f"Document {doc_id}")
            statut = traiter_document(conn, doc_id, pages, forcer=args.forcer or bool(pages))
            print(f"  -> {statut}")


def cmd_dossier(args) -> None:
    langues = args.langues or config()["ocr"]["langues_defaut"]
    import pymupdf as fitz

    for pdf in sorted(Path(args.chemin).rglob("*.pdf")):
        sha = empreinte_fichier(pdf)
        with fitz.open(pdf) as doc:
            total = doc.page_count
        print(f"{pdf.name} ({total} pages)")
        for n in range(1, total + 1):
            r = ocr_page(pdf, n, sha, langues, forcer=args.forcer)
            print(f"  page {n}/{total}  confiance {r['confiance']:.2f}  {r['duree_s']}s {r.get('erreur') or ''}")


def cmd_charger(args) -> None:
    """Charge dans la base les JSON produits sur un autre PC."""
    from donnees.documents import inventaire
    from donnees.reglages import connexion

    inventaire()
    with connexion() as conn, conn.cursor() as cur:
        cur.execute("SELECT id, sha256 FROM dalila.documents WHERE sha256 IS NOT NULL")
        par_cle = {cle(sha): doc_id for doc_id, sha in cur.fetchall()}
        charges = set()
        for f in sorted((dossier_ocr() / "json").glob("*/*.json")):
            doc_id = par_cle.get(f.parent.name)
            if doc_id is None:
                continue
            enregistrer_page(cur, doc_id, json.loads(f.read_text(encoding="utf8")))
            charges.add(doc_id)
        for doc_id in charges:
            print(f"document {doc_id} -> {maj_statut_document(cur, doc_id)}")


def cmd_benchmark(args) -> None:
    """Test rapide : N pages réparties sur les PDF, chaque moteur, rapport Markdown."""
    import pymupdf as fitz

    pdfs = sorted(chemin("pdf").rglob("*.pdf"))
    if not pdfs:
        sys.exit(f"Aucun PDF dans {chemin('pdf')}")
    hasard = random.Random(42)
    choix = []
    for i in range(args.pages):
        pdf = pdfs[i % len(pdfs)]
        with fitz.open(pdf) as doc:
            choix.append((pdf, hasard.randint(1, doc.page_count)))
    moteurs = args.moteurs.split(",")
    sortie = RACINE / "mesures" / "ocr_benchmark"
    lignes = ["# Test OCR", "", f"{len(choix)} pages, langues `{args.langues}`, "
              f"appareil `{config()['ocr']['appareil']}`.", "",
              "| Moteur | s / page | Confiance moyenne | Pages < seuil | Estimation 870 pages |",
              "|---|---|---|---|---|"]
    for moteur in moteurs:
        durees, confiances, douteuses = [], [], 0
        for pdf, n in choix:
            sha = empreinte_fichier(pdf)
            t0 = time.perf_counter()
            r = ocr_page(pdf, n, sha, args.langues, moteur=moteur, forcer=True)
            durees.append(time.perf_counter() - t0)
            confiances.append(r["confiance"])
            douteuses += statut_page(r) != "fait"
            f = sortie / moteur / f"{pdf.stem}_p{n}.md"
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(f"<!-- {pdf.name} page {n} confiance {r['confiance']} -->\n\n{r['texte']}\n"
                         f"{r.get('erreur') or ''}", encoding="utf8")
            print(f"{moteur:<17} {pdf.name} p{n}: {r['duree_s']}s, confiance {r['confiance']:.2f}")
        moy = statistics.mean(durees)
        lignes.append(f"| {moteur} | {moy:.1f} | {statistics.mean(confiances):.3f} | {douteuses}/{len(choix)} "
                      f"| {moy * 870 / 3600:.1f} h |")
    lignes += ["", f"Textes produits : `mesures/ocr_benchmark/<moteur>/`. Les comparer à l'image de la page "
               "(surtout les tableaux et l'arabe) avant de choisir le moteur dans config.yaml."]
    rapport = RACINE / "mesures" / "ocr_benchmark.md"
    rapport.write_text("\n".join(lignes) + "\n", encoding="utf8")
    print(f"\nRapport : {rapport}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sous = p.add_subparsers(dest="commande", required=True)
    b = sous.add_parser("base", help="OCR des documents enregistrés dans la base")
    b.add_argument("--tous", action="store_true")
    b.add_argument("--doc", type=int, nargs="*")
    b.add_argument("--pages", type=int, nargs="*", help="avec --doc : seulement ces pages")
    b.add_argument("--a-refaire", action="store_true")
    b.add_argument("--forcer", action="store_true")
    d = sous.add_parser("dossier", help="OCR d'un dossier de PDF, sans base (PC GPU)")
    d.add_argument("chemin")
    d.add_argument("--langues")
    d.add_argument("--forcer", action="store_true")
    sous.add_parser("charger", help="Charge les JSON d'un autre PC dans la base")
    t = sous.add_parser("benchmark", help="Test des moteurs sur quelques pages")
    t.add_argument("--pages", type=int, default=10)
    t.add_argument("--langues", default="fr+ar")
    t.add_argument("--moteurs", default="paddle-structure,paddle-ocr")
    args = p.parse_args()
    {"base": cmd_base, "dossier": cmd_dossier, "charger": cmd_charger, "benchmark": cmd_benchmark}[args.commande](args)


if __name__ == "__main__":
    main()
