
import os
import sys
import gc
import argparse
import threading

from pathlib import Path
from time import perf_counter

# Périphérique demandé : cuda ou cpu
REQUESTED_DEVICE = os.getenv("DALILA_STT_DEVICE", "cuda").strip().lower()

if REQUESTED_DEVICE not in ("cuda", "cpu"):
    raise ValueError(
        "DALILA_STT_DEVICE doit être 'cuda' ou 'cpu'."
    )

# Indique si le CPU est utilisé à la suite d'un échec GPU
_fallback_used_on_load = False


# Conserve les références aux dossiers DLL Windows
_dll_handles = []

# Modèle conservé en mémoire
_model = None
_device = None
_model_load_time = 0.0

# Évite les chargements et transcriptions concurrents
_model_lock = threading.RLock()


def configure_cuda_dlls():
    """Configure les chemins CUDA sous Windows."""
    if os.name != "nt":
        return

    site_packages = Path(sys.prefix) / "Lib" / "site-packages"
    nvidia = site_packages / "nvidia"

    paths = [
        nvidia / "cublas" / "bin",
        nvidia / "cuda_runtime" / "bin",
        nvidia / "cuda_nvrtc" / "bin",
        site_packages / "ctranslate2",
    ]

    for path in paths:
        if path.exists():
            try:
                handle = os.add_dll_directory(str(path))
                _dll_handles.append(handle)
            except OSError:
                pass


def create_model(device):
    """Charge Whisper selon le périphérique choisi."""
    from faster_whisper import WhisperModel

    if device == "cuda":
        return WhisperModel(
            "small",
            device="cuda",
            compute_type="float16"
        )

    return WhisperModel(
        "small",
        device="cpu",
        compute_type="int8"
    )


def load_model():
    """
    Charge Whisper sur le périphérique demandé.
    Si CUDA échoue, bascule automatiquement vers le CPU.
    """
    global _model, _device, _model_load_time
    global _fallback_used_on_load

    with _model_lock:
        if _model is not None:
            return _model, 0.0

        start = perf_counter()
        _fallback_used_on_load = False

        if REQUESTED_DEVICE == "cpu":
            print("Chargement de Whisper sur CPU...")
            _model = create_model("cpu")
            _device = "cpu"
            print("Whisper chargé sur CPU.")

        else:
            configure_cuda_dlls()

            try:
                print("Chargement de Whisper sur GPU...")
                _model = create_model("cuda")
                _device = "cuda"
                print("Whisper chargé sur GPU.")

            except Exception as error:
                print("GPU indisponible :", error)
                print("Passage au CPU...")

                _model = create_model("cpu")
                _device = "cpu"
                _fallback_used_on_load = True
                print("Whisper chargé sur CPU.")

        _model_load_time = perf_counter() - start

        return _model, _model_load_time


def is_cuda_error(error):
    """Identifie les erreurs probablement liées à CUDA."""
    message = str(error).lower()

    cuda_terms = (
        "cuda",
        "cublas",
        "cudnn",
        "cudart",
        "cufft",
        "out of memory",
        "device-side",
    )

    return any(term in message for term in cuda_terms)


def transcribe_audio(audio_path):
    """
    Transcrit un fichier audio.

    Retourne le texte, la langue détectée, le périphérique,
    les temps de traitement et l'utilisation éventuelle du fallback.
    """
    global _model, _device, _model_load_time

    request_start = perf_counter()
    audio_path = Path(audio_path)

    # Vérification du fichier
    if not audio_path.exists():
        raise FileNotFoundError(
            f"Fichier audio introuvable : {audio_path}"
        )

    if not audio_path.is_file():
        raise ValueError(
            f"Le chemin indiqué n'est pas un fichier : {audio_path}"
        )

    if audio_path.stat().st_size == 0:
        raise ValueError(
            f"Le fichier audio est vide : {audio_path}"
        )

    # Un seul traitement à la fois sur le modèle partagé
    with _model_lock:
        model, load_time = load_model() 
        fallback_used = _fallback_used_on_load

        transcription_start = perf_counter()

        try:
            segments, info = model.transcribe(
                str(audio_path),
                beam_size=5,
                vad_filter=True
            )

            # Le calcul est réellement effectué pendant l'itération
            segments = list(segments)

        except RuntimeError as error:
            if _device != "cuda" or not is_cuda_error(error):
                raise

            print("Erreur CUDA pendant la transcription :", error)
            print("Basculement vers le CPU...")

            _model = None
            gc.collect()

            fallback_start = perf_counter()
            _model = create_model("cpu")
            _device = "cpu"

            fallback_load_time = perf_counter() - fallback_start
            load_time += fallback_load_time
            _model_load_time = fallback_load_time
            fallback_used = True

            model = _model
            transcription_start = perf_counter()

            segments, info = model.transcribe(
                str(audio_path),
                beam_size=5,
                vad_filter=True
            )

            segments = list(segments)

        transcription_time = (
            perf_counter() - transcription_start
        )

        text = " ".join(
            segment.text.strip()
            for segment in segments
        ).strip()

        total_time = perf_counter() - request_start

        return {
            "text": text,
            "language": info.language,
            "language_probability": round(
                info.language_probability, 3
            ),
            "device": _device,
            "fallback_used": fallback_used,
            "model_load_time_seconds": round(load_time, 2),
            "transcription_time_seconds": round(
                transcription_time, 2
            ),
            "total_time_seconds": round(total_time, 2)
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Transcription audio avec Faster-Whisper"
    )

    parser.add_argument(
        "audio",
        help="Chemin du fichier audio à transcrire"
    )

    args = parser.parse_args()

    try:
        result = transcribe_audio(args.audio)

        print("\n--- RESULTAT STT ---")
        print("Texte :", result["text"])
        print("Langue détectée :", result["language"])
        print("Confiance langue :", result["language_probability"])
        print("Périphérique :", result["device"])
        print("Fallback CPU :", result["fallback_used"])
        print(
            "Chargement modèle :",
            result["model_load_time_seconds"], "secondes"
        )
        print(
            "Transcription :",
            result["transcription_time_seconds"], "secondes"
        )
        print(
            "Temps total :",
            result["total_time_seconds"], "secondes"
        )

    except Exception as error:
        print("Erreur :", error)
        sys.exit(1)
