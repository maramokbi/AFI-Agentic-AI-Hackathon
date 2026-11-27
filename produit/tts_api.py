from pathlib import Path
from tempfile import NamedTemporaryFile

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool

from produit.tts import generate_speech

app = FastAPI(title="Dalila TTS API", version="2.0.0")


class SpeechRequest(BaseModel):
    text: str
    language: str = "fr"


@app.get("/health")
async def health():
    return {"status": "ok", "service": "Dalila TTS"}


@app.post("/tts")
async def synthesize(request: SpeechRequest):
    if not request.text.strip():
        raise HTTPException(status_code=400, detail="Texte vide.")

    temp_file = NamedTemporaryFile(suffix=".wav", delete=False)
    temp_path = Path(temp_file.name)
    temp_file.close()

    try:
        await run_in_threadpool(
            generate_speech,
            request.text,
            str(temp_path),
            request.language
        )

        return FileResponse(
            temp_path,
            media_type="audio/wav",
            filename="dalila.wav",
            background=BackgroundTask(temp_path.unlink, missing_ok=True)
        )

    except ValueError as error:
        temp_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=str(error))

    except Exception as error:
        temp_path.unlink(missing_ok=True)
        print("Erreur TTS :", error)
        raise HTTPException(
            status_code=500,
            detail="Échec de la synthèse vocale."
        )
