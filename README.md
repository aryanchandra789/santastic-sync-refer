# Santastic Sync

> **Live AWS App:** `[TODO: Replace with live AWS Amplify URL — e.g. https://main.<app-id>.amplifyapp.com]`  
> **YouTube Demo:** `[TODO: Replace with YouTube demo URL — e.g. https://youtu.be/<video-id>]`

**A privacy-first, disruption-resilient Secret Santa platform for geographically distributed groups.**

---

## Problem Statement

Running a Secret Santa draw is straightforward until real-world constraints and late dropouts enter the picture. Distributed friend groups need guaranteed valid 1-to-1 pairings across cities and countries under three strict rules—and when a participant drops out *after* assignments have already been viewed, the exchange must recover with minimal disruption **without anyone (including the organizer) ever seeing the secret assignment graph**.

Santastic Sync solves this with a pure-Python deterministic matching and 3-tier dropout-repair engine (`direct_splice` -> `two_edge_swap` -> `bfs_minimal_repair`), gated by an independent deterministic validator before every atomic commit:

1. **No self-assignment.** Nobody can draw themselves.
2. **No directed repeat from last year.** If `A -> B` occurred last year, `A -> B` is prohibited this year (`B -> A` remains allowed). Optional prior-year emails are verified against a backend-only registry.
3. **No same-city pairing.** Giver and recipient cannot share the same normalized `city|country` key (ISO 3166-1 alpha-2).

**Zero-secret privacy boundaries:** The full assignment graph never leaves the backend. Organizers are auto-enrolled as ordinary participants and cannot view other members' assignments, private wishlists/images, or prior-year emails. Reusable invitation links (SHA-256 hashed at rest) expire automatically at draw time, and infeasible draws surface zero-secret diagnostics for human recovery decisions—never automatic rule waivers.

---

## AWS Architecture Summary

Deployed via AWS SAM (`infra/template.yaml`) with CloudFormation-enforced **Asia-region** hosting (`ap-*`, Locked Decision `D-033`) and AWS Amplify Hosting (`amplify.yml`, `amplify.jsonc`).

```mermaid
flowchart LR
    Browser["Browser (React + TS + Tailwind)"] --> Amplify["AWS Amplify Hosting"]
    Browser --> Cognito["Amazon Cognito User Pool"]
    Browser -- "Bearer JWT (RS256)" --> APIGW["API Gateway HTTP API\n(Cognito JWT Authorizer)"]
    Cognito -. "JWKS / Token Validation" .-> APIGW
    APIGW --> Lambda["AWS Lambda (Python 3.12)\nFastAPI + Mangum"]
    Lambda --> DDB[("Amazon DynamoDB\n11 Tables (10 Core + WishlistImages)\nPITR + SSE + TTL")]
```

