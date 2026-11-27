# Fin de P2 après l'OCR : découpage, règles, traduction, vecteurs bge-m3, contrôles, tests.
#   powershell -ExecutionPolicy Bypass -File donnees\finir_index.ps1
$ErrorActionPreference = "Continue"
Set-Location (Resolve-Path "$PSScriptRoot\..")
$env:PYTHONIOENCODING = "utf8"
$env:PYTHONUNBUFFERED = "1"
$env:HF_HUB_DISABLE_SYMLINKS_WARNING = "1"
$journal = "donnees\sortie_ocr\finir_index.log"
function Lancer($commande) { cmd /c "$commande 2>&1" | ForEach-Object { $_; Add-Content -Path $journal -Value $_ -Encoding utf8 } }

docker desktop start *> $null
for ($i = 0; $i -lt 60; $i++) { docker info *> $null; if ($LASTEXITCODE -eq 0) { break }; Start-Sleep 5 }
docker compose up -d --wait *> $null
Lancer ".venv\Scripts\python.exe -m donnees.pipeline decoupage regles traduction indexation verifier"
Lancer ".venv\Scripts\python.exe -m pytest -q tests"
Add-Content -Path $journal -Value "P2 INDEX TERMINE" -Encoding utf8
Write-Host "Terminé." -ForegroundColor Green
