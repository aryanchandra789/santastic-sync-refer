# Progress Log

Append entries in reverse chronological order or chronological order
consistently. Current convention: chronological order.

## 2026-12-18 --- Assignment/repair engine finalized

### Completed

-   Received and documented the finalized pure-Python engine in
    `backend/assignment_and_repair_engine.py`.
-   Aligned `DATA_MODEL.md` and `ASSIGNMENT_ENGINE_CONTRACT.md` with the
    actual public functions, canonical location key, recovery payload,
    wishlist filtering, and hashed invitation helpers.
-   Removed arbitrary custom-exclusion entities and feature assumptions
    from the V1 design; V1 remains limited to the three locked rules.
-   Updated implementation status and open questions.

## 2026-12-17 --- Product and architecture specification

### Completed

-   Captured the Santastic Sync problem statement.
-   Defined the end-to-end event workflow.
-   Confirmed support for multiple independent events.
-   Locked exactly three assignment restrictions:
    1.  No self-assignment.
    2.  No repeat of the same directed giver-to-recipient pairing from
        last year.
    3.  No pairing within the same city and country.
-   Clarified that if A → B occurred last year, A → B is prohibited this
    year but B → A is allowed by the previous-year rule.
-   Selected email as the identifier for the person the participant
    gifted to last year.
-   Confirmed international city/country support.
-   Confirmed post-draw recovery may change already-viewed assignments;
    validity takes priority.
-   Confirmed privacy and mystery must be preserved.
-   Confirmed organizer is also a participant and must not see the
    assignment graph.
-   Confirmed React, TypeScript, Tailwind, Python, FastAPI, Amplify,
    Cognito, API Gateway, Lambda, DynamoDB, and AWS SAM direction.
-   Confirmed manual distribution of invitation links.
-   Deferred anonymous messaging and gift commitment protection to V2.
-   Documented AWS Free Tier caveats with official links.

### Current implementation status

-   No integrated application repository, frontend, backend, or AWS
    deployment exists.
-   Assignment-engine implementation/testing is in progress.
-   Backend integration is pending.

### Next

-   Confirm engine input/output interface.
-   Create repository scaffold.
-   Resolve open implementation decisions.
-   Build authentication and event foundation.
-   Integrate and validate the assignment engine.
-   Complete draw and recovery workflows.

## 2026-12-17 --- Product scope update

### Completed

-   Removed the optional exception-advice capability from product scope
    and aligned the product, architecture, and delivery documentation.

### Decisions

-   Record that the product relies on deterministic diagnostics and
    human operational decisions.

## 2026-12-17 --- Product name update

### Decisions

-   Updated the product name to Santastic Sync throughout the project
    documentation.

## 2026-12-17 --- Visual design direction

### Decisions

-   Set the app-wide color palette, Christmas-inspired typography and
    brand system, and consistent glassmorphic UI direction based on the
    supplied dashboard reference.

## 2026-12-17 --- Participant experience decisions

### Decisions

-   Allow event members to see the display-name roster only for events
    they have joined.
-   Support optional owner-uploaded wishlist item images, with an
    item-title initial as the no-image icon.
-   Use an animated laughing Santa icon for assignment reveal, with a
    reduced-motion alternative.
-   Show safe assignment status notifications in the participant
    dashboard.
-   Require consistent card-based UI across application pages.

## 2026-12-17 --- Product-owner decisions resolved

### Decisions

-   Set one currency per event and exclude shipping from the gift budget.
-   Make registration close date the only V1 event date; omit delivery,
    draw, and exchange dates.
-   Automatically enroll the organizer as a participant.
-   Make invitation links single-use and expire them when the draw is
    performed.
-   Make previous-year recipient email optional and validate supplied
    addresses against a private prior-year participant registry.
-   Collect city and country separately, use ISO 3166-1 alpha-2 country
    codes, and disallow location changes after the draw in V1.
-   Limit withdrawal to the participant themselves and make
    **Withdraw/Drop Out** immediate.
-   Allow human recovery actions to add a participant, postpone, cancel,
    or propose a formally approved waiver; never allow automatic
    waivers or organizer removal of another participant.
-   Retain previous-year recipient emails, the prior-year registry, and
    assignment data for one year while keeping the assignment graph
    backend-only.
-   Select an Asia AWS region, API Gateway HTTP API, and multi-table
    DynamoDB design. Require regular backups/exports and tested
    restoration.
-   Defer the exact post-Free-Tier migration choice between another AWS
    account and a portable server-hosted architecture.
