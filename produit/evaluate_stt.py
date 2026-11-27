
import csv
from pathlib import Path
from jiwer import wer, cer

from produit.stt import transcribe_audio


BASE_DIR = Path(__file__).parent
AUDIO_DIR = BASE_DIR / "audio_tests"

REFERENCE_FILE = AUDIO_DIR / "reference_sentences.csv"
OUTPUT_FILE = AUDIO_DIR / "evaluation_stt.csv"


def normalize_text(text):
    """Normalisation minimale pour comparer les textes."""
    return " ".join(text.strip().split())


def main():
    results = []

    with open(REFERENCE_FILE, "r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)

        required_columns = {
            "file", "lang", "expected_stt_lang", "expected_text"
        }

        if not required_columns.issubset(reader.fieldnames or []):
            raise ValueError("Colonnes manquantes dans reference_sentences.csv")

        references = list(reader)

    for reference in references:
        audio_path = AUDIO_DIR / reference["file"]

        print(f"\nÉvaluation : {reference['file']}")

        if not audio_path.is_file():
            print("Fichier audio introuvable, ignoré.")
            continue

        expected_text = normalize_text(reference["expected_text"])

        if not expected_text:
            print("Référence vide, ignorée.")
            continue

        prediction = transcribe_audio(audio_path)
        predicted_text = normalize_text(prediction["text"])

        word_error = wer(expected_text, predicted_text)
        char_error = cer(expected_text, predicted_text)

        language_correct = (
            prediction["language"] == reference["expected_stt_lang"]
        )

        result = {
            "file": reference["file"],
            "language": reference["lang"],
            "expected_stt_lang": reference["expected_stt_lang"],
            "detected_language": prediction["language"],
            "language_correct": language_correct,
            "wer": round(word_error, 4),
            "cer": round(char_error, 4),
            "device": prediction["device"],
            "fallback_used": prediction["fallback_used"],
            "transcription_time_seconds":
                prediction["transcription_time_seconds"],
            "reference_text": expected_text,
            "predicted_text": predicted_text,
        }

        results.append(result)

        print("Langue attendue :", reference["expected_stt_lang"])
        print("Langue détectée :", prediction["language"])
        print("WER :", round(word_error, 4))
        print("CER :", round(char_error, 4))
        print("Transcription :", predicted_text)

    if not results:
        raise RuntimeError("Aucun fichier audio n'a été évalué.")

    fieldnames = list(results[0].keys())

    with open(OUTPUT_FILE, "w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)

    average_wer = sum(r["wer"] for r in results) / len(results)
    average_cer = sum(r["cer"] for r in results) / len(results)
    language_accuracy = (
        sum(r["language_correct"] for r in results) / len(results)
    )

    print("\n========== RÉSULTATS GLOBAUX ==========")
    print("Fichiers évalués :", len(results))
    print("WER moyen :", round(average_wer, 4))
    print("CER moyen :", round(average_cer, 4))
    print("Exactitude détection langue :", round(language_accuracy * 100, 2), "%")
    print("Résultats enregistrés dans :", OUTPUT_FILE)


if __name__ == "__main__":
    main()
