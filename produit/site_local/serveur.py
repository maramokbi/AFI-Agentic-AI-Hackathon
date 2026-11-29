"""Site local : la copie de carte.afi.nat.tn, branchée sur notre Dalila.

- sert la copie du site (produit/site_local/site/) ;
- reçoit POST /chatbot, l'appel de la page d'origine, et le transmet à notre agent ;
- pour les données publiques de la carte absentes de la copie (zones, lots, photos),
  lit le site officiel en lecture seule et garde le résultat dans cache/.
  Rien n'est jamais envoyé au site officiel : ni question, ni compte, ni formulaire.

Lancement (depuis Documents\\dalila, environnement activé) :
    uvicorn produit.site_local.serveur:app --port 8000
Puis ouvrir http://localhost:8000/#assistant
Ports de l'équipe (FUSION.md) : agent + page 8000, admin 8001, voix 8002, moteur vocal 8003.
"""

import logging
import mimetypes
import urllib.request
from pathlib import Path

from fastapi import Request
from fastapi.responses import FileResponse, JSONResponse, Response

from agent.api import Demande, app, chatbot

ICI = Path(__file__).resolve().parent
SITE_LOCAL = ICI / "site"
CACHE = ICI / "cache"
SITE_OFFICIEL = "https://carte.afi.nat.tn"
LANGUES = {"tn", "fr", "en", "ar", "dz", "ly", "de", "tr"}


@app.post("/chatbot")
async def chatbot_du_site(requete: Request) -> JSONResponse:
    """Adaptateur : format de la page d'origine → notre API → format de la page d'origine."""
    corps = await requete.json()
    try:
        demande = Demande(
            message=str(corps.get("message", ""))[:500],
            history=[h for h in (corps.get("history") or []) if h.get("role") and h.get("content")][-20:],
            lang=corps.get("lang") if corps.get("lang") in LANGUES else "fr",
            contexte=corps.get("contexte") or {},
        )
        # chatbot() appelle Ollama : on le lance hors de la boucle pour ne pas bloquer le serveur.
        from starlette.concurrency import run_in_threadpool
        reponse = await run_in_threadpool(chatbot, demande)
    except Exception:
        # Le détail reste dans la console : la page ne montre jamais une erreur technique.
        logging.getLogger("dalila").exception("POST /chatbot a échoué")
        from agent.agent import MESSAGE_INDISPONIBLE
        return JSONResponse({"success": False, "message": MESSAGE_INDISPONIBLE})
    return JSONResponse({
        "success": True, "message": reponse.message,
        "log_id": reponse.log_id, "action": reponse.action,
        "lang": reponse.lang,   # la page lit et dicte dans la langue du visiteur
    })


STT_LOCAL = "http://127.0.0.1:8002/stt"   # Whisper (faster-whisper, carte graphique) : produit/api.py


@app.post("/stt")
async def dictee_whisper(requete: Request) -> JSONResponse:
    """Relais de la dictée vers le Whisper local (port 8002) : la voix ne quitte pas le poste de l'AFI.
    Le texte reconnu est renvoyé à la page, qui l'écrit dans le champ (modifiable avant envoi)."""
    import httpx
    corps = await requete.body()
    genre = requete.headers.get("content-type", "audio/webm")
    if not corps:
        return JSONResponse({"ok": False, "erreur": "audio vide"}, status_code=400)
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            r = await client.post(STT_LOCAL, files={"file": ("dictee.webm", corps, genre.split(";")[0])})
        if r.status_code != 200:
            return JSONResponse({"ok": False, "erreur": r.text[:200]}, status_code=502)
        d = r.json()
        return JSONResponse({"ok": True, "texte": d.get("text", ""), "langue": d.get("language")})
    except Exception as e:
        logging.getLogger("dalila").warning("dictée Whisper indisponible : %s", e)
        return JSONResponse({"ok": False, "erreur": "service de dictée indisponible"}, status_code=503)


@app.post("/chatbot/avis")
async def avis_du_site(requete: Request) -> JSONResponse:
    """Pouce levé ou baissé sous une réponse. Un avis négatif part dans les
    « Questions à traiter » de l'admin de P2, si la couche données est installée."""
    corps = await requete.json()
    if str(corps.get("avis")) in ("0", "-1", "false", "False"):
        try:
            from agent.api import reponse_retenue
            from donnees.signalements import signaler
            echange = reponse_retenue(corps.get("log_id")) or {}
            # La vraie question : l'admin la voit, et les avis sur une même question sont regroupés.
            question = echange.get("question") or f"Réponse n° {corps.get('log_id')} jugée pas utile"
            signaler(question, lang=echange.get("lang"), type="avis_negatif",
                     details={"log_id": corps.get("log_id"), "commentaire": corps.get("commentaire"),
                              "reponse_donnee": (echange.get("reponse") or "")[:2000],
                              "source": echange.get("source")})
        except Exception:
            pass   # l'avis ne doit jamais faire échouer la page
    return JSONResponse({"success": True})


def _dans(dossier: Path, chemin: str) -> Path | None:
    """Chemin sûr à l'intérieur d'un dossier (refuse « .. »)."""
    cible = (dossier / chemin).resolve()
    return cible if dossier.resolve() in cible.parents else None


@app.get("/{chemin:path}")
def fichier_ou_lecture_du_site(chemin: str, requete: Request) -> Response:
    if chemin in ("", "index.html"):
        return FileResponse(SITE_LOCAL / "index.html", media_type="text/html; charset=utf-8")

    local = _dans(SITE_LOCAL, chemin)
    if local and local.is_file():
        return FileResponse(local)

    # Donnée publique absente de la copie : lecture seule sur le site officiel, puis cache.
    question = requete.url.query
    # nom de fichier plat : « zone/1 » et « zone/1/indicateurs » ne doivent pas se gêner (fichier contre dossier)
    cle = chemin.replace("/", "~") + ("__" +"".join(c if c.isalnum() else "_" for c in question) if question else "")
    en_cache = _dans(CACHE, cle)
    if en_cache is None:
        return Response(status_code=404)
    type_cache = en_cache.with_name(en_cache.name + ".type")
    if not en_cache.is_file():
        url = f"{SITE_OFFICIEL}/{chemin}" + (f"?{question}" if question else "")
        try:
            appel = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (copie locale)", "Accept": "*/*"})
            with urllib.request.urlopen(appel, timeout=30) as r:
                contenu, genre = r.read(), r.headers.get_content_type()
        except Exception:
            return Response(status_code=404)
        en_cache.parent.mkdir(parents=True, exist_ok=True)
        en_cache.write_bytes(contenu)
        type_cache.write_text(genre, encoding="utf-8")
    genre = type_cache.read_text(encoding="utf-8") if type_cache.is_file() else (
        mimetypes.guess_type(chemin)[0] or "application/octet-stream")
    return Response(en_cache.read_bytes(), media_type=genre)