-   Finalize assignment-engine integration documentation against the
    delivered pure-Python implementation.

### Open items

-   Numeric event capacity must be validated against Free Tier limits
    and real workload assumptions.
-   Engine integration details, formal waiver consent/approval,
    detailed DynamoDB schema, exact region, other-data retention,
    backup cadence, and eventual migration route remain open.

## 2026-12-18 --- Full-stack backend, multi-table database, frontend, and local hosting

### Completed

-   Implemented multi-table persistence behind `backend/app/ports/repositories.py` with both a zero-daemon local SQLite adapter (`backend/app/adapters/sqlite_repo.py`) and an AWS DynamoDB / DynamoDB Local adapter (`backend/app/adapters/dynamodb_repo.py` + `backend/scripts/init_dynamodb.py`).
-   Implemented verified JWT identity adapters for both local hosting (`backend/app/adapters/local_auth.py`) and Amazon Cognito RS256 JWKS (`backend/app/adapters/cognito_auth.py`).
-   Integrated `backend/assignment_and_repair_engine.py` through `backend/app/adapters/engine_adapter.py` (enforcing strictly the three V1 baseline rules with zero custom exclusions) and added an independent deterministic validator (`backend/app/domain/validator.py`) plus zero-secret infeasibility diagnostics (`backend/app/domain/diagnostics.py`).
-   Built the FastAPI REST API (`backend/app/main.py`, `backend/app/api/routes_auth.py`, `backend/app/api/routes_events.py`) and Mangum AWS Lambda entry point (`backend/lambda_handler.py`) along with an AWS SAM stack template (`infra/template.yaml`).
-   Built the React + TypeScript + Tailwind CSS frontend (`frontend/`) implementing the locked Evergreen/Leaf/Warm Cream/Cranberry palette, Mountains of Christmas / Fraunces / DM Sans typography, shared glassmorphic card shell, event creation with organizer auto-enrollment, single-use invitation links, private wishlist editor with authenticated private image uploads and first-letter fallbacks, laughing Santa assignment reveal with reduced-motion support, immediate self-withdrawal, and zero-secret organizer operational dashboard.
-   Added local hosting script (`scripts/start-local.ps1`), environment template (`backend/.env.example`), and end-to-end smoke script (`backend/scripts/smoke_e2e.py`).

### Tests

-   `backend\.venv\Scripts\python.exe -m pytest backend\tests -v` — 7/7 test suites passed (independent validator, directional Rule 2 & international Rule 3, privacy boundaries & dynamic wishlist image revocation, infeasible draw & post-draw human recovery loop, multi-event isolation & optimistic version locking, minimal-disruption notification scoping & zero-log leaks, Mangum API Gateway v2 handler).
-   `npm --prefix frontend run build` — TypeScript check (`tsc -b`) and Vite production bundle succeeded cleanly.
-   End-to-end smoke test (`backend/scripts/smoke_e2e.py`) against running FastAPI (`:8000`) and Vite proxy (`:5173`) passed (`draw` -> private assignment reveal -> immediate withdrawal -> `direct_splice` recovery).

### Next

-   Deploy `infra/template.yaml` via AWS SAM in an Asia AWS region and connect Amplify frontend hosting.
-   Benchmark deployed Lambda/DynamoDB event capacity (`OQ-008`, `OQ-021`) and verify backup/restoration.

## 2026-12-18 --- Production hardening: zero demo data, single-session security, Cognito & AWS deployment readiness

### Completed

