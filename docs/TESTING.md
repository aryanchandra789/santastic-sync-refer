# Testing Strategy

## 1. Testing goals

-   Zero unapproved assignment-rule violations or rule waivers.
-   Zero unauthorized assignment-data disclosure.
-   Correct event isolation.
-   Correct dropout recovery.
-   Deployment adapters behave consistently with local implementations.

## 2. Assignment rule tests

### Self-assignment

-   A → A is rejected.
-   Every returned mapping has no self-edge.

### Directional previous-year rule

Given A gave to B last year: - A → B is rejected this year. - B → A is
allowed by this rule, assuming no other rule prohibits it. - Do not
reject both directions merely because A and B were paired. - Verify
email normalization (whitespace/case policy).

-   An omitted previous-year recipient email is accepted.
-   A supplied recipient email must match the prior-year participant
    registry; an unknown email is rejected.

### Same city and country

-   Hyderabad, India → Hyderabad, India is rejected.
-   Hyderabad, India → Hyderabad, another country is not rejected by
    this rule.
-   Country input accepts ISO 3166-1 alpha-2 codes and city/country are
    normalized separately before the backend comparison.
-   Same city text in different countries is not treated as same city
    identity.
-   City aliases/canonicalization tests must match the chosen
    normalization policy.

### No extra rules

-   Reciprocal assignments are not rejected solely for being reciprocal.
-   No arbitrary exclusions are applied.
-   No wishlist content affects assignment eligibility.

## 3. Matching invariants

For every feasible result: - Every active participant appears once as
giver. - Every active participant appears once as recipient. -
Assignment count equals participant count. - Every non-waived baseline
rule holds. - No withdrawn participant appears. - Result is complete;
no partial result is published. Rule-waiver behavior must not be enabled
until its consent/approval process and engine contract are finalized.

Use property-based/randomized tests where useful. Record seeds for
reproducibility.

## 4. Infeasibility tests

Examples: - All participants belong to the same normalized city-country
identity. - Too few participants remain after withdrawal. - Constraint
pattern leaves one participant with zero eligible recipients. -
Participant city/country data is missing or invalid. - Directional
previous-year restrictions eliminate the only possible perfect matching.

Verify that `InfeasibleDrawError` and `InfeasibleRecoveryError` represent
the engine's proven infeasibility outcomes. Malformed input must raise
invalid-input errors, not be mislabeled as infeasibility.

## 5. Recovery tests

-   Withdrawal before draw removes participant from the draw pool.
-   Withdrawal after draw removes participant from both sides.
-   Only the authenticated participant can withdraw themselves.
-   Clicking **Withdraw/Drop Out** records withdrawal immediately, with
    no extra confirmation or organizer approval.
-   A valid recovery is found when one exists.
-   Recovery minimizes changed edges among valid solutions.
-   Viewed assignments are eligible to change.
-   Validity takes priority over retaining previous assignments.
-   A recovery that cannot be solved does not overwrite the previous
    published version.
-   No rule is relaxed automatically; any future waiver support requires
    explicit approval and consent as defined by OQ-025.
-   Affected participants can retrieve only their own new assignment.
-   Old wishlist access is revoked from a former Santa after
    reassignment.
-   Organizer cannot inspect old or new assignment graphs.

## 6. Multi-event tests

-   User joins multiple events.
-   Event A assignment cannot be accessed using Event B context.
-   Withdrawal from Event A does not affect Event B.
-   Organizer rights are event-scoped.
-   Duplicate membership in one event is rejected or handled
    idempotently.

## 7. Privacy and authorization tests

-   Participant cannot access another participant's assignment by
    changing URL/path/body ID.
-   Participant cannot read a roster for an event they have not joined;
    event members receive display names only.
-   Organizer cannot access assignment graph.
-   Organizer cannot access another participant's wishlist or
    previous-year email.
-   Organizer and participants cannot query the prior-year participant
    email registry.
-   Previous-year recipient emails, the registry, and assignment data
    follow the one-year retention policy; assignment data remains
    backend-only.
-   Participant can access only currently assigned recipient's wishlist.
-   No private fields in API list responses.
-   No assignment map in logs or error payloads.
-   Notification preview does not reveal recipient identity.
-   Uploaded wishlist images obey the same access checks as wishlist
    text.
-   Assignment notices appear in the participant dashboard without
    recipient identity.
-   Invitation links are single-use and expire when the draw is
    performed.
-   A participant cannot change city or country after draw publication.

## 8. Concurrency tests

-   Two draw requests cannot publish two conflicting versions.
-   Two withdrawal/recovery requests cannot overwrite each other.
-   Stale assignment version fails conditional commit.
-   Retry with same idempotency key does not duplicate state transition.
-   Transaction failure leaves previous published version intact.

## 9. API and frontend tests

-   Authenticated and unauthenticated routes behave correctly.
-   Event membership enforced.
-   Organizer and participant views differ only where authorized.
-   Mobile browser layout is usable.
-   Assignment state updates after recovery.
-   Wishlist items without uploaded images use the item-title initial
    icon.
-   The assignment reveal animation includes the laughing Santa icon
    and respects reduced-motion preferences.
-   Error states are understandable and do not leak sensitive details.

## 10. Deployment tests

-   SAM template validates/builds.
-   Lambda can load FastAPI and the engine adapter.
-   API Gateway can invoke Lambda.
-   Cognito token is validated.
-   DynamoDB transactions/version checks work in deployed environment.
-   Amplify frontend calls the deployed API.
-   No secret is included in frontend build artifacts.
