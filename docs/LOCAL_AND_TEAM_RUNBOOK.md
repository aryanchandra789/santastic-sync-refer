# Developer & Team Runbook — Santastic Sync

Step-by-step instructions for setting up, running, inspecting, testing, and stopping **Santastic Sync** across your development team (Windows PowerShell and macOS/Linux Bash/Zsh).

---

## 1. Prerequisites

Every developer machine needs:
- **Python 3.12+** (`python --version`)
- **Node.js 20+ LTS & npm 10+** (`node --version`, `npm --version`)
- **Git** (`git --version`)
- *(Optional, for local ExtendDB / container testing)* **Docker Desktop** (`docker --version`)
- *(Optional, for live AWS deployment)* **AWS CLI v2** and **AWS SAM CLI**

---

## 2. One-Time Project Setup (After Cloning)

Run all commands from the repository root (`santastic-sync/`).

### Step 2.1 — Backend Virtual Environment & Dependencies

**Windows (PowerShell):**
```powershell
python -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install --upgrade pip
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
```

**macOS / Linux (Bash/Zsh):**
```bash
python3 -m venv backend/.venv
backend/.venv/bin/python -m pip install --upgrade pip
backend/.venv/bin/python -m pip install -r backend/requirements-dev.txt
```

### Step 2.2 — Generate Your Local `backend/.env` (Gitignored)

Never commit `backend/.env` or hardcode secrets. Generate a unique 64-character CSPRNG `JWT_SECRET` on each developer machine:

**Windows (PowerShell):**
```powershell
backend\.venv\Scripts\python.exe -c "import pathlib, secrets; pathlib.Path('backend/.env').write_text(f'ENVIRONMENT=production\nDB_BACKEND=sqlite\nAWS_REGION=ap-south-1\nAUTH_MODE=local\nJWT_SECRET={secrets.token_urlsafe(48)}\nJWT_TTL_SECONDS=28800\nALLOWED_ORIGINS=http://127.0.0.1:5173,http://localhost:5173\nMAX_EVENT_PARTICIPANTS=200\nMAX_WISHLIST_IMAGE_BYTES=2097152\nEXPOSE_RECIPIENT_LOCATION=false\n', encoding='utf-8')"
```

**macOS / Linux (Bash/Zsh):**
```bash
backend/.venv/bin/python -c "import pathlib, secrets; pathlib.Path('backend/.env').write_text(f'ENVIRONMENT=production\nDB_BACKEND=sqlite\nAWS_REGION=ap-south-1\nAUTH_MODE=local\nJWT_SECRET={secrets.token_urlsafe(48)}\nJWT_TTL_SECONDS=28800\nALLOWED_ORIGINS=http://127.0.0.1:5173,http://localhost:5173\nMAX_EVENT_PARTICIPANTS=200\nMAX_WISHLIST_IMAGE_BYTES=2097152\nEXPOSE_RECIPIENT_LOCATION=false\n', encoding='utf-8')"
```