-   **Removed all demo and test-helper artifacts from production code:** Removed `DEMO_PERSONAS` and the multi-participant testing helper from `frontend/src/pages/AuthPage.tsx`, removed `DEMO_PRIOR_YEAR_EMAILS` and `SEED_DEMO_PRIOR_YEAR_REGISTRY` from `backend/app/domain/services.py` and `backend/app/config.py`, deleted local SQLite `.db` artifacts, removed hardcoded fallback JWT secrets, and added a backend-only administrative CLI (`backend/scripts/import_prior_year_emails.py`) for real prior-year registry imports.
-   **Removed multiple-login / account switching and enforced single-session cybersecurity:** Removed `savedSessions`, `switchSession`, `addAccount`, and top-bar session-switcher controls from `AuthContext.tsx`, `BrandShell.tsx`, and `AuthPage.tsx`; migrated client session storage to single-session `sessionStorage` with automatic purge of legacy `localStorage` keys; added server-side `active_session_jti` rotation (`POST /auth/session`, `POST /auth/login`, `POST /auth/signup`) so signing in invalidates any prior session token; and added immediate server-side `POST /auth/logout` revocation paired with Amazon Cognito `GlobalSignOut`.
-   **Completed end-to-end Amazon Cognito & cross-origin API integration:** Added direct HTTPS Cognito User Pool client (`frontend/src/lib/cognito.ts`) supporting sign-up, email verification code confirmation, sign-in, password reset, and global sign-out without Amplify SDK lock-in; fixed cross-origin URL resolution in `frontend/src/lib/api.ts` for both JSON routes and authenticated private wishlist images; and hardened `backend/app/adapters/cognito_auth.py` with RS256 JWKS verification (including an RFC 8017 §8.2.2 pure-Python fallback for cross-platform Lambda packaging).
-   **Hardened AWS SAM, DynamoDB, Amplify, and Docker deployment artifacts:** Added multi-item 240 KB chunking on `WishlistImages` (`image_id` + `chunk_index`) so up to 2 MB private wishlist uploads respect DynamoDB's 400 KB item size cap; updated `infra/template.yaml` with Asia-region `Rules` enforcement (`D-033`), API Gateway HTTP API `CognitoJwtAuthorizer`, PITR and SSE across all 11 DynamoDB tables, and optional CloudWatch/SNS alarms; added `amplify.yml`, `frontend/public/_redirects`, `backend/Dockerfile`, `infra/docker-compose.yml` (`amazon/dynamodb-local` + containerized API), `scripts/deploy-aws.ps1`, and `backend/scripts/backup_restore_dynamodb.py`.

### Tests

-   `backend\.venv\Scripts\python.exe -m pytest backend\tests -v` — 11/11 suites passed (including zero pre-seeded prior-year emails, single-session rotation & server-side logout revocation, 2048-bit RSA Cognito RS256 JWKS verification, 1.25 MB multi-chunk DynamoDB wishlist image persistence under a strict 400 KB item guard, and Asia-region production config validation).
-   `npm --prefix frontend run build` — TypeScript check and Vite production bundle succeeded cleanly; static scan verified zero demo or multi-login strings in `backend/app`, `frontend/src`, and `frontend/dist`.

### Next

-   Execute `scripts/deploy-aws.ps1` with AWS credentials in the chosen Asia AWS region and connect the repository in AWS Amplify Hosting.

## 2026-12-19 --- Material Design 3 UI enhancements, classic English serif typography, member-first hierarchy, and winter auth backdrop

### Completed

-   **Material Design 3 snowy-white visual system (`frontend/src/index.css`, `frontend/src/components/BrandShell.tsx`):** Migrated the app canvas to snowy white (`#fafbfd`) with M3 tonal elevation surfaces (`#ffffff`, `#f4f7fa`, `#edf2f6`), subtle hairline borders (`#d5dfe4`), muted English pine primary (`#2e5a44`) and soft sage/cranberry tonal containers verified for WCAG AA/AAA contrast, pill buttons, outlined inputs, segmented controls, and primary underline tabs.
-   **Classic English serif typography (`frontend/index.html`, `frontend/src/index.css`):** Replaced decorative/sans fonts with `Playfair Display` (headings, wordmark, focal numerals, assignment reveal) and optical-size `Newsreader` (body, controls, labels) with classic serif fallbacks.
-   **Member-count-first UI/UX content hierarchy (`backend/app/domain/services.py`, `frontend/src/types.ts`, `DashboardPage.tsx`, `EventWorkspacePage.tsx`):** Added `active_participant_count` to event summary responses (`GET /events` and write endpoints) and redesigned dashboard event cards and the event workspace header so active member count is the focal metric while gift budget and registration close date appear cleanly as secondary metadata. Surfaced the event grid above the fold on the dashboard and placed the quick invitation input in an understated utility strip below.
-   **Sign In / Sign Up winter scene backdrop (`frontend/src/components/AuthWinterBackdrop.tsx`, `frontend/src/pages/AuthPage.tsx`):** Created a responsive, reduced-motion-safe pure SVG/CSS winter backdrop featuring accumulated snowdrifts at the bottom, half-visible snow-dusted Christmas trees peeking in from the left and right sides, and wrapped gifts settled into the snow beneath each tree behind the elevated authentication card.
-   **Documentation updated:** Aligned `docs/DESIGN.md`, `docs/STATUS.md`, and `docs/PROGRESS_LOG.md` with the product owner's latest UI/UX direction.

### Tests

