# Lance Vigie en local sous Windows sur http://127.0.0.1:8000 (SQLite, sans Docker). Équivalent de dev.sh.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$env:PYTHONUTF8 = '1'
$py = Join-Path $PSScriptRoot '.venv-local\Scripts\python.exe'

function Assert-LastExit($what) { if ($LASTEXITCODE -ne 0) { throw "$what : échec (code $LASTEXITCODE)" } }

if (-not (Test-Path $py)) {
    python -m venv .venv-local; Assert-LastExit 'Création du venv'
    & $py -m pip install -q -r requirements-dev.txt; Assert-LastExit 'Installation des dépendances Python'
}

$web = Join-Path $PSScriptRoot '..\web'
if (-not (Test-Path (Join-Path $web 'dist\index.html'))) {
    Push-Location $web
    try {
        npm.cmd ci --no-audit --no-fund; Assert-LastExit 'npm ci'
        npm.cmd run build; Assert-LastExit 'Construction du site'
    } finally { Pop-Location }
}

if (-not (Test-Path '.env.dev')) {
    # Secrets générés une fois pour ce poste ; .env.dev n'est jamais versionné.
    $dataKey = & $py -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'; Assert-LastExit 'Génération de la clé'
    $ingest = & $py -c 'import secrets; print(secrets.token_urlsafe(32))'; Assert-LastExit 'Génération du jeton'
    $lines = @(
        'VIGIE_DEV=1'
        'VIGIE_COOKIE_SECURE=0'
        'VIGIE_DATABASE_URL=sqlite:///./vigie-dev.db'
        "VIGIE_DATA_KEY=$dataKey"
        "VIGIE_INGEST_TOKEN=$ingest"
        'VIGIE_SMTP_HOST=127.0.0.1'
        'VIGIE_SMTP_PORT=1025'
        'VIGIE_PUBLIC_URL=http://127.0.0.1:8000'
    )
    [IO.File]::WriteAllLines((Join-Path $PSScriptRoot '.env.dev'), $lines)
}
foreach ($line in [IO.File]::ReadAllLines((Join-Path $PSScriptRoot '.env.dev'))) {
    if ($line -match '^\s*([A-Z_]+)=(.*)$') { Set-Item "env:$($Matches[1])" $Matches[2] }
}

& $py -m app.seed; Assert-LastExit 'Données de démonstration'
Write-Host ''
Write-Host 'Site : http://127.0.0.1:8000   Documentation interactive : http://127.0.0.1:8000/docs   (Ctrl+C pour arrêter)'
& $py -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
