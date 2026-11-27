# Termine P2 sans surveillance :
#   1. attend la fin du notebook Kaggle (OCR GPU)
#   2. télécharge sortie_json.zip et vérifie la qualité
#   3. si bon : arrête l'OCR local, remplace les JSON, charge en base, découpe, règles, index, contrôles
#      si mauvais : laisse l'OCR local finir (lancer_ocr.ps1 chargera la base à la fin)
#   powershell -ExecutionPolicy Bypass -File donnees\ocr\kaggle\finir_kaggle.ps1

$ErrorActionPreference = "Continue"
Set-Location (Resolve-Path "$PSScriptRoot\..\..\..")
$env:PYTHONIOENCODING = "utf8"
$env:HF_HUB_DISABLE_SYMLINKS_WARNING = "1"
$K = ".venv\Scripts\kaggle.exe"
if (-not $env:KAGGLE_USERNAME) { $env:KAGGLE_USERNAME = (Get-Content .env | Select-String "^KAGGLE_USERNAME=(.+)$").Matches.Groups[1].Value }
if (-not $env:KAGGLE_USERNAME) { throw "Définir KAGGLE_USERNAME dans .env" }
$noyau = "$env:KAGGLE_USERNAME/dalila-ocr-gpu"
$journal = "donnees\sortie_ocr\finir_kaggle.log"
function Note($t) { $l = "$(Get-Date -Format HH:mm) $t"; Write-Host $l -ForegroundColor Cyan; Add-Content $journal $l -Encoding utf8 }
function Lancer($commande) { cmd /c "$commande 2>&1" | ForEach-Object { $_; Add-Content -Path $journal -Value $_ -Encoding utf8 } }

Note "1/3 Attente du notebook Kaggle $noyau"
while ($true) {
    $s = (& $K kernels status $noyau 2>&1 | Select-Object -Last 1) -join ""
    if ($s -match "COMPLETE") { Note "Kaggle terminé"; break }
    if ($s -match "ERROR|CANCEL") { Note "Kaggle en échec ($s) : l'OCR local continue et chargera la base à la fin."; Read-Host "Entrée"; exit 1 }
    Start-Sleep 120
}

Note "2/3 Téléchargement du résultat"
$sortie = "donnees\sortie_ocr\kaggle\output"
New-Item -ItemType Directory -Force $sortie | Out-Null
& $K kernels output $noyau -p $sortie --file-pattern "sortie_json.zip" 2>&1 | Out-Null
if (-not (Test-Path "$sortie\sortie_json.zip")) { & $K kernels output $noyau -p $sortie 2>&1 | Out-Null }
$zip = Get-ChildItem $sortie -Recurse -Filter "sortie_json.zip" | Select-Object -First 1
if (-not $zip) { Note "sortie_json.zip introuvable : l'OCR local continue."; Read-Host "Entrée"; exit 1 }

$verif = & .venv\Scripts\python.exe -c @"
import json, zipfile, statistics, sys
z = zipfile.ZipFile(sys.argv[1]); pages = [json.loads(z.read(n)) for n in z.namelist() if n.endswith('.json')]
ok = [p for p in pages if not p.get('erreur') and len(p.get('texte', '')) > 20]
print(len(pages), len(ok), round(statistics.mean(p['confiance'] for p in ok), 3) if ok else 0)
"@ $zip.FullName
$n, $bons, $conf = $verif -split " "
Note "Kaggle : $n pages, $bons avec du texte, confiance moyenne $conf"
if ([int]$bons -lt 700 -or [double]$conf -lt 0.85) { Note "Qualité insuffisante : l'OCR local continue."; Read-Host "Entrée"; exit 1 }

Note "3/3 Remplacement par le résultat Kaggle et chargement en base"
Get-CimInstance Win32_Process -Filter "name='python.exe'" | Where-Object { $_.CommandLine -like '*ocr_pdf dossier*' } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -Confirm:$false; Note "OCR local arrêté (pid $($_.ProcessId))" }
Expand-Archive -Path $zip.FullName -DestinationPath "donnees\sortie_ocr\json" -Force
docker desktop start *> $null
for ($i = 0; $i -lt 60; $i++) { docker info *> $null; if ($LASTEXITCODE -eq 0) { break }; Start-Sleep 5 }
docker compose up -d --wait *> $null
Lancer ".venv\Scripts\python.exe -m donnees.ocr.ocr_pdf charger"
Lancer ".venv\Scripts\python.exe -m donnees.pipeline apres-ocr"
Lancer ".venv\Scripts\python.exe -m pytest -q tests"
Note "P2 TERMINÉ. Rapport : mesures\donnees_etat.md"
Read-Host "Entrée pour fermer"
