# Roadmap

## Phase 0 --- Product definition and architecture

**Status:** Documentation prepared.

Deliverables: - Product specification. - Locked business rules. -
Architecture direction. - Engine integration contract. - Privacy
requirements. - Test plan. - Open-question register.

## Phase 1 --- Assignment engine

**Status:** Assignment/repair engine implementation is complete in
`backend/assignment_and_repair_engine.py`; backend integration and
end-to-end validation remain pending.

Required outcomes: - Accept normalized participant data. - Enforce the
three locked rules. - Detect feasible/infeasible states. -
Generate a complete initial matching. - Recover after a participant
withdrawal. - Minimize changed assignments among valid recovery
solutions. - Expose a stable Python integration interface. - Provide
tests and safe diagnostics.

## Phase 2 --- Platform foundation

-   Repository scaffold.
-   React/TypeScript/Tailwind frontend.
-   FastAPI backend.
-   Cognito authentication.
-   API Gateway HTTP API and Lambda deployment.
-   Multi-table DynamoDB repository adapter.
-   AWS SAM infrastructure.

## Phase 3 --- Event and participant workflows

-   Multiple events.
-   Event creation and budget.
-   Shareable invitation links.
-   Manual link distribution.
-   Participant join.
-   Profile and city/country data.
-   Directional previous-year recipient email.
-   Private wishlist.

## Phase 4 --- Draw and privacy

-   Engine integration.
-   Independent validator.
-   Initial draw endpoint.
-   Atomic assignment version publication.
-   Own-assignment endpoint.
-   Organizer-blind assignment access.
-   Wishlist authorization.

## Phase 5 --- Dropout recovery and infeasibility handling

-   Withdrawal workflow.
-   Versioned minimum-disruption recovery.
-   Conditional/transactional commit.
-   Private assignment update.
-   Deterministic infeasibility diagnostics.
-   Organizer human-action dashboard.
-   Support adding a participant, postponing, cancelling, or proposing
    a formally approved waiver; do not enable waivers until their
    consent/approval process and engine contract are finalized.

## Phase 6 --- Verification and hackathon delivery

-   Functional, algorithmic, security, and concurrency tests.
-   Deployed end-to-end demo.
-   Benchmark results from actual test runs.
-   Public repository and documentation.
-   Short writeup.
-   YouTube demo under three minutes.
-   Submission before deadline.

## V2 --- Explicitly deferred

1.  Anonymous Santa messaging.
2.  Gift commitment protection, including purchase/dispatch state and
    assignment locks.

Do not pull V2 work into the hackathon MVP unless the product owner
explicitly changes scope.
