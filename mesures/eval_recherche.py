"""Évalue rechercher_documents() : la bonne source est-elle dans les 5 premiers résultats ?

    python mesures/eval_recherche.py              → mesures/eval_recherche.md
    python mesures/eval_recherche.py --reranker   (ajoute le reranker CrossEncoder : très lent sans GPU)
"""
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from donnees.recherche import rechercher_documents  # noqa: E402

# (question française, question d'origine, code_zone, test sur un résultat attendu)
CAS = [
    ("COS maximum autorisé", None, 931803,
     lambda r: r["code_zone"] == 931803 and "COS" in r["texte"]),
    ("hauteur maximale des constructions", None, 932119,
     lambda r: r["code_zone"] == 932119 and "hauteur" in r["texte"].lower()),
    ("activités interdites dans la zone industrielle", None, 930207,
     lambda r: r["code_zone"] == 930207 and "interdit" in r["texte"].lower()),
    ("documents à fournir pour acheter un lot dans une zone de développement régional",
     "chnowa el wraq elli lazmin bech nechri lot fi zone de développement régional", None,
     lambda r: r["origine"] == "connaissance" and r["origine_id"] == 14),
    ("comment obtenir une attestation de mainlevée", "kifech nekhou attestation de mainlevée", None,
     lambda r: r["origine"] == "connaissance" and r["origine_id"] == 23),
    ("comment se déroule une vente aux enchères de lots industriels", None, None,
     lambda r: r["origine"] == "connaissance" and r["origine_id"] in (24, 25)),
    ("conditions pour acheter un lot industriel", "ما هي شروط شراء قطعة أرض صناعية", None,
     lambda r: r["origine"] == "connaissance" and r["origine_id"] in (12, 13, 15, 16)),
    ("comment contacter l'Agence Foncière Industrielle", "how can I contact AFI", None,
     lambda r: r["origine"] == "connaissance" and r["origine_id"] in (3, 26)),
    ("avantages fiscaux pour un investissement industriel", "Steuervorteile für Industrieinvestitionen", None,
     lambda r: r["origine"] == "source_web" and any(m in r["texte"].lower() for m in ("fiscal", "incitation", "avantage"))),
    ("zone industrielle à Sfax", "zone industrielle fi Sfax", None,
     lambda r: r["origine"] in ("fiche_zone", "connaissance") and "Sfax" in r["texte"] and "zone" in r["texte"].lower()),
    ("espaces verts obligatoires sur le lot", None, 931803,
     lambda r: r["code_zone"] == 931803 and "%" in r["texte"]),
    ("places de stationnement exigées", None, 932112,
     lambda r: r["code_zone"] == 932112 and "stationnement" in r["texte"].lower()),
    # --- questions difficiles : reformulées, sans les mots exacts du document ---
    # Ras El Marj (932119) : « morcellement » n'apparaît que dans son SOMMAIRE et « division » dans
    # « division du territoire en zones » (hors sujet). La règle qui répond est « Les opérations de
    # lotissement : tout lot issu de lotissement… » (critère corrigé le 29/11/2026).
    ("puis-je diviser mon terrain en plusieurs parcelles", None, 932119,
     lambda r: r["code_zone"] == 932119 and re.search(r"morcel|subdivis|op[ée]rations? de lotissement", r["texte"], re.I)),
    ("comment évacuer les eaux de mon usine", None, 932128,
     lambda r: r["code_zone"] == 932128 and re.search(r"eaux usées|rejet|assainissement", r["texte"], re.I)),
    ("quelle hauteur pour le mur qui entoure le terrain", None, 931803,
     lambda r: r["code_zone"] == 931803 and re.search(r"cl[ôo]ture", r["texte"], re.I)),
    ("que se passe-t-il si je ne respecte pas mes obligations", None, 931803,
     lambda r: r["code_zone"] == 931803 and re.search(r"déchéance|résolution|résili|sanction", r["texte"], re.I)),
    ("puis-je mettre un panneau publicitaire sur mon bâtiment", None, 932112,
     lambda r: r["code_zone"] == 932112 and re.search(r"enseigne|publicit", r["texte"], re.I)),
    ("puis-je revendre mon terrain", "nejjem nbi3 el terrain mte3i", 932114,
     lambda r: r["code_zone"] == 932114 and re.search(r"morcel|cession|c[ée]d|revente|vente", r["texte"], re.I)),
    ("dans quel délai dois-je commencer la construction", "how long do I have to start building", 932107,
     lambda r: r["code_zone"] == 932107 and re.search(r"délai", r["texte"], re.I)),
    ("faut-il planter des arbres sur la parcelle", None, 931208,
     lambda r: r["code_zone"] == 931208 and re.search(r"plant|arbre|espaces? verts?", r["texte"], re.I)),
]


