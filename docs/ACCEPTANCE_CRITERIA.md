# MVP Acceptance Criteria

A feature is complete only when its acceptance criteria pass in an
integrated environment.

## A. Events and membership

-   [ ] A user can create an event with a name, gift budget, one
    currency, and registration close date.
-   [ ] Shipping is excluded from the gift budget; no delivery
    deadline, draw date, or exchange date fields are presented.
-   [ ] Multiple independent events can exist.
-   [ ] A user can join more than one event.
-   [ ] Event membership is scoped; data from one event cannot leak into
    another.
-   [ ] A participant can view the display-name roster only for events
    they have joined.
-   [ ] Organizer can manually distribute a distinct single-use
    invitation link to each invitee; unused links expire when the draw
    is performed.
-   [ ] Event creation automatically enrolls the organizer as a
    participant.
-   [ ] Invalid/revoked/expired invitation links are rejected according
    to the selected policy.
-   [ ] Organizer can participate in their own event.

## B. Participant data and wishlist

-   [ ] Participant can provide display name, email, city, and country
    as separate inputs; country is an ISO 3166-1 alpha-2 code.
-   [ ] Participant may provide the email of the person they gifted to
    last year; if supplied, the backend validates it against the
    prior-year participant registry.
-   [ ] Previous-year input is interpreted directionally.
-   [ ] City/country cannot be changed after draw publication in V1.
-   [ ] Previous-year recipient email is not exposed to organizer or
    other participants.
-   [ ] Participant can create and edit a private wishlist.
-   [ ] Wishlist items can include user-uploaded images; items without
    an image display an icon using the first letter of the item title.
-   [ ] Wishlist is visible to its owner.
-   [ ] After draw, wishlist is visible only to the current assigned
    Santa.
-   [ ] After recovery, wishlist access moves to the new assigned Santa.

## C. Assignment rules

-   [ ] Every published assignment satisfies all three baseline rules
    unless an explicit, formally approved waiver is recorded through an
    implemented consent/approval process.
-   [ ] No participant is assigned to themselves unless that rule has
    been explicitly and formally waived through the approved process.
-   [ ] If A gave to B last year, A → B is prohibited this year unless
    that rule has been explicitly and formally waived.
-   [ ] Under the same scenario, B → A is allowed by the previous-year
    rule.
-   [ ] Same normalized city-and-country pairs are not assigned to each
    other unless that rule has been explicitly and formally waived.
-   [ ] Same city text in different countries is not treated as the same
    city-country identity.
-   [ ] No additional assignment restrictions are applied.
-   [ ] Every active participant gives exactly one gift.
-   [ ] Every active participant receives exactly one gift.
-   [ ] Every published assignment passes an independent validator
    against all non-waived baseline rules and one-in/one-out invariants.
-   [ ] Rule waivers are never automatic and are not enabled until the
    consent/approval process and engine contract are finalized.

## D. Initial draw and reveal

-   [ ] Backend checks feasibility before publication.
-   [ ] Infeasible draw is not partially published.
-   [ ] Successful draw is committed as a versioned assignment set.
-   [ ] Participant can retrieve only their own recipient.
-   [ ] Assignment reveal shows a laughing Santa animation and respects
    reduced-motion preferences.
-   [ ] Assignment-available and assignment-changed notices appear in
    the participant dashboard without recipient details.
-   [ ] Organizer cannot retrieve the complete assignment graph.
-   [ ] Organizer receives their own assignment under the same rules as
    any participant.

## E. Dropout recovery

-   [ ] Withdrawal removes the participant from giver and recipient
    sets.
-   [ ] Only a participant can withdraw themselves; clicking
    **Withdraw/Drop Out** takes effect immediately without a separate
    confirmation.
-   [ ] Engine searches for a valid assignment among remaining
    participants.
-   [ ] Viewed assignments are eligible to change.
-   [ ] Validity takes priority over retaining old assignments.
-   [ ] Among valid results, changed edges are minimized where possible.
-   [ ] No invalid or partial recovery is committed.
-   [ ] Recovery commit is atomic/version-checked.
-   [ ] Only affected participants are informed that their own
    assignment changed.
-   [ ] Organizer sees recovery status, not the assignment mapping.
-   [ ] If no valid solution exists, event enters a recovery-needed
    state.
-   [ ] Human resolution options include adding a participant,
    postponing, cancelling, or proposing a rule waiver through a formal
    approval process; removing another participant is not an option.

## F. Privacy and security

-   [ ] Backend validates Cognito identity.
-   [ ] Every event endpoint checks membership and role.
-   [ ] Participant cannot read another participant's assignment.
-   [ ] Organizer cannot read the assignment graph.
-   [ ] Organizer cannot read private wishlists or previous-year
    recipient emails.
-   [ ] Prior-year participant email registry is inaccessible to
    organizers and participants.
-   [ ] Previous-year recipient emails, the prior-year participant
    registry, and assignment data are retained for one year; assignment
    data remains backend-only throughout retention.
-   [ ] No secret assignment data appears in logs or error payloads.
-   [ ] Old wishlist access is revoked after reassignment.
-   [ ] Assignment version changes do not expose old/new graph.

## G. AWS integration and deployment

-   [ ] Frontend is deployed through Amplify.
-   [ ] Cognito authentication is functional.
-   [ ] API Gateway HTTP API routes requests to Lambda.
-   [ ] FastAPI backend executes in Lambda.
-   [ ] DynamoDB persists event and assignment data.
-   [ ] DynamoDB uses a multi-table design.
-   [ ] AWS region is selected within Asia.
-   [ ] Regular backups/exports are configured and restoration has been
    tested.
-   [ ] AWS SAM can reproduce the deployment.
-   [ ] Demo visibly shows AWS's role.
-   [ ] Cost monitoring/alerts are configured where available.

## H. V2 exclusions

The following are not required for V1 acceptance: - Anonymous
messaging. - Gift purchase/dispatch commitment protection.
