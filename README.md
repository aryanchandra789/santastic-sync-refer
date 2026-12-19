# Santastic Sync

**A privacy-first, disruption-resilient Secret Santa platform for people in different cities and countries.**

> Run a Christmas gift exchange for friends in different cities. Set a budget, let people share a wishlist privately, and tell each person who they drew. The hard part is making a valid draw when some pairs are off-limits, then handling a late dropout without revealing the assignments.

## The problem

A basic Secret Santa draw is easy when every participant is available and every pairing is allowed. Real exchanges have constraints: nobody should draw themselves, a giver should not repeat the same directed pairing from last year, and participants in the same city should not be paired. The situation becomes harder when somebody withdraws after assignments have been released.

The product must recover from that disruption without exposing the secret assignment graph.

## Product solution

Santastic Sync provides:
- Multiple independent Secret Santa events.
- Event budgets (one ISO 4217 currency per event, shipping excluded) and a registration close date.
- Organizer auto-enrollment with strict zero-secret boundaries.
- Single-use invitation links (SHA-256 hashed at rest) that expire automatically when the draw runs.
- Private participant wishlists with optional authenticated owner-uploaded images and first-letter fallbacks.
- Three deterministic assignment restrictions checked by both the assignment engine and an independent deterministic validator.
- Private assignment reveal featuring a laughing Santa animation with reduced-motion support.
- Post-draw immediate self-withdrawal and minimum-disruption reassignment without exposing the assignment graph.
- Deterministic zero-secret infeasibility diagnostics and approved human operational recovery actions.
- Single-session authentication security with server-side session rotation and immediate logout revocation.

**Core philosophy:** Deterministic algorithms guarantee assignment correctness; humans retain control of operational decisions.

## Baseline assignment rules

1. No self-assignment.
2. If A gave a gift to B last year (`A -> B`), `A -> B` is prohibited this year; `B -> A` is allowed.
3. A giver and recipient cannot have the same normalized city-and-country identity (`city_lower|country_lower` using ISO 3166-1 alpha-2).

There are no other assignment restrictions in V1. Reciprocal assignments are not independently prohibited, and no demo or sample data is bundled or pre-seeded.

## Technology stack

| Layer | Selected technology |
| --- | --- |
| Frontend | React, TypeScript, Tailwind CSS |
| Frontend hosting | AWS Amplify (`amplify.yml` + SPA deep-link routing) |
| Authentication | Amazon Cognito User Pool (RS256 JWKS + single-session enforcement) |
| API | Amazon API Gateway HTTP API (with Cognito JWT Authorizer) |
| Backend | Python, FastAPI |
| Compute | AWS Lambda (via Mangum ASGI adapter) / Portable Docker container |
| Database | Amazon DynamoDB (11-table design with PITR, SSE, and 1-year TTL) |
| Infrastructure | AWS SAM (`infra/template.yaml`) |
| Tests | Pytest |

## Production deployment (AWS SAM + AWS Amplify)

Per Locked Decision `D-033`, deploy into an **AWS region in Asia** (for example `ap-south-1` Mumbai, `ap-southeast-1` Singapore, or `ap-northeast-1` Tokyo). `infra/template.yaml` enforces Asia-region deployment via CloudFormation rules.

### 1. Deploy backend & data stack via AWS SAM

Prerequisites: AWS CLI v2 (`aws configure`), AWS SAM CLI, and Python 3.12+.

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\deploy-aws.ps1 `
  -Region ap-south-1 `
  -EnvironmentName prod `
  -AllowedOrigins "https://main.YOUR_AMPLIFY_APP_ID.amplifyapp.com"
```

*(If creating the stack before your Amplify domain is assigned, deploy once with your temporary origin, connect Amplify in step 2, then re-run `deploy-aws.ps1` with your exact `https://<branch>.<app-id>.amplifyapp.com` URL so CORS is locked strictly to your frontend origin.)*

The deployment outputs four values:
- `ApiEndpoint` (for example `https://xxxxxxxxxx.execute-api.ap-south-1.amazonaws.com`)
- `AwsRegion`
- `CognitoUserPoolId`
- `CognitoAppClientId`

### 2. Deploy frontend via AWS Amplify Hosting

1. Push this repository to your Git provider and connect it in the **AWS Amplify Console** (in your selected Asia AWS region).
2. Amplify automatically detects `amplify.yml` at the repository root (`appRoot: frontend`, `npm ci`, `npm run build`, output `dist`, and security headers).
3. In **Amplify -> Hosting -> Environment variables**, set:
   - `VITE_API_BASE_URL` = `<ApiEndpoint from SAM output>`
   - `VITE_AUTH_MODE` = `cognito`
   - `VITE_COGNITO_REGION` = `<AwsRegion from SAM output>`
   - `VITE_COGNITO_USER_POOL_ID` = `<CognitoUserPoolId from SAM output>`
   - `VITE_COGNITO_APP_CLIENT_ID` = `<CognitoAppClientId from SAM output>`