# --- questions écrites seulement en dialecte ou en anglais (le plus dur pour la recherche par mots-clés) ---
CAS += [
    ("nejjem nbi3 el terrain mte3i", None, 932114,
     lambda r: r["code_zone"] == 932114 and re.search(r"morcel|cession|c[ée]d|revente|vente", r["texte"], re.I)),
    ("9addech men tabe9 najjem nbni", None, 932119,
     lambda r: r["code_zone"] == 932119 and "hauteur" in r["texte"].lower()),
    ("chnowa el wra9 elli lazmin bech nechri lot", None, None,
     lambda r: r["origine"] == "connaissance" and r["origine_id"] in (14, 17)),
    ("شنوة الشروط باش نشري مقسم صناعي", None, None,
     lambda r: r["origine"] == "connaissance" and r["origine_id"] in (12, 13, 15, 16)),
    ("how high can I build", None, 932119,
     lambda r: r["code_zone"] == 932119 and "hauteur" in r["texte"].lower()),
    ("can I split my land into several plots", None, 932119,
     lambda r: r["code_zone"] == 932119 and re.search(r"morcel|subdivis|op[ée]rations? de lotissement", r["texte"], re.I)),
    ("9addech lazem nestanna bech nebda el bni", None, 932107,
     lambda r: r["code_zone"] == 932107 and re.search(r"délai", r["texte"], re.I)),
    ("البناية لازمها قداش بعيدة على الحيط", None, 931803,
     lambda r: r["code_zone"] == 931803 and re.search(r"retrait|recul|limite|cl[ôo]ture", r["texte"], re.I)),
]


# --- la zone est NOMMÉE dans la question (pas passée en paramètre) : son nom ne doit pas noyer le sujet ---
CAS += [
    ("est-ce que je peux revendre mon terrain a el krib", None, None,
     lambda r: r["code_zone"] == 931803 and re.search(r"contrat de vente|cession|morcel|propri[ée]t[ée]", r["texte"], re.I)),
    ("hauteur maximale fi el kreb", None, None,
     lambda r: r["code_zone"] == 931803 and "hauteur" in r["texte"].lower()),
    ("places de stationnement exigées à Korba", None, None,
     lambda r: r["code_zone"] == 932112 and "stationnement" in r["texte"].lower()),
]


def evaluer(reranker: bool, leger: bool = False) -> tuple[list[tuple], float]:
    res_cas = []
    for fr, orig, zone, attendu in CAS:
        t0 = time.perf_counter()
        res = rechercher_documents(fr, orig, zone, reranker=reranker, leger=leger)
        dt = time.perf_counter() - t0
        res_cas.append((next((k for k, r in enumerate(res, 1) if attendu(r)), None), dt))
    return res_cas


def main() -> None:
    avec_cross = "--reranker" in sys.argv      # CrossEncoder : 30 à 50 s par question sur CPU, modèle de 2 Go
    rechercher_documents("chauffe", reranker=avec_cross)  # charge les modèles avant de chronométrer
    modes = {"RRF seule": evaluer(False), "RRF + reclassement léger": evaluer(False, leger=True)}
    if avec_cross:
        modes["RRF + reranker"] = evaluer(True)
    lignes = ["# Évaluation de la recherche", "",
              f"{len(CAS)} questions (1-12 directes, 13-{len(CAS)} reformulées sans les mots du document). "
              "Rang de la bonne source dans les 5 résultats (❌ = absente).", "",
              "| # | Question | " + " | ".join(modes) + " |", "|---|---|" + "---|" * len(modes)]
    for i, (fr, orig, zone, _) in enumerate(CAS):
        q = fr + (f" / « {orig} »" if orig else "") + (f" (zone {zone})" if zone else "")
        cellules = [(f"✅ {r[i][0]}" if r[i][0] else "❌") + f" ({r[i][1]:.1f} s)" for r in modes.values()]
        lignes.append(f"| {i + 1} | {q} | " + " | ".join(cellules) + " |")
    lignes += ["", "| Mode | Trouvées (top 5) | 1re position | MRR | Temps moyen |", "|---|---|---|---|---|"]
    for nom, r in modes.items():
        trouves = sum(1 for rang, _ in r if rang)
        premiers = sum(1 for rang, _ in r if rang == 1)
        mrr = sum(1 / rang for rang, _ in r if rang) / len(r)
        lignes.append(f"| {nom} | {trouves}/{len(r)} | {premiers}/{len(r)} | {mrr:.3f} | "
                      f"{sum(d for _, d in r) / len(r):.2f} s |")
        print(f"{nom:<16} trouvées {trouves}/{len(r)}  1res {premiers}  MRR {mrr:.3f}")
    sortie = Path(__file__).with_name("eval_recherche.md")
    sortie.write_text("\n".join(lignes) + "\n", encoding="utf8")
    print(f"-> {sortie}")


if __name__ == "__main__":
    main()
