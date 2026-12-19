# Deploys and starts Santastic Sync locally in production mode:
#   - Backend (FastAPI + SQLite or ExtendDB, ENVIRONMENT=production) on http://127.0.0.1:8000
#   - Frontend (compiled Vite production bundle) on http://127.0.0.1:5173
# Usage:
#   powershell -ExecutionPolicy Bypass -File .\scripts\start-local.ps1
#   powershell -ExecutionPolicy Bypass -File .\scripts\start-local.ps1 -DbBackend extenddb
param(
    [ValidateSet('auto', 'sqlite', 'extenddb')]
    [string]$DbBackend = 'auto'
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$py = Join-Path $root 'backend\.venv\Scripts\python.exe'
$envFile = Join-Path $root 'backend\.env'
$composeFile = Join-Path $root 'infra\docker-compose.yml'

if (-not (Test-Path $py)) {
    Write-Host 'Creating backend virtual environment...'
    python -m venv (Join-Path $root 'backend\.venv')
    & $py -m pip install -r (Join-Path $root 'backend\requirements.txt')
}

$useExtendDb = ($DbBackend -eq 'extenddb')
if ($DbBackend -eq 'auto' -and (Test-Path $envFile)) {
    $envText = Get-Content -Path $envFile -Raw
    if ($envText -match '(?m)^\s*DB_BACKEND\s*=\s*extenddb\s*$' -or
        ($envText -match '(?m)^\s*DB_BACKEND\s*=\s*dynamodb\s*$' -and $envText -match '(?m)^\s*(DYNAMODB_ENDPOINT|EXTENDDB_ENDPOINT)\s*=')) {
        $useExtendDb = $true
    }
}

if (-not (Test-Path $envFile)) {
    Write-Host 'Generating local production configuration (backend/.env) with CSPRNG JWT secret...'
    if ($useExtendDb) {
        & $py -c "import pathlib, secrets; p = pathlib.Path(r'$envFile'); s = secrets.token_urlsafe(48); p.write_text(f'ENVIRONMENT=production\nDB_BACKEND=extenddb\nDYNAMODB_ENDPOINT=http://127.0.0.1:18080\nAWS_REGION=ap-south-1\nAWS_ACCESS_KEY_ID=AKIAIOSFODNN7EXAMPLE\nAWS_SECRET_ACCESS_KEY=wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY\nAUTH_MODE=local\nJWT_SECRET={s}\nJWT_TTL_SECONDS=28800\nALLOWED_ORIGINS=http://127.0.0.1:5173,http://localhost:5173\nMAX_EVENT_PARTICIPANTS=200\nMAX_WISHLIST_IMAGE_BYTES=2097152\nEXPOSE_RECIPIENT_LOCATION=false\n', encoding='utf-8')"
    } else {
        & $py -c "import pathlib, secrets; p = pathlib.Path(r'$envFile'); s = secrets.token_urlsafe(48); p.write_text(f'ENVIRONMENT=production\nDB_BACKEND=sqlite\nAWS_REGION=ap-south-1\nAUTH_MODE=local\nJWT_SECRET={s}\nJWT_TTL_SECONDS=28800\nALLOWED_ORIGINS=http://127.0.0.1:5173,http://localhost:5173\nMAX_EVENT_PARTICIPANTS=200\nMAX_WISHLIST_IMAGE_BYTES=2097152\nEXPOSE_RECIPIENT_LOCATION=false\n', encoding='utf-8')"
    }
}

if ($useExtendDb) {
    $env:DB_BACKEND = 'extenddb'
    if (-not $env:DYNAMODB_ENDPOINT) {
        $env:DYNAMODB_ENDPOINT = 'http://127.0.0.1:18080'
    }
    if (-not $env:AWS_ACCESS_KEY_ID) {
        $env:AWS_ACCESS_KEY_ID = 'AKIAIOSFODNN7EXAMPLE'
    }
    if (-not $env:AWS_SECRET_ACCESS_KEY) {
        $env:AWS_SECRET_ACCESS_KEY = 'wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY'
    }

    Write-Host 'Starting local ExtendDB container (127.0.0.1:18080)...'
    docker compose -f $composeFile up -d extenddb
    if ($LASTEXITCODE -ne 0) {
        throw 'Failed to start ExtendDB container. Ensure Docker Desktop is running.'
    }

    Write-Host 'Initializing 11 DynamoDB tables and TTLs in ExtendDB...'
    & $py (Join-Path $root 'backend\scripts\init_dynamodb.py') --endpoint $env:DYNAMODB_ENDPOINT --wait-seconds 30
    if ($LASTEXITCODE -ne 0) {
        throw 'Failed to initialize DynamoDB tables in ExtendDB.'
    }
} elseif ($DbBackend -eq 'sqlite') {
    $env:DB_BACKEND = 'sqlite'
}

if (-not (Test-Path (Join-Path $root 'frontend\node_modules'))) {
    Write-Host 'Installing frontend dependencies...'
    npm --prefix (Join-Path $root 'frontend') install
}

Write-Host 'Building production frontend bundle (frontend/dist)...'
npm --prefix (Join-Path $root 'frontend') run build

$backendLabel = if ($useExtendDb) { "ExtendDB ($($env:DYNAMODB_ENDPOINT))" } else { 'SQLite' }
Write-Host "Starting production FastAPI backend ($backendLabel) on http://127.0.0.1:8000 ..."
Start-Process -FilePath $py -ArgumentList '-m','uvicorn','app.main:app','--host','127.0.0.1','--port','8000','--no-access-log' -WorkingDirectory (Join-Path $root 'backend')

Write-Host 'Starting production frontend server on http://127.0.0.1:5173 ...'
Start-Process -FilePath 'npm.cmd' -ArgumentList '--prefix',(Join-Path $root 'frontend'),'run','preview'

Write-Host ''
Write-Host "Santastic Sync is running locally in production mode ($backendLabel): http://127.0.0.1:5173"