4. In **Amplify -> Hosting -> Rewrites and redirects**, add the SPA rewrite rule so direct `/join/<token>` invitation links resolve to `index.html`:
   - Source: `</^[^.]+$|\.(?!(css|gif|ico|jpg|js|png|txt|svg|woff|woff2|ttf|map|json|webp)$)([^.]+$)/>`
   - Target: `/index.html`
   - Type: `200 (Rewrite)`

### 3. Optional backend-only operations

- **Import real prior-year participant emails (first-year migration):**
  Draws published in Santastic Sync automatically record active participant emails into the backend-only `PriorYearParticipantEmails` table with a 1-year TTL. If migrating from last year's external exchange, import real prior-year emails server-side (never exposed via API):
  ```powershell
  backend\.venv\Scripts\python.exe backend\scripts\import_prior_year_emails.py --file path\to\prior_year_emails.txt
  ```
- **Export and verify DynamoDB backups (`D-034`):**
  All 11 DynamoDB tables enable Point-in-Time Recovery (PITR). To export a SHA-256 verified archive or rehearse restoration:
  ```powershell
  backend\.venv\Scripts\python.exe backend\scripts\backup_restore_dynamodb.py export --output backups\snapshot.json
  backend\.venv\Scripts\python.exe backend\scripts\backup_restore_dynamodb.py verify --input backups\snapshot.json
  ```

## Portable container & local development

### Portable Docker stack (`ExtendDB` + `FastAPI`)

```powershell
$env:JWT_SECRET = "<at-least-32-random-characters>"
docker compose -f infra\docker-compose.yml up --build -d
backend\.venv\Scripts\python.exe backend\scripts\init_dynamodb.py
```

*(ExtendDB listens on loopback `http://127.0.0.1:18080` using `public.ecr.aws/extenddb/extenddb-dev:latest` and implements the DynamoDB wire protocol with SQLite persistence. To start the local host stack directly against ExtendDB, run `powershell -ExecutionPolicy Bypass -File .\scripts\start-local.ps1 -DbBackend extenddb`.)*

### Local development & verification

```powershell
# Backend virtual environment & dependencies
python -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt

# Run full Pytest suite (rules, privacy, single-session revocation, Cognito RS256, DynamoDB chunking)
backend\.venv\Scripts\python.exe -m pytest backend\tests -v

# Frontend dependencies & production static bundle verification
npm --prefix frontend install
npm --prefix frontend run build

# Start local backend (:8000) and frontend (:5173)
powershell -ExecutionPolicy Bypass -File .\scripts\start-local.ps1
```

## Documentation map

Start with [AGENTS.md](file:///c:/Users/aryan/OneDrive/Downloads/Desktop/santastic-sync/AGENTS.md) before making code or architecture changes.

| Document | Purpose |
| --- | --- |
| `AGENTS.md` | Non-negotiable rules and privacy invariants |
| `docs/PRODUCT_SPEC.md` | Product scope and requirements |
| `docs/USER_FLOWS.md` | Organizer and participant journeys |
| `docs/BUSINESS_RULES.md` | Exact assignment and event rules |
| `docs/ARCHITECTURE.md` | System architecture and portability |
| `docs/TECH_STACK.md` | Technology choices and responsibilities |
| `docs/DATA_MODEL.md` | Logical data entities and privacy classification |
| `docs/API_SPEC.md` | HTTP API contract |
| `docs/ASSIGNMENT_ENGINE_CONTRACT.md` | Pure-Python engine integration boundary |
| `docs/SECURITY_PRIVACY.md` | Single-session access control and privacy invariants |
| `docs/DEPLOYMENT.md` | AWS SAM, Amplify, Docker, and cost caveats |
| `docs/LOCAL_AND_TEAM_RUNBOOK.md` | Step-by-step local & dev-team server runbook |
| `docs/TESTING.md` | Test strategy |
| `docs/DESIGN.md` | Visual palette, typography, and card UX system |
| `docs/DECISIONS.md` | Locked, proposed, and open decisions |
| `docs/STATUS.md` | Current implementation state |
| `docs/PROGRESS_LOG.md` | Dated project activity log |
| `docs/OPEN_QUESTIONS.md` | Remaining operational questions |
| `docs/ACCEPTANCE_CRITERIA.md` | Observable MVP acceptance criteria |
