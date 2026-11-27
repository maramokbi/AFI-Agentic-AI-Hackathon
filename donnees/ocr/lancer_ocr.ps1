# OCR complet sur un PC sans GPU, en économisant la RAM :
#   1. installe PaddleOCR si besoin
#   2. OCR de tous les PDF de donnees/pdf (sans la base : Docker peut rester arrêté)
#   3. redémarre Docker + Postgres, charge les pages dans la base, découpe et indexe
# Relançable : les pages déjà faites ne sont pas refaites.
#   powershell -ExecutionPolicy Bypass -File donnees\ocr\lancer_ocr.ps1

$ErrorActionPreference = "Continue"
$racine = Resolve-Path "$PSScriptRoot\..\.."
Set-Location $racine
$env:PYTHONIOENCODING = "utf8"
$env:PYTHONUNBUFFERED = "1"
$env:PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK = "True"
# cmd /c fusionne stderr : PowerShell n'affiche plus les messages d'info en rouge ; journal en UTF-8
function Lancer($commande) { cmd /c "$commande 2>&1" | ForEach-Object { $_; Add-Content -Path $journal -Value $_ -Encoding utf8 } }
$journal = "donnees\sortie_ocr\ocr.log"
New-Item -ItemType Directory -Force "donnees\sortie_ocr" | Out-Null

Write-Host "== 1/3 Installation de PaddleOCR" -ForegroundColor Cyan
& .venv-ocr\Scripts\python.exe -c "import paddleocr" 2>$null
if ($LASTEXITCODE -ne 0) {
    & .venv-ocr\Scripts\python.exe -m pip install --disable-pip-version-check "paddleocr[doc-parser]" pymupdf pyyaml "psycopg[binary]" pgvector
}

Write-Host "== 2/3 OCR de tous les PDF (long : laissez cette fenêtre ouverte)" -ForegroundColor Cyan
Lancer ".venv-ocr\Scripts\python.exe -m donnees.ocr.ocr_pdf dossier donnees\pdf"
if ($LASTEXITCODE -ne 0) { Write-Host "OCR interrompu : relancez ce script, il reprendra." -ForegroundColor Red; Read-Host "Entrée pour fermer"; exit 1 }

Write-Host "== 3/3 Chargement dans la base" -ForegroundColor Cyan
docker desktop start
for ($i = 0; $i -lt 60; $i++) { docker info *> $null; if ($LASTEXITCODE -eq 0) { break }; Start-Sleep 5 }
docker compose up -d --wait
Lancer ".venv-ocr\Scripts\python.exe -m donnees.ocr.ocr_pdf charger"
Lancer ".venv\Scripts\python.exe -m donnees.pipeline apres-ocr"

Write-Host "Terminé. Vérifiez les pages jaunes dans l'admin (PDF & OCR)." -ForegroundColor Green
Read-Host "Entrée pour fermer"
