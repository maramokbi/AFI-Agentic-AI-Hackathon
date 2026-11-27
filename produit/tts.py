from pathlib import Path
import threading

import soundfile as sf
from pocket_tts import TTSModel


class DalilaTTS:
    VOICES = {
        "fr": ("french", "estelle"),
        "français": ("french", "estelle"),
        "french": ("french", "estelle"),
        "en": ("english", "eve"),
        "anglais": ("english", "eve"),
        "english": ("english", "eve"),
    }

    def __init__(self):
        self.engines = {}
        self.lock = threading.Lock()

    def generate(self, text: str, output_path: str, language: str = "fr") -> str:
        text = text.strip()

        if not text:
            raise ValueError("Le texte à prononcer est vide.")

        language = language.lower().strip()

        if language not in self.VOICES:
            raise ValueError(f"Langue non prise en charge : {language}")

        model_language, voice_name = self.VOICES[language]

        with self.lock:
            if model_language not in self.engines:
                model = TTSModel.load_model(language=model_language)
                voice_state = model.get_state_for_audio_prompt(voice_name)

                self.engines[model_language] = (model, voice_state)

            model, voice_state = self.engines[model_language]

            audio = model.generate_audio(
                voice_state,
                text,
                copy_state=True
            )

        audio_array = audio.squeeze().cpu().numpy()

        output = Path(output_path)
        output.parent.mkdir(parents=True, exist_ok=True)

        sf.write(str(output), audio_array, model.sample_rate)

        return str(output)


_engine = None


def get_tts_engine():
    global _engine

    if _engine is None:
        _engine = DalilaTTS()

    return _engine


def generate_speech(
    text: str,
    output_path: str,
    language: str = "fr"
) -> str:
    return get_tts_engine().generate(text, output_path, language)