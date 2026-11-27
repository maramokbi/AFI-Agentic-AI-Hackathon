"""Mesure du temps de réponse de Dalila sur les questions de démo (exigence BNF2 : moins de 35 s).

L'API doit tourner (uvicorn produit.site_local.serveur:app --port 8000, ou agent.api:app).
Écrit mesures/vitesse.md : question, durée, source, début de la réponse.

    python mesures/mesure_vitesse.py
    python mesures/mesure_vitesse.py --url http://localhost:8000
"""
from __future__ import annotations

import argparse
import json
import time
import urllib.request
from datetime import datetime
from pathlib import Path

LIMITE_S = 35
# (question, historique) : les questions de la vérification finale, puis des questions de démo
QUESTIONS = [
    ("des zones à Bizerte ?", []),
    ("et gaseline ?", [{"role": "user", "content": "des zones à Bizerte ?"},
                       {"role": "assistant", "content": "(zones de Bizerte)"}]),
    ("quels documents fournir pour acheter un lot ?", []),
    ("hauteur max fi El Kreb", []),
    ("recette du couscous", []),
    ("n7eb 9at3a 3000 m2 f Sfax", []),
    ("Quels lots sont disponibles à Thyna ?", []),
    ("Compare El Krib et Thyna", []),
    ("La banque me demande un papier pour mon prêt", []),
    ("Comment contacter l'AFI ?", []),
]


def demander(url: str, question: str, historique: list[dict]) -> tuple[float, dict]:
    corps = json.dumps({"message": question, "history": historique, "lang": "fr"}).encode("utf-8")
    requete = urllib.request.Request(f"{url}/carte/chatbot", data=corps,
                                     headers={"Content-Type": "application/json"})
    debut = time.perf_counter()
    with urllib.request.urlopen(requete, timeout=180) as r:
        reponse = json.loads(r.read().decode("utf-8"))
    return time.perf_counter() - debut, reponse


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--url", default="http://127.0.0.1:8000")   # localhost : 2 s perdues en IPv6 sous Windows
    p.add_argument("--sortie", default=str(Path(__file__).with_name("vitesse.md")))
    args = p.parse_args()

    sante = json.loads(urllib.request.urlopen(f"{args.url}/health", timeout=10).read().decode("utf-8"))
    lignes = []
    for question, historique in QUESTIONS:
        duree, reponse = demander(args.url, question, historique)
        debut = " ".join(reponse["message"].split())[:110].replace("|", "/")
        lignes.append((question, duree, reponse["source"], debut))
        print(f"{duree:6.1f} s  {reponse['source']:6}  {question}  →  {debut}")

    ok = sum(1 for _, d, _, _ in lignes if d < LIMITE_S)
    texte = [f"# Temps de réponse de Dalila ({datetime.now():%d/%m/%Y %H:%M})", "",
             f"**{ok} / {len(lignes)} réponses en moins de {LIMITE_S} s.** "
             f"Plus lente : {max(d for _, d, _, _ in lignes):.1f} s.", "",
             f"État de l'API (/health) : `{json.dumps(sante.get('donnees', {}), ensure_ascii=False)}`", "",
             "| Question | Durée | Source | Début de la réponse |", "|---|---|---|---|"]
    texte += [f"| {q} | {d:.1f} s {'✅' if d < LIMITE_S else '❌'} | {s} | {r} |" for q, d, s, r in lignes]
    Path(args.sortie).write_text("\n".join(texte) + "\n", encoding="utf-8")
    print(f"\n{ok}/{len(lignes)} en moins de {LIMITE_S} s → {args.sortie}")


if __name__ == "__main__":
    main()
