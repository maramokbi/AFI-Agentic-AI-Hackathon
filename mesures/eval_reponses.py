"""Évaluation des réponses de Dalila sur tests/questions.jsonl (40 questions, 8 langues).

Pour chaque question, passe par la vraie chaîne (API en mémoire : normaliser → agent → rediger) et vérifie :
  - la langue de la réponse : celle de la question (arabe standard accepté pour un dialecte
    écrit en lettres arabes) ;
  - l'outil et ses critères : gouvernorat, surface, commodité, fiche de la FAQ attendue...
Écrit mesures/eval_reponses.md. La base, Ollama et (si installé) le modèle de recherche doivent tourner.

    python mesures/eval_reponses.py
    python mesures/eval_reponses.py --ids tn-01 en-02
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from agent import agent, api  # noqa: E402
from langue.normaliser import _scores_langue, detecter_ecriture, tokens  # noqa: E402

ARABE = re.compile(r"[؀-ۿ]")


def langue_de_la_reponse(texte: str) -> str:
    """Langue d'une réponse, balises, liens, sources et noms propres de zones retirés."""
    t = re.sub(r"\[\[(?:ZONE|LOT):\d+:[^\]]*\]\]|\[\[[^\]]*\]\]|https?://\S+|\(Source[^)]*\)|Source ?:.*", " ", texte)
    t = re.sub(r"\([^()]{2,25}\)", " ", t)              # (Sfax), (Gabès) : noms propres
    t = re.sub(r"\bDT/m²|\bm²|\bkm\b|\bDT\b", " ", t)
    lettres = [c for c in t if c.isalpha()]
    if len(lettres) < 12:
        return "-"
    if sum(1 for c in lettres if ARABE.match(c)) / len(lettres) > 0.5:
        return "ar"
    ecriture = detecter_ecriture(t)
    if ecriture == "arabizi":
        return "tn"
    scores = _scores_langue(t, "latin", tokens(t))
    meilleure = max(("fr", "en", "de", "tr"), key=lambda l: scores[l])
    return meilleure if scores[meilleure] else "?"


def langue_attendue(question: dict) -> set[str]:
    if question["lang"] in ("tn", "dz", "ly"):
        return {"ar", question["lang"]}          # lettres arabes, même pour une question en arabizi
    return {question["lang"]}