*(Tip: Change `ENVIRONMENT=production` to `ENVIRONMENT=development` in `backend/.env` only when you want FastAPI's interactive OpenAPI docs enabled at `http://127.0.0.1:8000/docs`.)*

### Step 2.3 — Frontend Dependencies

```bash
npm --prefix frontend install
```

---

## 3. Running the Servers Locally (Recommended Multi-Terminal Workflow)

Running each process in its own terminal gives your team clear logs and instant `Ctrl + C` shutdown control.

### Terminal 1 — Start the FastAPI Backend (`http://127.0.0.1:8000`)

Always pass `--no-access-log` so Uvicorn does not log raw single-use `/invitations/{token}` URLs (FastAPI's built-in middleware logs redacted operational metrics automatically).

**Windows (PowerShell):**
```powershell
backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --no-access-log
```
*(Add `--reload` during active Python code editing.)*

**macOS / Linux (Bash/Zsh):**
```bash
backend/.venv/bin/python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --no-access-log
```

### Terminal 2 — Start the Frontend (`http://127.0.0.1:5173`)

Choose **either** compiled production preview mode or hot-reload UI development mode (both run on `http://127.0.0.1:5173` and proxy `/api/*` to `http://127.0.0.1:8000`):

- **Option A — Production Build Mode (exact compiled bundle):**
  ```bash
  npm --prefix frontend run build
  npm --prefix frontend run preview
  ```
- **Option B — Active UI Development Mode (Vite HMR hot reload):**
  ```bash
  npm --prefix frontend run dev
  ```

Open **http://127.0.0.1:5173** in your browser.

### Terminal 3 *(Optional)* — Live Read-Only SQLite Database Inspector (`http://127.0.0.1:8085`)

To watch all 11 database tables update live every 1.5 seconds while testing workflows—without exposing any database endpoints on the production API:

**Windows (PowerShell):**
```powershell
backend\.venv\Scripts\python.exe backend\scripts\local_db_inspector.py --port 8085
```

**macOS / Linux (Bash/Zsh):**
```bash
backend/.venv/bin/python backend/scripts/local_db_inspector.py --port 8085
```

Open **http://127.0.0.1:8085** in a second browser tab.

---

## 4. Windows One-Command Shortcut

On Windows PowerShell, you can also run the automated launcher script (creates `.venv` and `backend/.env` if missing, builds `frontend/dist`, and opens separate process windows for the backend on `:8000` and frontend on `:5173`):

```powershell
# Default zero-Docker local mode (SQLite)
powershell -ExecutionPolicy Bypass -File .\scripts\start-local.ps1

# Local ExtendDB mode (starts ExtendDB on 127.0.0.1:18080, initializes 11 tables + TTLs, starts FastAPI + frontend)
powershell -ExecutionPolicy Bypass -File .\scripts\start-local.ps1 -DbBackend extenddb
```

---

## 5. Stopping the Servers

- **If started in terminals (Section 3):** Focus each terminal window and press **`Ctrl + C`**.
- **If started via `start-local.ps1`:** Close the two spawned PowerShell/command windows (`uvicorn` and `npm`), or stop processes listening on ports `8000`, `5173`, and `8085` in PowerShell:
  ```powershell
  foreach ($port in 8000, 5173, 8085) {
      Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue |
          Select-Object -ExpandProperty OwningProcess -Unique |
          ForEach-Object { Stop-Process -Id $_ -Force }
  }
  ```

---

## 6. Testing Multi-Participant Flows Safely (Single-Session Policy)

Because Santastic Sync enforces **strict single-session security** (no multi-account switcher, `sessionStorage` isolation, and server-side token rotation):
- To simulate **two different participants simultaneously** on one developer machine (for example, Organizer in Mumbai and Invitee in London), open **one normal browser window** and **one Incognito/Private window** (or two different browsers such as Chrome and Edge).
- Never sign into the **same** user account in two browsers at once expecting both to stay active—signing in on Browser B intentionally invalidates Browser A's token (`401`).

---

## 7. Running Against ExtendDB & Docker

To test the exact 11-table **Amazon DynamoDB** adapter locally using **ExtendDB** (`public.ecr.aws/extenddb/extenddb-dev:latest` on `127.0.0.1:18080`) instead of SQLite:

### Option A — Full Docker Compose Stack (`ExtendDB` + Containerized `FastAPI`)

```powershell
# 1. Start ExtendDB (:18080) + containerized FastAPI (:8000)
$env:JWT_SECRET = "replace-with-at-least-32-random-characters-for-local-docker"
docker compose -f infra\docker-compose.yml up --build -d

# 2. Initialize the 11 DynamoDB tables and 1-year TTLs on localhost:18080
backend\.venv\Scripts\python.exe backend\scripts\init_dynamodb.py

# 3. Stop containers when finished (preserves extenddb_data volume; add -v to wipe)
docker compose -f infra\docker-compose.yml down
```

### Option B — ExtendDB Container + Host-Native FastAPI & Frontend

```powershell
# 1. Start only the ExtendDB container on 127.0.0.1:18080
docker compose -f infra\docker-compose.yml up -d extenddb

# 2. Initialize the 11 tables and TTLs
backend\.venv\Scripts\python.exe backend\scripts\init_dynamodb.py

# 3. Point backend/.env (or shell env) at ExtendDB:
#    DB_BACKEND=extenddb
#    DYNAMODB_ENDPOINT=http://127.0.0.1:18080
#    AWS_ACCESS_KEY_ID=AKIAIOSFODNN7EXAMPLE
#    AWS_SECRET_ACCESS_KEY=wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY
```

*(On Windows, `powershell -ExecutionPolicy Bypass -File .\scripts\start-local.ps1 -DbBackend extenddb` automates Option B end-to-end.)*

---

## 8. Pre-Commit / CI Verification Checklist

Before pushing changes or deploying, every team member must run:

```powershell
# 1. Full backend test suite (rules, privacy threats, Cognito RS256, single-session, DynamoDB chunking)
backend\.venv\Scripts\python.exe -m pytest backend\tests -v

# 2. Frontend TypeScript strict check + Vite production bundle build
npm --prefix frontend run build
```

Both commands must exit with code `0` and leave zero untracked `.db` files or hardcoded secrets.
