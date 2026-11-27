
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel
from pathlib import Path
import os
import tempfile
import requests

from produit.stt import transcribe_audio

app = FastAPI(
    title="Dalila Voice API",
    description="API de transcription et synthèse vocale",
    version="1.2.0"
)

WIDGET_DIR = Path(__file__).parent / "widget"
# Ports de l'équipe (FUSION.md) : agent 8000, admin des données 8001, cette API voix 8002.
# Le moteur Pocket TTS (produit.tts_api) passe donc de 8001 à 8003.
TTS_API_URL = os.environ.get("DALILA_TTS_URL", "http://127.0.0.1:8003/tts")

app.mount("/widget", StaticFiles(directory=WIDGET_DIR), name="widget")


@app.get("/")
async def home():
    return FileResponse(WIDGET_DIR / "index.html")


MAX_AUDIO_SIZE = 20 * 1024 * 1024

ALLOWED_EXTENSIONS = {
    ".wav", ".mp3", ".m4a", ".ogg",
    ".webm", ".mp4", ".mpeg", ".mpga", ".flac"
}


class SpeechRequest(BaseModel):
    text: str
    language: str = "fr"


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "service": "Dalila Voice API"
    }


@app.post("/stt")
async def transcribe(file: UploadFile = File(...)):
    filename = file.filename or ""
    extension = Path(filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        await file.close()
        raise HTTPException(
            status_code=400,
            detail="Format audio non accepté."
        )

    temp_path = None

    try:
        audio_data = await file.read(MAX_AUDIO_SIZE + 1)

        if not audio_data:
            raise HTTPException(
                status_code=400,
                detail="Le fichier audio est vide."
            )

        if len(audio_data) > MAX_AUDIO_SIZE:
            raise HTTPException(
                status_code=413,
                detail="Fichier trop volumineux (maximum 20 Mo)."
            )

        with tempfile.NamedTemporaryFile(
            suffix=extension,
            delete=False
        ) as temp_file:
            temp_file.write(audio_data)
            temp_path = Path(temp_file.name)

        return await run_in_threadpool(
            transcribe_audio,
            str(temp_path)
        )

    except HTTPException:
        raise

    except Exception as error:
        print("Erreur STT API :", error)
        raise HTTPException(
            status_code=422,
            detail="Impossible de transcrire cet audio."
        )

    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)

        await file.close()


@app.post("/tts")
async def synthesize(request: SpeechRequest):
    if not request.text.strip():
        raise HTTPException(
            status_code=400,
            detail="Texte vide."
        )

    language = request.language.lower().strip()

    if language not in {
        "fr", "français", "french",
        "en", "anglais", "english"
    }:
        raise HTTPException(
            status_code=400,
            detail="Langue non prise en charge."
        )

    try:
        result = await run_in_threadpool(
            requests.post,
            TTS_API_URL,
            json={
                "text": request.text,
                "language": language
            },
            timeout=180
        )

        result.raise_for_status()

        return Response(
            content=result.content,
            media_type="audio/wav",
            headers={
                "Content-Disposition": 'attachment; filename="dalila.wav"'
            }
        )

    except requests.RequestException as error:
        print("Erreur TTS :", error)

        raise HTTPException(
            status_code=503,
            detail="Le service vocal Dalila est indisponible."
        )