| Service | Role & Implementation Details |
| --- | --- |
| **AWS Amplify** | Hosts the React + TypeScript + Tailwind static SPA (`amplify.yml`, `appRoot: frontend`, `dist` output) with strict security headers (`X-Frame-Options: DENY`, `nosniff`, `no-referrer`) and SPA deep-link rewrites (`amplify.jsonc` / `frontend/public/_redirects`) for `/join/<token>` and `/events/*`. |
| **Amazon Cognito** | Manages email sign-up, verification, password recovery, and SRP/password + refresh auth (`8h` standard session in `sessionStorage`; optional `14d` Remember Me via `REFRESH_TOKEN_AUTH`). Backend verifies RS256 JWKS, rotates server-side `active_session_jti`, and revokes sessions immediately via `POST /auth/logout` + Cognito `GlobalSignOut`. |
| **Amazon API Gateway (HTTP API)** | Enforces `CognitoJwtAuthorizer` at the edge on all protected routes and strict CORS allowlisting to the Amplify origin. Only `/health`, `/auth/config`, `GET /invitations/{token}` preview, and `OPTIONS` preflight are public. |
| **AWS Lambda (FastAPI + Mangum)** | Python 3.12 (`512 MB`, `28s` timeout) running FastAPI via `backend/lambda_handler.py` (`Mangum`). Executes the pure-Python assignment/repair engine (`backend/assignment_and_repair_engine.py`) and independent validator (`backend/app/domain/validator.py`) with least-privilege per-table IAM policies and 30-day redacted CloudWatch logs. |
| **Amazon DynamoDB (11 Tables)** | `PAY_PER_REQUEST`, Point-in-Time Recovery (PITR), and SSE enabled on all tables. **10 core domain tables** (`Users`, `Events`, `EventParticipants`, `PriorYearParticipantEmails`, `Wishlists`, `AssignmentVersions`, `Assignments`, `RecoveryCases`, `Invitations`, `Notifications`) plus **`WishlistImages`** (240 KB chunked items supporting up to 2 MB private uploads within DynamoDB's 400 KB item cap). 1-year TTL enabled on `Assignments` and `PriorYearParticipantEmails`; two-phase atomic publication via `TransactWriteItems`. |

---

## Local & AWS Deployment Instructions

### Local Development

Prerequisites: Python 3.12+, Node.js 20+, and (optionally) Docker Desktop for local DynamoDB wire-protocol storage via ExtendDB.

```powershell
# 1. Create backend virtualenv & install dev dependencies
python -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt

# 2. Install frontend dependencies
npm --prefix frontend install

# 3. Start production-mode local stack (FastAPI :8000 + compiled Vite preview :5173)
# Default (zero-daemon SQLite):
powershell -ExecutionPolicy Bypass -File .\scripts\start-local.ps1

# Or with local ExtendDB (DynamoDB wire protocol on http://127.0.0.1:18080):
powershell -ExecutionPolicy Bypass -File .\scripts\start-local.ps1 -DbBackend extenddb
```

To run the full portable Docker stack (`ExtendDB` + containerized `FastAPI`):

```powershell
$env:JWT_SECRET = "<at-least-32-random-characters>"
docker compose -f infra\docker-compose.yml up --build -d
backend\.venv\Scripts\python.exe backend\scripts\init_dynamodb.py
```

### AWS Production Deployment (SAM + Amplify)

Prerequisites: AWS CLI v2 (`aws configure`), AWS SAM CLI, and Python 3.12+.

#### 1. Deploy Backend & Data Stack (Asia AWS Region)

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\deploy-aws.ps1 `
  -Region ap-south-1 `
  -EnvironmentName prod `
  -AllowedOrigins "https://main.YOUR_AMPLIFY_APP_ID.amplifyapp.com"
```

`scripts/deploy-aws.ps1` validates the Asia region rule (`ap-*`), stages clean runtime files, runs `sam validate` / `sam build` / `sam deploy`, and prints four stack outputs: `ApiEndpoint`, `AwsRegion`, `CognitoUserPoolId`, and `CognitoAppClientId`. *(If deploying before your Amplify URL exists, deploy once with a temporary origin, connect Amplify below, then re-run `deploy-aws.ps1` with your exact Amplify origin to lock CORS.)*

#### 2. Deploy Frontend on AWS Amplify Hosting

1. Connect the repository in **AWS Amplify Console** (same Asia region); Amplify auto-detects `amplify.yml` (`appRoot: frontend`, `npm ci`, `npm run build`, output `dist`).
2. Configure **Hosting -> Environment variables** from the SAM outputs:
   - `VITE_API_BASE_URL` = `<ApiEndpoint>`
   - `VITE_AUTH_MODE` = `cognito`
   - `VITE_COGNITO_REGION` = `<AwsRegion>`
   - `VITE_COGNITO_USER_POOL_ID` = `<CognitoUserPoolId>`
   - `VITE_COGNITO_APP_CLIENT_ID` = `<CognitoAppClientId>`
3. Ensure the SPA rewrite rule (`200 Rewrite` -> `/index.html`) is active so direct `/join/<token>` and `/events/*` routes resolve cleanly.

#### 3. Backend-Only Operational Utilities (Optional)

```powershell
# Import prior-year participant emails into the private registry (first-year migration)
backend\.venv\Scripts\python.exe backend\scripts\import_prior_year_emails.py --file path\to\prior_year_emails.txt

# Export and SHA-256 verify a full DynamoDB snapshot (D-034)
backend\.venv\Scripts\python.exe backend\scripts\backup_restore_dynamodb.py export --output backups\snapshot.json
backend\.venv\Scripts\python.exe backend\scripts\backup_restore_dynamodb.py verify --input backups\snapshot.json
```

---

## Test Verification Results

Verified locally on **2026-12-20**:

| Verification Check | Command | Result |
| --- | --- | --- |
| **Backend Pytest Suite** | `backend\.venv\Scripts\python.exe -m pytest backend\tests -v` | **13 / 13 passed** (`5.54s`) |
| **Frontend Typecheck & Production Build** | `npm --prefix frontend run build` (`tsc -b && vite build`) | **Passed** (`1,618` modules, `dist/assets/index-*.js` `119.78 kB` gzip, `7.78s`) |

**Backend test coverage summary (`backend/tests/test_santastic_sync.py`):**
- Independent validator enforcement of all 3 locked rules (including allowing reciprocal pairs and reversed prior-year edges) and international `city|country` normalization.
- Privacy boundary enforcement (organizer zero-secret isolation, own-assignment scoping, private wishlist & dynamic image access revocation after reassignment).
- Reusable invitation redemption, duplicate-join rejection (`ALREADY_JOINED`), and immediate draw-time invitation expiration (`INVITATION_EXPIRED`) across SQLite and DynamoDB adapters.
- Infeasible draw diagnostics and post-draw dropout recovery (`direct_splice` / human add-participant recovery), multi-event isolation, and optimistic version locking.
- Minimal-disruption notifications scoped strictly to affected givers with zero sensitive data in logs or notifications.
- AWS Lambda Mangum handler processing API Gateway HTTP API v2 payloads.
- Single-session `jti` rotation, 8-hour vs. 14-day Remember Me TTLs, server-side logout revocation, and Cognito RS256 JWKS verification.
- Multi-chunk DynamoDB wishlist image persistence (1.25 MB upload verified under DynamoDB's 400 KB item cap), Asia-region production config guard, and ExtendDB local 11-table + TTL schema initialization.

---

## Documentation Map

See [AGENTS.md](AGENTS.md) for operating rules and non-negotiable privacy invariants.

| Document | Purpose |
| --- | --- |
| [docs/PRODUCT_SPEC.md](docs/PRODUCT_SPEC.md) | Product scope and V1/V2 boundaries |
| [docs/BUSINESS_RULES.md](docs/BUSINESS_RULES.md) | Locked assignment, draw, and recovery rules |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | System architecture and portability design |
| [docs/DATA_MODEL.md](docs/DATA_MODEL.md) | Logical entities, DynamoDB design, and privacy tiers |
| [docs/API_SPEC.md](docs/API_SPEC.md) | REST API contract |
| [docs/ASSIGNMENT_ENGINE_CONTRACT.md](docs/ASSIGNMENT_ENGINE_CONTRACT.md) | Pure-Python matching & dropout-repair engine boundary |
| [docs/SECURITY_PRIVACY.md](docs/SECURITY_PRIVACY.md) | Auth, single-session revocation, and privacy invariants |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | AWS SAM, Amplify, portability, and AWS Free Tier caveats |
| [docs/TESTING.md](docs/TESTING.md) | Test strategy and verification matrix |
| [docs/DECISIONS.md](docs/DECISIONS.md) | Locked, proposed, and open product decisions |
| [docs/STATUS.md](docs/STATUS.md) & [docs/PROGRESS_LOG.md](docs/PROGRESS_LOG.md) | Current status and dated engineering log |