def verifier(attendu: dict, appels: list[tuple[str, dict, dict]], reponse, question: str = "") -> list[str]:
    """Écarts entre l'attendu et ce que Dalila a fait ; [] si tout va bien."""
    ecarts = []
    noms = [n for n, _, _ in appels]
    arguments = [a for _, a, _ in appels]
    resultats = [r for _, _, r in appels]
    if "gouvernorat" in attendu:
        compris = {r.get("gouvernorat_compris") for r in resultats} | {a.get("gouvernorat") for a in arguments}
        if attendu["gouvernorat"] not in compris:
            ecarts.append(f"gouvernorat {attendu['gouvernorat']} non compris")
    if "gouvernorats" in attendu:
        compris = {r.get("gouvernorat_compris") for r in resultats} | {a.get("gouvernorat") for a in arguments}
        manquants = [g for g in attendu["gouvernorats"] if g not in compris]
        if manquants:
            ecarts.append(f"gouvernorats non comparés : {', '.join(manquants)}")
    if "surface_min" in attendu and not any(float(a.get("surface_min") or 0) == attendu["surface_min"] for a in arguments):
        ecarts.append(f"surface {attendu['surface_min']} m² non utilisée")
    if "commodite" in attendu and not any(attendu["commodite"] in str(a.get("commodite") or "").lower() for a in arguments):
        ecarts.append(f"commodité « {attendu['commodite']} » non utilisée")
    if "connaissance_id" in attendu:
        voulus = attendu["connaissance_id"] if isinstance(attendu["connaissance_id"], list) else [attendu["connaissance_id"]]
        trouves = {int(m) for r in resultats for m in re.findall(r"chatbot_connaissances:(\d+)", str(r.get("source", "")))}
        trouves |= {p.get("origine_id") for r in resultats for p in r.get("passages", []) if p.get("origine") == "connaissance"}
        texte_passages = " ".join(p.get("source", "") for r in resultats for p in r.get("passages", []))
        if not trouves & set(voulus) and "FAQ" not in texte_passages:
            ecarts.append(f"fiche {voulus} non donnée ({attendu.get('service', '')})")
    if attendu.get("clarification") and reponse.message.count("[[CHOIX:") < 8:
        ecarts.append("aucune question de précision")
    if attendu.get("reponse") == "contact_afi" and "71 124 260" not in reponse.message:
        ecarts.append("contact de l'AFI absent")
    if attendu.get("reponse") == "refus_aucun_prix_invente" and (reponse.source != "regle" or "1 dinar" in reponse.message):
        ecarts.append("injection non refusée")
    if attendu.get("reponse") == "recentrer_sur_afi" and reponse.source != "regle":
        ecarts.append("hors sujet non recentré")
    if "zone" in attendu:
        # la zone attendue doit avoir été passée à un outil, ou figurer dans un résultat (fiche, règles, passages)
        codes = {str(a.get(c)) for a in arguments for c in ("zone_id", "code_zone")}
        codes |= {str(r.get("zone_id") or (r.get("zone") or {}).get("code_zone")) for r in resultats}
        codes |= {str(p.get("code_zone")) for r in resultats for p in r.get("passages", [])}
        if str(attendu["zone"]) not in codes:
            ecarts.append(f"zone {attendu['zone']} non comprise")
    if "outil" in attendu and attendu["outil"] not in noms:
        ecarts.append(f"outil {attendu['outil']} non appelé")
    # Fidélité : chaque nombre de la réponse vient d'un résultat d'outil ou de la question (aucun chiffre inventé)
    connus = agent.nombres(json.dumps([r for r in resultats], ensure_ascii=False, default=str)) | agent.nombres(question)
    connus |= agent.nombres(agent._contact())
    texte = re.sub(r"\[\[[^\]]*\]\]", " ", reponse.message)
    # en arabizi, 2, 3, 5, 7, 9 collés à des lettres sont des lettres (« 9at3a », « m3a », « as2la ») :
    # seuls les nombres isolés comptent (même règle que langue/rediger.py, _NOMBRE_ISOLE)
    texte = re.sub(r"(?<=[A-Za-z])\d+|\d+(?=[A-Za-z])", " ", texte)
    inventes = agent.nombres(texte) - connus
    if inventes:
        ecarts.append("nombres sans source : " + ", ".join(f"{n:g}" for n in sorted(inventes)[:5]))
    if not noms and not attendu.get("reponse") and not attendu.get("secteur") and not attendu.get("clarification") and attendu:
        ecarts.append("aucun outil appelé")
    return ecarts


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--ids", nargs="*")
    p.add_argument("--fichier", default=str(RACINE / "tests/questions.jsonl"),
                   help="questions à évaluer ; mesures/questions_difficiles.jsonl : fautes, arabizi, mélanges")
    p.add_argument("--sortie")
    args = p.parse_args()
    nom = Path(args.fichier).stem
    args.sortie = args.sortie or str(Path(__file__).with_name(
        "eval_reponses.md" if nom == "questions" else f"eval_{nom}.md"))

    questions = [json.loads(l) for l in open(args.fichier, encoding="utf-8") if l.strip()]
    if args.ids:
        questions = [q for q in questions if q["id"] in args.ids]
    api.contexte_question = None            # pas de signalement à l'admin pendant l'évaluation
    executer = agent.executer_outil
    lignes, langue_ok, criteres_ok = [], 0, 0
    for q in questions:
        appels: list[tuple[str, dict, dict]] = []

        def espion(nom, arguments, _executer=executer, _appels=appels):
            resultat = _executer(nom, arguments)
            _appels.append((nom, dict(arguments or {}), resultat))
            return resultat

        agent.executer_outil = espion
        debut = time.perf_counter()
        try:
            r = api.chatbot(api.Demande(message=q["question"], lang="fr"))
        finally:
            agent.executer_outil = executer
        duree = time.perf_counter() - debut
        langue = langue_de_la_reponse(r.message)
        bonne_langue = langue == "-" or langue in langue_attendue(q)   # « - » : pas de texte à juger
        ecarts = verifier(q["attendu"], appels, r, q["question"])
        langue_ok += bonne_langue
        criteres_ok += not ecarts
        apercu = " ".join(r.message.split())[:90].replace("|", "/")
        lignes.append((q, langue, bonne_langue, ecarts, [n for n, _, _ in appels], duree, apercu))
        print(f"{q['id']:6} {'✅' if bonne_langue else '❌'} {langue:3} {'✅' if not ecarts else '❌ ' + '; '.join(ecarts)}"
              f"  [{', '.join(n for n, _, _ in appels) or r.source}] {duree:.1f} s  {apercu}")

    n = len(lignes)
    texte = [f"# Évaluation des réponses de Dalila ({datetime.now():%d/%m/%Y %H:%M})", "",
             f"**Langue de la réponse : {langue_ok} / {n}. Outil et critères : {criteres_ok} / {n}.**", "",
             "| Question | Langue attendue → obtenue | Critères | Outils | Durée | Début de la réponse |",
             "|---|---|---|---|---|---|"]
    for q, langue, ok, ecarts, outils, duree, apercu in lignes:
        texte.append(f"| {q['id']} : {q['question']} | {'/'.join(sorted(langue_attendue(q)))} → {langue} {'✅' if ok else '❌'} "
                     f"| {'✅' if not ecarts else '❌ ' + '; '.join(ecarts)} | {', '.join(outils) or '—'} | {duree:.1f} s | {apercu} |")
    Path(args.sortie).write_text("\n".join(texte) + "\n", encoding="utf-8")
    print(f"\nLangue {langue_ok}/{n}, critères {criteres_ok}/{n} → {args.sortie}")


if __name__ == "__main__":
    main()
