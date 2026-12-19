# System Architecture

## 1. Architecture goals

1.  Use the four AWS services highlighted in the problem brief: Amplify,
    Cognito, Lambda, and DynamoDB.
2.  Add API Gateway as the backend API entry point.
3.  Keep business logic and the assignment engine independent of AWS.
4.  Keep the assignment engine replaceable and testable outside Lambda.
5.  Enforce privacy in backend services and data access, not only in the
    UI.
6.  Support multiple independent events.

## 2. Logical architecture

``` mermaid
flowchart TD
    U[Organizer / Participant Browser]
    A[ AWS Amplify - React SPA ]
    C[Amazon Cognito]
    G[Amazon API Gateway]
    L[AWS Lambda - FastAPI]
    S[Application Services]
    E[Assignment Engine Adapter]
    V[Independent Assignment Validator]
    D[(Amazon DynamoDB)]

    U --> A
    U --> C
    A --> G
    C -. JWT identity .-> G
    G --> L
    L --> S
    S --> E
    E --> V
    S <--> D
```

## 3. Component responsibilities

### React + TypeScript frontend

-   Event creation and administration.
-   Participant join and profile flow.
-   Private wishlist editor with optional user-uploaded item images.
-   Organizer readiness and operational status dashboard.
-   Participant roster for event members and dashboard assignment
    notifications.
-   Participant's own assignment view.
-   Must never contain a complete assignment graph or privileged
    database credentials.

### AWS Amplify

-   Host and deploy the frontend.
-   Connect deployment to the source repository once created.
-   Keep the frontend build portable as a static web app where
    practical.

### Amazon Cognito

-   User registration and authentication.
-   Provide authenticated identity claims to the backend.
-   Backend uses a verified stable subject identifier, not an untrusted
    user ID supplied in request JSON.

### Amazon API Gateway

-   Expose authenticated HTTP API routes.
-   Forward requests to the Lambda-hosted FastAPI application.
-   Use API Gateway HTTP API for the FastAPI/Lambda integration.

### AWS Lambda + FastAPI

-   Host the backend application.
-   Validate request schemas.
-   Enforce event membership and role authorization.
-   Orchestrate event, participant, wishlist, draw, recovery, and
    deterministic diagnostic workflows.
-   Call the assignment engine through an adapter.
-   Never return the full assignment graph to clients.

A Lambda adapter such as Mangum may be used to run ASGI/FastAPI on
Lambda, but this packaging choice must be validated in the
implementation.

### Assignment engine

-   Pure computation module.
-   Receives a normalized event participant snapshot and, for recovery,
    the current assignment mapping.
-   Initial draw returns a candidate mapping dictionary or raises
    `InfeasibleDrawError`; dropout repair returns a safe recovery payload
    or raises `InfeasibleRecoveryError`.
-   Does not call AWS APIs or external services.
-   The finalized module is `backend/assignment_and_repair_engine.py`.
-   Backend integration calls public functions such as
    `generate_assignments(...)` and `handle_dropout(...)` through an
    adapter.

### Independent validator

-   Re-checks every returned assignment against all non-waived baseline
    rules and one-in/one-out invariants.
-   Rejects any waiver that is not formally approved and recorded; do
    not enable waiver support before its consent process is finalized.
-   Runs before initial publication and before recovery commit.
-   Is separate from the solver's own internal checks.

### Amazon DynamoDB

-   Persist users/event membership references, events, participants,
    wishlists, assignment versions, recovery cases, and operational
    status.
-   Use a multi-table design; exact table/key design remains open.
-   Use conditional writes and transactions/version checks for state
    transitions.
-   Do not make assignment records readable through broad client-side
    access.

## 4. Request flow --- initial draw

1.  Authenticated organizer calls draw endpoint.
2.  API Gateway forwards to FastAPI Lambda.
3.  Backend validates Cognito identity, event ownership, and event
    state.
4.  Backend reads a consistent active participant snapshot.
5.  Engine computes feasibility and a candidate assignment.
6.  Independent validator checks the candidate.
7.  Backend commits an immutable assignment version with a conditional
    event-version update.
8.  Participant-facing endpoint exposes only the caller's own
    assignment.

## 5. Request flow --- dropout recovery

1.  Authorized withdrawal is recorded.
2.  Event enters a recovery-pending state.
3.  Backend snapshots the current assignment version.
4.  Withdrawn participant is removed from both sides.
5.  Engine computes a valid minimum-change candidate.
6.  Independent validator checks it.
7.  Backend commits the new version atomically, conditional on the old
    version still being current.
8.  Access to recipient wishlists is recalculated from the new mapping.
9.  Affected participants are privately informed that their own
    assignment changed.
10. Organizer receives operational status only.

## 6. Portability boundaries

Define interfaces around: - Identity provider. - Event/participant
repository. - Wishlist repository. - Assignment repository. - In-app
notification repository/service. - Assignment engine.

AWS-specific adapters implement those interfaces. Domain services must
not import AWS SDK modules directly.

Potential future deployment: - React static build on another static
host. - FastAPI in Docker on another compute platform. - PostgreSQL or
another database behind repository adapters. - OIDC-compatible identity
provider behind an identity adapter. - Same Python assignment engine.

Migration is not automatic. DynamoDB-to-relational migration, identity
migration, and backup/restore procedures must be implemented and tested.

## 7. Decisions still open

-   Physical DynamoDB table/key layout and access patterns.
-   Exact AWS region within Asia.
-   Lambda packaging and ASGI adapter.
-   In-app notification read/acknowledge behavior.
-   Repository and transaction boundaries.
