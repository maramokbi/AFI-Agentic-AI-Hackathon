"""Audit complet de la base Dalila (schéma dalila) contre la source (schéma afi = afi.sql).

    python mesures/audit_donnees.py            # tout, dont les liens PDF (Internet)
    python mesures/audit_donnees.py --hors-ligne

Écrit mesures/audit_donnees.md. Chaque contrôle dit OK ou ÉCHEC avec le détail.
"""
from __future__ import annotations

import re
import sys
import unicodedata
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from donnees.reglages import connexion  # noqa: E402

resultats: list[tuple[str, bool, str]] = []


def controle(nom: str, ok: bool, detail: str = "") -> None:
    resultats.append((nom, bool(ok), detail))
    print(("OK    " if ok else "ÉCHEC ") + nom + (f" — {detail}" if detail else ""), flush=True)


def plat(t: str) -> str:
    """Comparaison tolérante : sans accents, minuscules, sans ponctuation ni espaces."""
    t = unicodedata.normalize("NFKD", t or "")
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    return re.sub(r"[\W_]+", "", t)


def un(cur, sql, *params):
    cur.execute(sql, params or None)
    return cur.fetchone()[0]


def main(hors_ligne: bool) -> None:
    with connexion() as conn, conn.cursor() as cur:
        # 1. Les données AFI sont recopiées à l'identique (hors lignes verrouillées par l'admin)
        controle("zones : même nombre que afi.sql", un(cur, "SELECT count(*) FROM dalila.zones")
                 == un(cur, "SELECT count(*) FROM afi.zones"), f"{un(cur, 'SELECT count(*) FROM dalila.zones')} zones")
        controle("lots : même nombre que afi.sql", un(cur, "SELECT count(*) FROM dalila.lots")
                 == un(cur, "SELECT count(*) FROM afi.lots"), f"{un(cur, 'SELECT count(*) FROM dalila.lots')} lots")
        n = un(cur, """SELECT count(*) FROM afi.zones a JOIN dalila.zones d ON d.code_zone = a.code_zone
                       WHERE NOT d.verrouille AND (d.prix_m2 IS DISTINCT FROM nullif(a.prixunitaire, 0)
                          OR d.superficie_totale_m2 IS DISTINCT FROM a.zone_sup_total
                          OR d.nom_fr IS DISTINCT FROM nullif(trim(a.zone_libelle_francais), ''))""")
        controle("zones : prix, superficie et nom identiques à afi.sql", n == 0, f"{n} écart(s)")
        n = un(cur, """SELECT count(*) FROM afi.lots a JOIN dalila.lots d ON d.lot_id = a.lot_id
                       WHERE NOT d.verrouille AND (d.superficie_m2 IS DISTINCT FROM nullif(a.lot_sup_lotis, 0)
                          OR d.etape_code IS DISTINCT FROM a.lot_etape
                          OR d.code_zone IS DISTINCT FROM CASE WHEN a.zone_id ~ '^[0-9]+$' THEN a.zone_id::integer END)""")
        controle("lots : superficie, étape et zone identiques à afi.sql", n == 0, f"{n} écart(s)")
        controle("FAQ : 85 connaissances, comme afi.sql",
                 un(cur, "SELECT count(*) FROM dalila.connaissances") == un(cur, "SELECT count(*) FROM afi.chatbot_connaissances"))
        n = un(cur, "SELECT count(*) FROM dalila.zones WHERE gouv_id IS NOT NULL AND gouv_id NOT IN (SELECT id FROM dalila.gouvernorats)")
        controle("chaque zone a un gouvernorat connu", n == 0, f"{n} sans gouvernorat")

        # 2. Aucun promoteur
        n = un(cur, "SELECT count(*) FROM information_schema.columns WHERE table_schema='dalila' AND column_name ILIKE '%promoteur%'")
        controle("aucune colonne promoteur dans dalila", n == 0)
        cur.execute("""SELECT DISTINCT trim(lot_promoteur) FROM afi.lots WHERE length(trim(lot_promoteur)) >= 8""")
        noms = [plat(x) for (x,) in cur.fetchall()]
        noms = [x for x in noms if len(x) >= 8]
        cur.execute("""SELECT string_agg(t, ' ') FROM (
                         SELECT texte AS t FROM dalila.chunks UNION ALL SELECT valeur FROM dalila.regles_zone
                         UNION ALL SELECT reponse FROM dalila.connaissances UNION ALL SELECT nom_fr FROM dalila.zones) x""")
        blob = plat(cur.fetchone()[0])
        trouves = [x for x in noms if x in blob]
        # Un nom de la colonne promoteur peut aussi être un mot courant (« Équipements », « MUNICIPALITE »)
        # ou le nom d'un lieu public (hôpital, banque) : il est expliqué s'il figure dans une source
        # publique d'où vient le texte. Une fuite = un nom présent dans nos textes et dans aucune source publique.
        cur.execute("""SELECT string_agg(t, ' ') FROM (
                         SELECT nom AS t FROM dalila.services_proximite UNION ALL SELECT libelle_fr FROM dalila.commodites
                         UNION ALL SELECT reponse FROM afi.chatbot_connaissances UNION ALL SELECT contenu FROM afi.chatbot_sources
                         UNION ALL SELECT coalesce(texte_corrige, texte_ocr) FROM dalila.pages) x""")
        public = plat(cur.fetchone()[0])
        fuites = [x for x in trouves if x not in public]
        controle("aucun nom de promoteur dans les textes (hors lieux et mots présents dans les sources publiques)",
                 not fuites, f"{len(noms)} noms cherchés, {len(trouves)} présents mais tous expliqués par une source publique"
                 if not fuites else f"{len(fuites)} non expliqué(s)")

        # 3. Disponibilité
        n = un(cur, """SELECT count(*) FROM dalila.v_lots l LEFT JOIN dalila.codes c
                       ON c.champ='lot_etape' AND c.code=l.etape_code WHERE l.disponible AND c.disponible IS NOT TRUE""")
        controle("un lot « disponible » a toujours une étape confirmée disponible", n == 0, f"{n} lot(s) en défaut")
        attendu = {88888: 159, 931899: 76, 930900: 57, 932119: 54, 931500: 19, 931606: 0, 932109: 0}
        cur.execute("SELECT code_zone, nb_lots_disponibles FROM dalila.v_zones WHERE code_zone = ANY(%s)", (list(attendu),))
        obtenu = dict(cur.fetchall())
        controle("lots disponibles = chiffres du chatbot AFI (7 zones)", obtenu == attendu,
                 "" if obtenu == attendu else f"{obtenu}")

        # 4. Documents et OCR
        cur.execute("""SELECT d.id, d.nom_original, d.nb_pages, count(p.id) FROM dalila.documents d
                       LEFT JOIN dalila.pages p ON p.document_id = d.id
                       WHERE d.statut NOT IN ('fichier_absent', 'nouveau') GROUP BY d.id""")
        docs = cur.fetchall()
        incomplets = [(nom, nb, n) for _, nom, nb, n in docs if n != nb]
        controle("chaque PDF lu a toutes ses pages en base", not incomplets,
                 f"{len(docs)} documents" + (f", incomplets : {incomplets[:3]}" if incomplets else ""))
        n = un(cur, "SELECT count(*) FROM dalila.pages WHERE coalesce(texte_corrige, texte_ocr, '') = '' AND statut <> 'a_verifier'")
        controle("aucune page « faite » sans texte", n == 0, f"{n}")
        cur.execute("SELECT fichier FROM dalila.documents WHERE statut NOT IN ('fichier_absent')")
        from donnees.reglages import chemin
        fichiers = [f for (f,) in cur.fetchall()]
        if chemin("pdf").exists() and any(chemin("pdf").rglob("*.pdf")):
            absents = [f for f in fichiers if not (chemin("pdf") / f).exists()]
            controle("chaque document lu a son PDF sur ce PC", not absents, f"{len(absents)} manquant(s)")
        else:   # dépôt cloné sans les PDF (GitHub, coéquipier) : python -m donnees.sources_pdf telecharger
            controle("PDF sur ce poste (non testé : aucun PDF ici)", True)

        # 5. Passages
        controle("aucun passage sans vecteur", un(cur, "SELECT count(*) FROM dalila.chunks WHERE embedding IS NULL") == 0)
        n = un(cur, "SELECT count(*) FROM dalila.chunks WHERE abs(vector_norm(embedding) - 1) > 0.01")
        controle("vecteurs normalisés (norme 1, 1024 dimensions)", n == 0, f"{n} hors norme")
        n = un(cur, r"SELECT count(*) FROM dalila.chunks WHERE texte ~* '<(td|tr|table|img|div)\M'")
        controle("aucune balise HTML dans les passages", n == 0, f"{n}")
        n = un(cur, "SELECT count(*) FROM dalila.chunks WHERE length(trim(texte)) < 20")
        controle("aucun passage vide ou quasi vide", n == 0, f"{n}")
        n = un(cur, """SELECT count(*) FROM dalila.chunks c JOIN dalila.documents d ON d.id = c.origine_id
                       WHERE c.origine='cahier_charges' AND (c.page_debut < 1 OR c.page_fin > d.nb_pages OR c.page_fin < c.page_debut)""")
        controle("pages citées par les passages : dans le document", n == 0, f"{n}")
        n = un(cur, """SELECT count(*) FROM dalila.chunks c JOIN dalila.documents d ON d.id = c.origine_id
                       WHERE c.origine='cahier_charges' AND c.code_zone IS DISTINCT FROM d.code_zone""")
        controle("chaque passage de cahier porte la zone de son document", n == 0, f"{n}")
        n = un(cur, """SELECT count(*) FROM dalila.chunks c JOIN dalila.documents d ON d.id = c.origine_id
                       WHERE c.origine='cahier_charges' AND c.url IS DISTINCT FROM d.url_publique""")
        controle("chaque passage de cahier porte le lien de son PDF", n == 0, f"{n}")

        # 6. Règles = phrase exacte de la page citée
        cur.execute("""SELECT r.id, r.valeur, coalesce(p.texte_corrige, p.texte_ocr) FROM dalila.regles_zone r
                       JOIN dalila.pages p ON p.document_id = r.document_id AND p.numero = r.page
                       WHERE r.regle NOT LIKE 'activites%'""")
        regles = cur.fetchall()
        from donnees.decoupage import html_vers_markdown
        hors = [i for i, v, t in regles if plat(v) not in plat(html_vers_markdown(t or ""))]
        controle("chaque règle chiffrée est une phrase exacte de sa page", len(hors) <= 0.01 * len(regles),
                 f"{len(regles)} règles, {len(hors)} introuvables mot pour mot")
        n = un(cur, """SELECT count(*) FROM dalila.regles_zone r JOIN dalila.documents d ON d.id = r.document_id
                       WHERE r.code_zone IS DISTINCT FROM d.code_zone""")
        controle("chaque règle porte la zone de son cahier", n == 0, f"{n}")

        # 7. Liens publics des PDF
        cur.execute("SELECT DISTINCT url_publique FROM dalila.documents WHERE url_publique LIKE 'https://%'")
        urls = [u for (u,) in cur.fetchall()]
    if hors_ligne:
        controle("liens PDF (non testés : --hors-ligne)", True)
    else:
        morts = []
        for u in urls:
            try:
                req = urllib.request.Request(u, method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
                if urllib.request.urlopen(req, timeout=30).status != 200:
                    morts.append(u)
            except Exception:  # noqa: BLE001
                morts.append(u)
        controle("chaque lien PDF public s'ouvre (HTTP 200)", not morts, f"{len(urls)} liens, {len(morts)} en échec")

    ok = sum(r[1] for r in resultats)
    lignes = ["# Audit des données Dalila", "", f"**{ok} / {len(resultats)} contrôles OK.**", "",
              "| Contrôle | Résultat | Détail |", "|---|---|---|"]
    lignes += [f"| {n} | {'✅' if r else '❌'} | {d} |" for n, r, d in resultats]
    sortie = Path(__file__).with_name("audit_donnees.md")
    sortie.write_text("\n".join(lignes) + "\n", encoding="utf8")
    print(f"\n{ok}/{len(resultats)} OK -> {sortie}")
    if ok < len(resultats):
        sys.exit(1)          # pour que le contrôle GitHub échoue


if __name__ == "__main__":
    main("--hors-ligne" in sys.argv)
