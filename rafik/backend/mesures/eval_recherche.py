"""Évaluation de la recherche (RAG) : la bonne disposition est-elle retrouvée ?

    python -m mesures.eval_recherche   → écrit rafik/mesures/eval_recherche.md

Pour chaque question (français, arabe, tunisien en lettres arabes, arabizi) on connaît l'article attendu du décret.
On mesure le rang de cet article dans les 5 premiers résultats, en hybride (plein texte + vecteurs, RRF), en plein
texte seul et en vecteurs seuls.
"""
from __future__ import annotations

import datetime as dt
import time
from pathlib import Path

from rafik import recherche
from rafik.config import RACINE

QUESTIONS = [
    ("fr", "Quel est le délai minimum de publication d'un appel d'offres ?", {53}),
    ("fr", "Dans quel délai la commission de contrôle doit-elle rendre son avis sur le rapport d'évaluation ?", {72}),
    ("fr", "Délai pour soumettre le règlement définitif après la réception définitive", {104}),
    ("fr", "Seuil de la procédure simplifiée pour des travaux", {50}),
    ("fr", "Qui ouvre et évalue les offres dans une procédure simplifiée ?", {51}),
    ("fr", "Combien de membres compte la commission d'ouverture des offres et qui la préside ?", {58}),
    ("fr", "Dans quel délai le comptable public doit-il payer le titulaire du marché ?", {103}),
    ("fr", "Délai de constatation des fournitures livrées et intérêts moratoires", {101}),
    ("fr", "Quand le cautionnement provisoire est-il restitué au titulaire ?", {76}),
    ("fr", "Comment est établie la méthodologie d'évaluation des offres ?", {63, 64}),
    ("fr", "Le conseil d'administration peut-il passer outre l'avis de la commission de contrôle ?", {163}),
    ("fr", "Composition de la commission interne de contrôle des marchés d'une entreprise publique", {161}),
    ("fr", "Date d'entrée en vigueur du décret", {193}),
    ("ar", "ما هو أجل نشر إعلان الدعوة إلى المنافسة ؟", {53}),
    ("ar", "ما هي مهام لجنة الشراءات الخاصة بالصفقات الخاضعة للإجراءات المبسطة ؟", {51}),
    ("ar", "في أي أجل يتم عرض الختم النهائي على لجنة مراقبة الصفقات ؟", {104}),
    ("tn", "قداش من نهار عندها لجنة المراقبة باش تعطي رأيها في تقرير التقييم ؟", {72}),
    ("tn", "شنوة الآجال بعد القبول النهائي متاع الصفقة ؟", {104}),
    ("tn", "شكون يحل العروض في الإجراءات المبسطة ؟", {51}),
    ("tn", "9addech men nhar 3andha lajnet el mora9ba bech ta3ti ra2yha fel ta9yim ?", {72}),
    ("tn", "kifech el ijra2at el mobassta lel achghal, 9addech el seuil ?", {50}),
    ("fr", "Quels articles le décret 2018-416 a-t-il modifiés concernant TUNEPS ?", {53, 77}),
]


def _rang(res: list[dict], attendus: set[int]) -> int | None:
    for i, r in enumerate(res, 1):
        if r["texte"] == "D2014-1039" and r["article"] in attendus:
            return i
    return None


def evaluer() -> dict:
    lignes, stats = [], {}
    modes = {"hybride": {}, "plein_texte": {"sans_vecteurs": True}, "vecteurs": {"sans_plein_texte": True}}
    resultats = {m: [] for m in modes}
    for langue, q, attendus in QUESTIONS:
        ligne = [langue, q, ", ".join(f"Art. {a}" for a in sorted(attendus))]
        for mode, opts in modes.items():
            t0 = time.time()
            res = _chercher(q, **opts)
            rg = _rang(res, attendus)
            resultats[mode].append(rg)
            ligne.append(f"{'✅ ' + str(rg) if rg else '❌'} ({time.time() - t0:.1f} s)")
        lignes.append(ligne)
    for mode, rangs in resultats.items():
        n = len(rangs)
        stats[mode] = {"top5": sum(1 for r in rangs if r), "rang1": sum(1 for r in rangs if r == 1),
                       "mrr": round(sum(1 / r for r in rangs if r) / n, 3), "n": n}
    # test de version temporelle : un dossier de 2016 doit lire l'article 53 dans sa rédaction initiale
    v2016 = recherche.lire_article(53, dt.date(2016, 1, 15))
    v2026 = recherche.lire_article(53, dt.date(2026, 11, 28))
    temporel = {"2016": v2016["version"], "2026": v2026["version"]}
    _ecrire(lignes, stats, temporel)
    return {"stats": stats, "temporel": temporel}


def _chercher(q: str, sans_vecteurs: bool = False, sans_plein_texte: bool = False) -> list[dict]:
    if not (sans_vecteurs or sans_plein_texte):
        return recherche.rechercher(q, k=5)
    import rafik.recherche as R
    sauve_v, sauve_s = R.vecteur, R.session
    try:
        if sans_vecteurs:
            def _pas_de_vecteur(_):
                raise R.MoteurIndisponible("désactivé pour la mesure")
            R.vecteur = _pas_de_vecteur
            return R.rechercher(q, k=5)
        # vecteurs seuls : requête plein texte neutralisée (aucun mot ne correspond)
        return _vecteurs_seuls(q)
    finally:
        R.vecteur, R.session = sauve_v, sauve_s


def _vecteurs_seuls(q: str) -> list[dict]:
    from sqlalchemy import text

    from rafik.db import session
    from rafik.llm import vecteur
    from rafik.textnorm import normaliser
    v = vecteur(normaliser(q))
    with session() as s:
        rows = s.execute(text("""SELECT a.numero, t.code FROM passage p JOIN article a ON a.id = p.article_id
            JOIN texte t ON t.id = p.texte_id WHERE a.valide_au IS NULL
            ORDER BY p.embedding <=> CAST(:v AS vector) LIMIT 20"""), {"v": str(v)}).all()
    vus, res = set(), []
    for numero, code in rows:
        if (code, numero) not in vus:
            vus.add((code, numero))
            res.append({"article": numero, "texte": code})
    return res[:5]


def _ecrire(lignes, stats, temporel) -> None:
    out = ["# Évaluation de la recherche (RAG)", "",
           f"Mesure du {dt.datetime.now():%d/%m/%Y %H:%M} — corpus : décret 2014-1039 (FR + AR, 196 versions "
           "d'articles) et documents simulés. Rang de l'article attendu dans les 5 premiers résultats.", "",
           "| Langue | Question | Attendu | Hybride (RRF) | Plein texte seul | Vecteurs seuls |", "|---|---|---|---|---|---|"]
    out += ["| " + " | ".join(l) + " |" for l in lignes]
    out += ["", "| Mode | Trouvé (top 5) | En 1re position | MRR |", "|---|---|---|---|"]
    for m, s in stats.items():
        out.append(f"| {m} | {s['top5']}/{s['n']} | {s['rang1']}/{s['n']} | {s['mrr']} |")
    out += ["", f"Version temporelle de l'article 53 : dossier de 2016 → **{temporel['2016']}** ; "
                f"dossier de 2026 → **{temporel['2026']}**."]
    f = RACINE / "mesures" / "eval_recherche.md"
    f.parent.mkdir(exist_ok=True)
    f.write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    print(evaluer())
