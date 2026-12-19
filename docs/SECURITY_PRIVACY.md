# Security and Privacy

## 1. Security objective

Preserve participant privacy and the Secret Santa mystery. No
participant or organizer should be able to inspect the full assignment
graph or discover who drew them through application APIs.

## 2. Identity and authentication

-   Use Amazon Cognito for V1 authentication.
-   Validate JWT signature, issuer, audience/client, expiry, and
    required claims on the backend.
-   Use Cognito `sub` or a stable internal user ID as the identity key.
-   Never authorize based on an email or user ID supplied in request
    JSON.
-   Check event membership on every event-scoped request.

## 3. Authorization model

### Participant

May: - Read/update their own event profile. - Read/update their own
wishlist. - Read their own current recipient assignment. - Withdraw from
an event through the allowed workflow. - Read the display-name roster
only for events they have joined.

May not: - Read another participant's assignment. - Read who drew
them. - Read the full assignment graph. - Read another participant's
wishlist unless they are the currently assigned Santa. - Read another
participant's previous-year recipient email. - Read rosters for events
they have not joined.

### Organizer

May perform event administration and view operational status as
authorized by the product.

Organizer may not: - Read the assignment graph. - Read another
participant's private wishlist. - Read previous-year recipient email
fields. - Read who drew the organizer. - Read who any participant drew.

Organizer is also a participant and has the same participant-level
secret-data permissions. The organizer cannot withdraw another
participant.

### Backend services

The assignment/recovery service requires privileged access to process
the full mapping. Keep that privilege server-side and narrowly scoped.

## 4. Wishlist access

A wishlist is: - Visible to its owner. - Visible to the currently
assigned Santa for that owner. - Not visible to the organizer by
default. - Revoked from the former Santa after reassignment. -
Re-evaluated against the current assignment version on each read.

Do not rely on frontend route guards alone.

Uploaded wishlist images are private wishlist data and inherit the same
owner/currently-assigned-Santa access checks as wishlist text.

## 5. Assignment confidentiality

-   Store assignments in a backend-only data path.
-   Return roster display names only, after verifying the caller's
    membership in that event.
-   Do not create an endpoint that returns the complete mapping to the
    organizer.
-   `GET my-assignment` must filter by authenticated giver identity
    server-side.
-   Assignment version changes must not expose old/new mappings to
    participants other than their own current recipient.
-   Do not place assignment details in browser analytics, logs, crash
    reports, or dashboard notification text.
-   Use TLS in transit and service-managed encryption at rest.
-   Do not return internal IDs that make other participants' assignments
    enumerable.

## 6. Previous-year data

-   Previous-year recipient email is sensitive personal data.
-   Use it only to enforce the directed repeat-pairing rule.
-   Do not show it to the organizer.
-   Do not include it in logs.
-   Limit access to the participant owner and assignment service.
-   Retain previous-year recipient email and assignment data for one
    year for next-year reference; the assignment graph remains
    backend-only throughout retention.
-   The prior-year participant email registry used to validate submitted
    addresses is backend-only and is not readable by organizers or
    participants.

## 7. Invitations

-   Use high-entropy invitation tokens.
-   Store token hashes rather than raw tokens where practical.
-   Do not put personal data in invitation URLs.
-   Each invitation link is single-use and expires when the draw is
    performed.
-   Invitation creation enrolls the event organizer as a participant
    automatically.
-   Require authenticated event membership before accessing
    participant/private data.

## 8. Retention and deletion

Retain previous-year recipient email values, the backend-only
prior-year participant email registry, and assignment data for one year
for next-year reference. The complete assignment graph must remain
inaccessible to organizers and participants during that period.
Retention and deletion periods for other data require a separate policy
before production use.

## 9. Logging and monitoring

Allowed logs: - Correlation ID. - Event ID where appropriate. -
Operation type. - Status code. - Assignment version number. - Solver
status and timing. - Redacted error category.

Forbidden logs: - Full assignment mappings. - Recipient names/emails. -
Wishlist content. - Previous-year recipient emails. - Authentication
tokens. - Delivery addresses or phone numbers.

## 10. Concurrency and integrity

-   Use conditional writes and assignment-version checks.
-   Prevent two simultaneous recovery operations from committing
    conflicting versions.
-   Commit a full valid mapping atomically or leave the previous
    published version intact.
-   Use idempotency keys for retryable state-changing requests where
    appropriate.
-   Never expose a half-written assignment set.

## 11. Threats to test

-   Participant changes URL event ID to read another event.
-   Participant changes user ID in request body.
-   Organizer attempts to access assignment endpoints.
-   Participant guesses another participant ID.
-   Former Santa reads wishlist after reassignment.
-   Withdrawn participant accesses event assignment after withdrawal.
-   Old assignment version remains exposed after recovery.
-   Logs leak sensitive data.
-   Invitation token is guessed, reused, or revoked.
-   Organizer attempts to withdraw another participant.
-   A previous-year email not in the backend registry is accepted.
-   An organizer or participant can read the prior-year email registry.
-   Concurrent draw and withdrawal cause stale commit.

## 12. Open policy items

-   Retention and deletion of data other than prior-year recipient
    emails, the prior-year participant email registry, and assignment
    data.
-   Whether additional profile fields beyond display names may be shown
    in member rosters.
-   Whether city/country is visible to other participants.
-   Invitation revocation behavior.
-   Account deletion and event ownership transfer.
-   Exact notification read/acknowledge behavior.
-   Exact AWS region within Asia.
