# AGENTS.md --- Santastic Sync

## Purpose

This file is the operating contract for AI coding agents and human
contributors working on **Santastic Sync**. Read it before making
code or architecture changes.

The project is a privacy-first, multi-event Secret Santa application for
geographically distributed participants. Its defining technical
challenge is generating valid one-to-one gift assignments under three
fixed rules and recovering from post-draw withdrawals without exposing
the assignment graph.

## Required reading order

Before implementing a feature, read:

1.  `README.md`
2.  `docs/PRODUCT_SPEC.md`
3.  `docs/DECISIONS.md`
4.  `docs/BUSINESS_RULES.md`
5.  The relevant technical document:
    -   `docs/ARCHITECTURE.md`
    -   `docs/DATA_MODEL.md`
    -   `docs/API_SPEC.md`
    -   `docs/ASSIGNMENT_ENGINE_CONTRACT.md`
    -   `docs/SECURITY_PRIVACY.md`
    -   `docs/TESTING.md`
6.  `docs/OPEN_QUESTIONS.md`
7.  `docs/STATUS.md`

## Decision precedence

When documents appear to conflict, use this order:

1.  Explicit, latest instruction from the product owner.
2.  Decisions marked **LOCKED** in `docs/DECISIONS.md`.
3.  Product requirements in `docs/PRODUCT_SPEC.md` and
    `docs/BUSINESS_RULES.md`.
4.  Approved architecture and API contracts.
5.  Proposed implementation guidance.
6.  An agent's own assumptions.

Do not silently resolve an ambiguity by inventing a requirement. If an
unresolved item blocks implementation, ask the product owner. If it does
not block implementation, isolate it behind an interface or
configuration and record the assumption in `docs/OPEN_QUESTIONS.md`.

## Locked product rules --- do not change

There are exactly three baseline assignment restrictions:

1.  **No self-assignment.** A participant cannot draw themselves.
2.  **No repeat of the same directed pairing from last year.** If A gave
    a gift to B last year (A → B), A → B is prohibited this year. B → A
    is allowed. The previous-year input must therefore mean the email
    address of the person the participant gifted to last year, not an
    undirected "partner" relationship.
3.  **No same-city pairing.** A giver and recipient cannot have the same
    normalized city-and-country identity.

Do not add other assignment restrictions. In particular: - Do not
prohibit reciprocal pairings as a separate rule. - Do not add arbitrary
participant exclusion lists. - Do not infer exclusions from wishlists,
relationships, gender, family, company, or other profile data. - Do not
change the directionality of the previous-year rule.

The three rules are the default policy. If no valid matching exists,
human recovery options may include proposing a formal rule waiver; never
relax a rule automatically. Do not enable waiver support until its
approval/consent process and assignment-engine contract are aligned.

Every active participant must give exactly one gift and receive exactly
one gift in a published draw.

## Privacy invariants --- highest priority

Privacy and preservation of the Secret Santa mystery are non-negotiable.

-   The complete assignment graph is a backend-only secret.
-   A participant may access only their own current assignment: the
    recipient they must gift.
-   A participant must not discover who drew them or inspect other
    participants' assignments.
-   The organizer is also a participant and receives no additional
    access to assignments, wishlists, or previous-year partner
    information.
-   Organizer capabilities for event administration do not grant
    assignment-graph access.
-   A wishlist is visible only to the participant and their currently
    assigned Santa.
-   Previous-year recipient email data is private and must not be
    exposed to the organizer or other participants.
-   The prior-year participant email registry is backend-only and may be
    used only to validate previous-year recipient inputs.
-   Never return the complete assignment graph from a participant-facing
    or organizer-facing API.
-   Never put names, emails, wishlists, addresses, or assignment
    mappings in application logs, traces, analytics, or error messages
    unless a separately approved privacy design explicitly permits it.
-   Do not put recipient names or sensitive assignment details in
    notification previews.

Authorization must be enforced by the backend on every request. Hiding
UI elements is not authorization.

## Assignment and recovery invariants

-   The mathematical assignment engine is authoritative for assignment
    feasibility and output.
-   Every result must pass an independent deterministic validator before
    publication or persistence.
-   A post-draw withdrawal removes the withdrawing participant from both
    giver and recipient sets.
-   Only a participant may withdraw themselves. Clicking
    **Withdraw/Drop Out** takes effect immediately.
-   Previously published assignments may be changed, including
    assignments participants have already viewed. Validity takes
    priority over retaining old assignments.
-   Among all valid recovery solutions, the engine should minimize the
    number of changed assignments where possible.
