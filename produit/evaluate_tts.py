"""Local Pocket TTS benchmark: latency and generated WAV properties.

Pronunciation quality is not measured by this script; human listening is required.
Example: python -m produit.evaluate_tts --output produit/benchmarks/tts_results.csv
"""

import argparse
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import soundfile as sf

from produit.tts import generate_speech

DEFAULT_CASES = Path(__file__).parent / "benchmarks" / "tts_cases.csv"
REQUIRED_COLUMNS = {"id", "language", "text"}


def run(cases_path: Path, output_path: Path) -> list[dict[str, object]]:
    with cases_path.open("r", encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        if not REQUIRED_COLUMNS.issubset(reader.fieldnames or []):
            raise ValueError("CSV must contain id, language, and text columns.")
        cases = list(reader)

    if not cases:
        raise ValueError("The CSV contains no synthesis cases.")

    seen_languages: set[str] = set()
    results: list[dict[str, object]] = []

    with TemporaryDirectory(prefix="dalila-tts-bench-") as temp_dir:
        for index, case in enumerate(cases):
            language = (case["language"] or "").strip().lower()
            text = case["text"] or ""
            first_for_language = language not in seen_languages
            seen_languages.add(language)
            audio_path = Path(temp_dir) / f"case-{index}.wav"
            started = perf_counter()

            result: dict[str, object] = {
                "id": case["id"],
                "language": language,
                "text_characters": len(text),
                "first_call_for_language": first_for_language,
            }

            try:
                generate_speech(text, str(audio_path), language)
                elapsed = perf_counter() - started
                info = sf.info(str(audio_path))
                result.update({
                    "status": "ok",
                    "generation_seconds": round(elapsed, 4),
                    "audio_seconds": round(info.duration, 4),
                    "sample_rate": info.samplerate,
                    "channels": info.channels,
                    "file_bytes": audio_path.stat().st_size,
                    "audio_seconds_per_generation_second": (
                        round(info.duration / elapsed, 4) if elapsed else ""
                    ),
                    "error": "",
                })
            except Exception as error:
                result.update({
                    "status": "error",
                    "generation_seconds": round(perf_counter() - started, 4),
                    "audio_seconds": "",
                    "sample_rate": "",
                    "channels": "",
                    "file_bytes": "",
                    "audio_seconds_per_generation_second": "",
                    "error": f"{type(error).__name__}: {error}",
                })
            results.append(result)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    columns = [
        "id", "language", "text_characters", "first_call_for_language",
        "status", "generation_seconds", "audio_seconds", "sample_rate",
        "channels", "file_bytes", "audio_seconds_per_generation_second",
        "error",
    ]
    with output_path.open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=columns)
        writer.writeheader()
        writer.writerows(results)
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES)
    parser.add_argument(
        "--output", type=Path,
        default=Path(__file__).parent / "benchmarks" / "tts_results.csv",
    )
    args = parser.parse_args()

    for result in run(args.cases, args.output):
        print(
            f"{result['id']}: {result['status']} "
            f"latency={result['generation_seconds']} s "
            f"duration={result['audio_seconds']} s"
        )
    print(f"Results: {args.output}")


if __name__ == "__main__":
    main()