-   `backend\.venv\Scripts\python.exe -m pytest backend\tests -v` — 11/11 suites passed, including new assertions verifying per-event `active_participant_count` in `GET /api/v1/events`.
-   `npm --prefix frontend run build` — TypeScript check (`tsc -b`) and Vite production bundle completed cleanly.

## 2026-12-19 --- Second UI pass: Bellefair & EB Garamond, contextual post-login backdrops, glassmorphism, skeletons, transitions, and larger buttons

### Completed

-   **Contextual post-sign-in winter backdrops (`frontend/src/components/ContextualWinterBackdrop.tsx`):** Added whisper-subtle, context-aware SVG backdrops across all post-login pages—reindeer silhouettes with no gifts before draw, a subtle classic Santa silhouette on the assignment reveal tab, a cozy candle lantern & scroll on the wishlist tab, cross-city starlight skyline on the dashboard, holly & compass motifs on event creation, and a wax-sealed envelope on invitation join.
-   **Typography updated (`frontend/index.html`, `frontend/src/index.css`):** Switched headings and wordmark to **Bellefair** (native weight `400`, no faux-bold) and body/UI text to **EB Garamond**.
-   **Glassmorphic surfaces (`frontend/src/index.css`, `BrandShell.tsx`, `AuthPage.tsx`, all workspace pages):** Applied frosted snowy-white glassmorphism (`backdrop-filter: blur(16–20px)`, crisp specular highlights, preserved AA/AAA contrast) across cards, headers, nested panels, and the Sign In / Sign Up card over its winter scene.
-   **Loading skeletons & subtle transitions (`frontend/src/components/LoadingSkeletons.tsx`, `index.css`, `App.tsx`):** Replaced plain loading text with frosted shimmer skeletons (`SessionSkeleton`, `DashboardEventsSkeleton`, `EventWorkspaceSkeleton`, `InvitationPreviewSkeleton`) and added reduced-motion-safe page enter, tab switch, and backdrop crossfade transitions.
-   **Cleaner header logo & larger buttons (`BrandShell.tsx`, `index.css`, all pages):** Removed the tagline statement beneath the brand wordmark so only the logo icon and wordmark appear; scaled up primary (`52px`), tonal (`52px`), outlined (`48px`), danger (`50px`), tab (`52px`), and inline action buttons across all pages.

### Tests

-   `npm --prefix frontend run build` — verified clean TypeScript (`tsc -b`) and Vite production build.

## 2026-12-19 --- Replaced DynamoDB Local with ExtendDB for local environment

### Completed

-   **Replaced DynamoDB Local with ExtendDB in Docker Compose (`infra/docker-compose.yml`):** Swapped `amazon/dynamodb-local` (`:8001`) for `public.ecr.aws/extenddb/extenddb-dev:latest` bound strictly to loopback `127.0.0.1:18080:18080` with persistent volume `extenddb_data:/var/lib/extenddb`, `condition: service_healthy` startup ordering for `api`, and ExtendDB seeded development credentials (`AKIAIOSFODNN7EXAMPLE`).
-   **Added first-class ExtendDB configuration (`backend/app/config.py`, `backend/.env.example`, `backend/app/adapters/dynamodb_repo.py`, `backend/scripts/backup_restore_dynamodb.py`):** Supported `DB_BACKEND=extenddb` (resolving to the DynamoDB adapter with default endpoint `http://127.0.0.1:18080`) and `EXTENDDB_ENDPOINT`, and aligned local fallback credentials with ExtendDB dev defaults.
-   **Enhanced local schema initialization & launcher (`backend/scripts/init_dynamodb.py`, `scripts/start-local.ps1`, `.gitignore`):** Updated `init_dynamodb.py` to default to `http://127.0.0.1:18080`, wait for ExtendDB readiness, respect table-name env overrides, and configure 1-year `expires_at` TTLs on `PriorYearParticipantEmails` and `Assignments`; added `-DbBackend extenddb` support (plus `.env` auto-detection) to `scripts/start-local.ps1`.
-   **Added tests & updated documentation (`backend/tests/test_santastic_sync.py`, `README.md`, `docs/LOCAL_AND_TEAM_RUNBOOK.md`, `docs/STATUS.md`):** Added unit tests for ExtendDB configuration resolution and idempotent 11-table + TTL initialization, and updated local development instructions.

## 2026-12-19 --- Fixed production DynamoDB invitation bug & switched to reusable invitation links (expire on draw)

### Completed

