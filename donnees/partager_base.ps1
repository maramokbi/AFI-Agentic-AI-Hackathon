# Partager la base Dalila (schéma dalila : zones, lots, pages OCR, passages + vecteurs, règles)
# sans refaire l'OCR ni les vecteurs. Le schéma dalila ne contient aucun nom de promoteur.
#
#   Sur le PC qui a la base :   powershell -ExecutionPolicy Bypass -File donnees\partager_base.ps1 exporter
#      -> donnees\base\dalila_base.dump  (versionné dans le dépôt PRIVÉ ; aucun nom de promoteur dedans)
#   Chez un coéquipier :        docker compose up -d
#                               powershell -ExecutionPolicy Bypass -File donnees\partager_base.ps1 importer
param([Parameter(Mandatory)][ValidateSet("exporter", "importer")] [string]$Action,
      [string]$Fichier = "donnees\base\dalila_base.dump")

$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
$conteneur = "dalila-postgres"
$utilisateur = "dalila"; $base = "dalila"
if (Test-Path .env) {
    Get-Content .env | Where-Object { $_ -match "^\s*(DB_USER|DB_NAME)\s*=\s*(.+)$" } | ForEach-Object {
        if ($Matches[1] -eq "DB_USER") { $utilisateur = $Matches[2].Trim() } else { $base = $Matches[2].Trim() }
    }
}

if ($Action -eq "exporter") {
    $sortie = $Fichier
    New-Item -ItemType Directory -Force (Split-Path $sortie) | Out-Null
    docker exec $conteneur pg_dump -U $utilisateur -d $base -n dalila -Fc -f /tmp/dalila_base.dump
    if ($LASTEXITCODE) { throw "pg_dump a échoué" }
    docker cp "${conteneur}:/tmp/dalila_base.dump" $sortie
    "Export : $sortie ($([math]::Round((Get-Item $sortie).Length / 1MB, 1)) Mo)"
} else {
    if (-not (Test-Path $Fichier)) { throw "Fichier introuvable : $Fichier" }
    for ($i = 0; $i -lt 30; $i++) { docker exec $conteneur pg_isready -U $utilisateur -d $base *> $null; if (-not $LASTEXITCODE) { break }; Start-Sleep 2 }
    docker cp $Fichier "${conteneur}:/tmp/dalila_base.dump"
    docker exec $conteneur psql -U $utilisateur -d $base -c "CREATE EXTENSION IF NOT EXISTS vector; DROP SCHEMA IF EXISTS dalila CASCADE;"
    docker exec $conteneur pg_restore -U $utilisateur -d $base --no-owner /tmp/dalila_base.dump
    if ($LASTEXITCODE) { throw "pg_restore a échoué" }
    docker exec $conteneur psql -U $utilisateur -d $base -tAc "SELECT 'zones ' || count(*) FROM dalila.zones UNION ALL SELECT 'passages avec vecteur ' || count(*) FROM dalila.chunks WHERE embedding IS NOT NULL"
    "Import terminé. Tester : python -m donnees.recherche `"hauteur maximale`" --zone 932119"
}