-   Do not publish a partial or invalid draw.
-   Do not fabricate a solution when no valid matching exists.
-   Handle concurrent draw/withdrawal/recovery requests with version
    checks and atomic persistence.
-   The exact engine function signature is an integration item; see
    `docs/ASSIGNMENT_ENGINE_CONTRACT.md`.

## Scope boundaries

### V1 / hackathon MVP

Build the smallest complete end-to-end product: - Multiple independent
events. - Cognito authentication. - Event creation with a gift budget. -
Manually distributed shareable invitation links. - Participant
registration with name, email, city, country, and previous-year
recipient email input (optional and verified against prior-year
participant records). - One currency per event and a registration
close date. - Single-use invitation links that expire at the draw. -
Organizer auto-enrollment. - Private wishlists. - Valid initial draw.
- Private assignment reveal.
- Post-draw dropout recovery. - Deterministic infeasibility
diagnostics and an organizer operational dashboard that does not
reveal secret data. - Functional use of the selected AWS services.

### V2 --- explicitly deferred

Do not implement in V1 unless the product owner changes scope: -
Anonymous Santa-to-recipient messaging. - Gift commitment / purchase /
dispatch protection. - Gift-purchase locking logic.

Do not add payments, courier integrations, AI gift recommendations, or
native mobile apps without approval.

## Confirmed technology direction

-   Frontend: React + TypeScript + Tailwind CSS.
-   Backend: Python + FastAPI.
-   Hosting: AWS Amplify.
-   Authentication: Amazon Cognito.
-   API entry: Amazon API Gateway HTTP API.
-   Compute: AWS Lambda.
-   Database: Amazon DynamoDB with a multi-table design.
-   Deployment region: an AWS region in Asia; exact region is selected
    at deployment.
-   Infrastructure as code: AWS SAM.
-   Tests: Pytest.
-   Assignment engine: Python module integrated through an adapter.

Do not treat an example library or a suggested physical DynamoDB key
design as locked unless `docs/DECISIONS.md` is updated.

## Architecture and portability rules

-   Keep assignment and business rules independent of AWS SDKs.
-   Put AWS-specific persistence, identity, and hosting integrations
    behind adapters/interfaces.
-   Keep the assignment engine callable as a Python module with no
    dependency on Lambda, API Gateway, or DynamoDB.
-   Keep the frontend deployable as a static web application where
    possible.
-   Keep FastAPI runnable locally and containerizable for non-AWS
    hosting.
-   Do not couple business logic to Amplify-specific client
    abstractions.
-   Do not assume AWS Free Tier guarantees a one-year deployment. See
    `docs/DEPLOYMENT.md`.

## Engineering rules

-   Prefer small, typed modules and explicit interfaces.
-   Validate all inputs at API boundaries.
-   Use UTC timestamps for stored instants; localize only for display.
-   Use stable internal IDs. Email is a participant identifier for the
    previous-year input, not a database primary key.
-   Normalize email addresses consistently before comparison.
-   Collect city and country separately, represent country with an
    ISO 3166-1 alpha-2 code, and combine normalized values on the backend
    for the same-city rule.
-   Do not support changing city or country after draw publication in
    V1.
-   Use decimal-safe representation for money (integer minor units or a
    documented decimal representation), not binary floating-point.
-   Make state-changing endpoints idempotent where practical.
-   Use conditional writes/version checks for event state and assignment
    versions.
-   Keep secrets out of source control and frontend bundles.
-   Add tests for every business-rule change.
-   Do not weaken tests to make an invalid assignment pass.
-   Do not introduce a new dependency without a reason and a license
    check.

## Documentation maintenance

Whenever a meaningful decision or implementation change occurs: - Update
`docs/STATUS.md`. - Append a dated entry to `docs/PROGRESS_LOG.md`. -
Update `docs/DECISIONS.md` if a decision becomes locked or changes. -
Update `docs/OPEN_QUESTIONS.md` when an item is resolved. - Update
API/data/architecture documents when contracts change. - Keep claims
about implemented functionality factual. A proposed feature is not
implemented merely because it is documented.

## Current state

At the 2026-12-18 implementation snapshot: - No integrated application
repository, frontend, backend, or AWS deployment is fully established.
- The assignment/repair engine is implemented and tested in
`backend/assignment_and_repair_engine.py`; backend integration,
persistence, independent validation, frontend integration, and deployment
remain pending. - Several implementation details remain explicitly open.
See `docs/STATUS.md` and `docs/OPEN_QUESTIONS.md`.