-   **Fixed production DynamoDB invitation redemption failure (`backend/app/adapters/dynamodb_repo.py`):** Removed the broken `attribute_not_exists(used_at)` condition (which always failed in DynamoDB because `create_invitation_record` wrote `"used_at": None` as an explicit `NULL` attribute), stripped `None` attributes in `put_invitation`, and added paginated queries (`LastEvaluatedKey`) for `list_invitations_for_event` and `expire_event_invitations`.
-   **Switched to reusable multi-use invitation links valid until draw with zero DB schema changes (`backend/app/adapters/dynamodb_repo.py`, `backend/app/adapters/sqlite_repo.py`, `backend/app/domain/services.py`, `backend/assignment_and_repair_engine.py`, `backend/app/errors.py`, `backend/app/domain/diagnostics.py`):** Per product owner decision updating `D-028`, invitation links remain `active` for multiple participants to join until the draw runs (or the event is cancelled / `expires_at` passes), when all active invitations expire immediately. In DynamoDB, joins use non-conflicting `ConditionCheck` on `Invitations` (`status = 'active'`) and `Events` (`status IN ('open', 'recovery_needed')`) paired with `Put` on `EventParticipants` (`attribute_not_exists(user_id)`), preventing concurrent join contention and post-draw race conditions while keeping previously generated prod links working immediately.
-   **Updated frontend copy (`frontend/src/pages/EventWorkspacePage.tsx`, `JoinEventPage.tsx`, `DashboardPage.tsx`, `CreateEventPage.tsx`):** Updated invitation UI labels and helper text from single-use to reusable-until-draw wording.
-   **Updated documentation (`docs/DECISIONS.md`, `docs/STATUS.md`, `docs/PROGRESS_LOG.md`):** Recorded the `D-028` update.

### Tests

-   `backend\.venv\Scripts\python.exe -m pytest backend\tests -v` — 13/13 test suites passed, including multi-user joins on one shared token, duplicate join rejection (`ALREADY_JOINED`), immediate draw-time expiration (`INVITATION_EXPIRED`), and a dedicated DynamoDB unit test covering legacy `used_at: None` items, multi-user joins, and expiration.
-   `npm --prefix frontend run build` — TypeScript check (`tsc -b`) and Vite production bundle succeeded cleanly.

## 2026-12-20 --- Remember Me persistent sessions (14 days), silent Cognito refresh, login & footer polish

### Completed

-   **Added Remember Me persistent sessions & silent Cognito token refresh (`frontend/src/context/AuthContext.tsx`, `frontend/src/lib/cognito.ts`, `frontend/src/lib/api.ts`, `frontend/src/types.ts`, `infra/template.yaml`, `backend/app/schemas.py`, `backend/app/config.py`, `backend/app/adapters/local_auth.py`, `backend/app/domain/services.py`, `backend/app/api/routes_auth.py`):**
    -   **Session lifetimes (OWASP ASVS / NIST SP 800-63B):** Standard sessions (unchecked) stay tab-scoped in `sessionStorage` for **8 hours** with no refresh token persisted; Remember Me sessions persist in `localStorage` for an absolute cap of **14 days** backed by Cognito `RefreshTokenValidity: 14` days (`REFRESH_TOKEN_AUTH` silent refresh on startup, tab focus, and `401` retry, re-binding the rotated `jti` via `POST /api/v1/auth/session`) and 14-day local JWTs in local auth mode.
    -   Fixed unexpected logouts caused by wiping sessions on transient network/5xx errors during `/auth/me` bootstrap and added cross-tab `storage` synchronization.
    -   Explicit Sign Out still immediately clears both `sessionStorage` and `localStorage`, revokes the backend session (`POST /auth/logout`), and calls Cognito `GlobalSignOut`.
-   **Updated login page & footer (`frontend/src/pages/AuthPage.tsx`, `frontend/src/components/BrandShell.tsx`):** Added the **Remember me for 14 days** checkbox on the Sign In view, removed `"Amazon Cognito Identity"` copy from the login page (`"Private & Secure Account"`), and replaced developer-spec footer text with real-world footer info.

### Tests

-   `backend\.venv\Scripts\python.exe -m pytest backend\tests -v` — 13/13 test suites passed (including 8-hour standard vs. 14-day Remember Me TTL and single-session revocation assertions).
-   `npm --prefix frontend run build` — TypeScript check (`tsc -b`) and Vite production bundle succeeded cleanly.

## Future entries

Use this template:

### YYYY-MM-DD --- Short title

**Completed** - ...

**Decisions** - ...

**Tests** - ...

**Blockers** - ...

**Next** - ...
