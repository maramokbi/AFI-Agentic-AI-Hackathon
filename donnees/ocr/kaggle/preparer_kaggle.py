"""Prépare le dossier à envoyer sur Kaggle (dataset privé) pour faire l'OCR sur GPU.

    python donnees/ocr/kaggle/preparer_kaggle.py              # tous les PDF
    python donnees/ocr/kaggle/preparer_kaggle.py --nouveaux  # seulement ceux sans OCR (pas de dossier JSON)
    → donnees/sortie_ocr/kaggle/dalila-ocr.zip  (PDF + code OCR + config)

Sur Kaggle : New Dataset (PRIVÉ) avec ce zip, puis importer ocr_kaggle.ipynb, ajouter le dataset,
GPU T4 + Internet activés, Run All. Télécharger sortie_json.zip, le dézipper dans
donnees/sortie_ocr/json/ puis :  python -m donnees.ocr.ocr_pdf charger
"""
import hashlib
import sys
import zipfile
from pathlib import Path

RACINE = Path(__file__).resolve().parents[3]
SORTIE = RACINE / "donnees" / "sortie_ocr" / "kaggle" / "dalila-ocr.zip"
FICHIERS = ["config.yaml", "donnees/__init__.py", "donnees/reglages.py", "donnees/documents.py",
            "donnees/ocr/__init__.py", "donnees/ocr/moteur.py", "donnees/ocr/ocr_pdf.py"]

SORTIE.parent.mkdir(parents=True, exist_ok=True)
with zipfile.ZipFile(SORTIE, "w", zipfile.ZIP_STORED) as z:  # PDF déjà compressés
    for f in FICHIERS:
        z.write(RACINE / f, f)
    pdfs = [p for p in sorted((RACINE / "donnees" / "pdf").rglob("*.pdf")) if "_corbeille" not in p.parts]
    if "--nouveaux" in sys.argv:  # même empreinte que donnees.documents.empreinte_fichier (sha256[:16])
        faits = {d.name for d in (RACINE / "donnees" / "sortie_ocr" / "json").glob("*") if d.is_dir()}
        pdfs = [p for p in pdfs if hashlib.sha256(p.read_bytes()).hexdigest()[:16] not in faits]
    for pdf in pdfs:
        z.write(pdf, pdf.relative_to(RACINE).as_posix())
print(f"{len(pdfs)} PDF -> {SORTIE} ({SORTIE.stat().st_size / 2**20:.0f} Mo)")
