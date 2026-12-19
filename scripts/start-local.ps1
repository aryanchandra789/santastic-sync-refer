# Deploys and starts Santastic Sync locally in production mode:
#   - Backend (FastAPI + multi-table SQLite, ENVIRONMENT=production) on http://127.0.0.1:8000
#   - Frontend (compiled Vite production bundle) on http://127.0.0.1:5173
# Usage: powershell -ExecutionPolicy Bypass -File .\scripts\start-local.ps1
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$py = Join-Path $root 'backend\.venv\Scripts\python.exe'
$envFile = Join-Path $root 'backend\.env'

if (-not (Test-Path $py)) {
    Write-Host 'Creating backend virtual environment...'
    python -m venv (Join-Path $root 'backend\.venv')
    & $py -m pip install -r (Join-Path $root 'backend\requirements.txt')
}

if (-not (Test-Path $envFile)) {
    Write-Host 'Generating local production configuration (backend/.env) with CSPRNG JWT secret...'
    & $py -c "import pathlib, secrets; p = pathlib.Path(r'$envFile'); s = secrets.token_urlsafe(48); p.write_text(f'ENVIRONMENT=production\nDB_BACKEND=sqlite\nAWS_REGION=ap-south-1\nAUTH_MODE=local\nJWT_SECRET={s}\nJWT_TTL_SECONDS=28800\nALLOWED_ORIGINS=http://127.0.0.1:5173,http://localhost:5173\nMAX_EVENT_PARTICIPANTS=200\nMAX_WISHLIST_IMAGE_BYTES=2097152\nEXPOSE_RECIPIENT_LOCATION=false\n', encoding='utf-8')"
}

if (-not (Test-Path (Join-Path $root 'frontend\node_modules'))) {
    Write-Host 'Installing frontend dependencies...'
    npm --prefix (Join-Path $root 'frontend') install
}

Write-Host 'Building production frontend bundle (frontend/dist)...'
npm --prefix (Join-Path $root 'frontend') run build

Write-Host 'Starting production FastAPI backend on http://127.0.0.1:8000 ...'
Start-Process -FilePath $py -ArgumentList '-m','uvicorn','app.main:app','--host','127.0.0.1','--port','8000','--no-access-log' -WorkingDirectory (Join-Path $root 'backend')

Write-Host 'Starting production frontend server on http://127.0.0.1:5173 ...'
Start-Process -FilePath 'npm.cmd' -ArgumentList '--prefix',(Join-Path $root 'frontend'),'run','preview'

Write-Host ''
Write-Host 'Santastic Sync is running locally in production mode: http://127.0.0.1:5173'
