"""Client minimal pour Ollama (local) : vecteurs et dialogue avec appels d'outils.

Une panne d'Ollama ne doit jamais bloquer une réponse : les appelants attrapent `MoteurIndisponible` et passent en
mode dégradé (réponse construite par les outils déterministes seuls).
"""
from __future__ import annotations

import json
import math
from typing import Any, Iterator

import httpx

from .config import reglages


class MoteurIndisponible(RuntimeError):
    pass


def _client(timeout: float | None = None) -> httpx.Client:
    r = reglages()
    return httpx.Client(base_url=r.ollama_url, timeout=timeout or r.llm_timeout_s)


def _normer(v: list[float]) -> list[float]:
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def vecteurs(textes: list[str]) -> list[list[float]]:
    r = reglages()
    try:
        with _client(120) as c:
            rep = c.post("/api/embed", json={"model": r.modele_vecteurs, "input": textes, "keep_alive": "30m"})
            rep.raise_for_status()
    except (httpx.HTTPError, OSError) as e:
        raise MoteurIndisponible(f"Moteur de vecteurs indisponible : {e}") from e
    return [_normer(v) for v in rep.json()["embeddings"]]


def vecteur(texte: str) -> list[float]:
    return vecteurs([texte])[0]


def disponible() -> dict:
    r = reglages()
    try:
        with _client(3) as c:
            noms = [m["name"] for m in c.get("/api/tags").json().get("models", [])]
    except (httpx.HTTPError, OSError):
        return {"ollama": False, "llm": False, "vecteurs": False}
    a = lambda nom: any(n == nom or n.startswith(nom + ":") or n.split(":")[0] == nom for n in noms)  # noqa: E731
    return {"ollama": True, "llm": a(r.modele_llm), "vecteurs": a(r.modele_vecteurs), "modeles": noms}


def dialoguer(messages: list[dict], outils: list[dict] | None = None, temperature: float | None = None) -> dict:
    """Un tour de dialogue (sans flux) ; renvoie le message de l'assistant (contenu et appels d'outils)."""
    r = reglages()
    charge: dict[str, Any] = {
        "model": r.modele_llm, "messages": messages, "stream": False, "keep_alive": "30m",
        "options": {"temperature": r.llm_temperature if temperature is None else temperature, "num_ctx": 8192},
    }
    if outils:
        charge["tools"] = outils
    try:
        with _client() as c:
            rep = c.post("/api/chat", json=charge)
            rep.raise_for_status()
    except (httpx.HTTPError, OSError) as e:
        raise MoteurIndisponible(f"Moteur d'IA indisponible : {e}") from e
    msg = rep.json().get("message", {})
    appels = []
    for a in msg.get("tool_calls") or []:
        f = a.get("function", {})
        args = f.get("arguments") or {}
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except json.JSONDecodeError:
                args = {}
        appels.append({"nom": f.get("name"), "arguments": args})
    return {"contenu": msg.get("content") or "", "appels": appels}


def flux(messages: list[dict], temperature: float | None = None) -> Iterator[str]:
    """Rédaction en flux (sans outils)."""
    r = reglages()
    charge = {"model": r.modele_llm, "messages": messages, "stream": True, "keep_alive": "30m",
              "options": {"temperature": r.llm_temperature if temperature is None else temperature, "num_ctx": 8192}}
    try:
        with _client() as c, c.stream("POST", "/api/chat", json=charge) as rep:
            rep.raise_for_status()
            for ligne in rep.iter_lines():
                if not ligne:
                    continue
                d = json.loads(ligne)
                morceau = d.get("message", {}).get("content")
                if morceau:
                    yield morceau
                if d.get("done"):
                    break
    except (httpx.HTTPError, OSError) as e:
        raise MoteurIndisponible(f"Moteur d'IA indisponible : {e}") from e
