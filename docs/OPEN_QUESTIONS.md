# Open Questions and Assumptions Register

This register contains only unresolved decisions. Resolved product-owner
decisions are recorded in `DECISIONS.md` and the relevant product,
business, and technical documents.

## A. Product and event configuration

### OQ-008 — Tested event capacity

The policy is to support the largest event size practical within the
AWS Free Tier limits. What numeric participant cap can be supported
under the selected Lambda, API Gateway, DynamoDB, and assignment-engine
limits? Establish it through documented assumptions, benchmarking, and
cost/usage validation; do not claim a number before then.

## B. Participant data

### OQ-011 — City normalization

City and country are separate inputs, and country uses ISO 3166-1
alpha-2. What city normalization/canonicalization method will be used
before the backend constructs the city-country comparison key? Do not
add a geographic radius, metropolitan-area, neighboring-city, or
state-level restriction.

## C. Assignment engine — resolved implementation contract

The implementation in `backend/assignment_and_repair_engine.py` and
`docs/ASSIGNMENT_ENGINE_CONTRACT.md` is finalized. The following
integration/runtime questions remain:

-   **OQ-021:** What event size and execution time can the integrated
    Lambda/API deployment support? Benchmark the actual deployed module.
-   **OQ-018:** Which adapter/package name should the backend use in
    its final import structure without coupling domain code to AWS?

## D. Recovery and human intervention

### OQ-025 — Rule-waiver consent and approval

Human recovery options are to add a participant, postpone, cancel, or
propose a rule waiver through a formal approval process. Removing another
participant is not an allowed resolution action; voluntary
self-withdrawal remains available to a participant. Define the waiver
consent, approval, recording, and participant-notification process
before implementing waiver support. Rules must never be waived
automatically, and any support must be added to the finalized engine
and validator contract deliberately.

## E. Privacy and user experience

### OQ-040 — Recipient profile visibility

The event roster contains display names only. Which additional
recipient profile details, if any, may appear in a participant's own
assignment view? Do not expose private profile or previous-year data by
default.

### OQ-041 — Notification acknowledgement

What read/acknowledgement behavior and retention should apply to
assignment-available and assignment-changed dashboard notices?

### OQ-042 — Account lifecycle

What account deletion and event ownership-transfer behavior is required?

### OQ-043 — Invitation revocation

Define whether and how an organizer can revoke an unused invitation
before it expires at the draw.

## F. Infrastructure, persistence, and operations

### OQ-034 — Exact AWS region

The deployment region must be in Asia. Select the specific region at
deployment based on service availability, latency, cost, and data
residency requirements.

### OQ-036 — Multi-table schema

DynamoDB will use a multi-table design. Define the exact tables, keys,
indexes, access patterns, and transaction boundaries before
implementation.

### OQ-037 — Other data retention

Previous-year recipient emails, the prior-year participant email
registry, and assignment data are retained for one year for next-year
reference. Define retention/deletion periods for user profiles, event
data, wishlists, and other data before production.

### OQ-038 — Backup cadence

Regular backups/exports and tested restoration are required. Choose and
document the schedule and operational ownership during deployment
planning.

### OQ-039 — Eventual migration path

After AWS Free Tier/credits, the accepted options are moving to another
AWS account or converting to a portable server-hosted architecture
elsewhere. Select the actual migration path when needed.

## G. Current default handling

-   Do not automatically waive any assignment rule. If no valid
    matching exists, report deterministic diagnostics and present only
    the approved human resolution options.
-   Expose the event display-name roster only to event members.
-   Show assignment notifications in the participant dashboard without
    recipient details; do not send email/SMS notifications.
-   Do not claim one-year AWS availability on the Free account plan.
-   Keep unresolved implementation details behind interfaces where
    possible.
-   **Local implementation assumptions isolated behind configuration (`backend/app/config.py`):**
    -   `OQ-008`: Participant cap defaults to `MAX_EVENT_PARTICIPANTS=200` (configurable; not a claimed AWS Free Tier benchmark).
    -   `OQ-018`: Backend imports the engine via `backend/app/adapters/engine_adapter.py` (`AssignmentEngineAdapter`) with zero AWS SDK imports in domain services.
    -   `OQ-036`: Multi-table DynamoDB schema implemented across 11 logical tables (`Users`, `Events`, `EventParticipants`, `PriorYearParticipantEmails`, `Wishlists`, `WishlistImages` chunked by `image_id` + `chunk_index` under 400 KB per item, `AssignmentVersions`, `Assignments`, `RecoveryCases`, `Invitations`, `Notifications`) with PITR and SSE in `backend/app/adapters/dynamodb_repo.py` and `infra/template.yaml`.
    -   `OQ-038`: Continuous Point-in-Time Recovery (PITR) enabled on all 11 DynamoDB tables in `infra/template.yaml`, paired with SHA-256 verified export/restore CLI `backend/scripts/backup_restore_dynamodb.py` (exact scheduled run cadence remains an operator choice).
    -   `OQ-040`: Recipient assignment view exposes `display_name` + private wishlist only by default (`EXPOSE_RECIPIENT_LOCATION=false`).
    -   `OQ-041`: Dashboard notices support read acknowledgement via `POST /events/{event_id}/me/notifications/{notification_id}/read` setting `read_at`.
