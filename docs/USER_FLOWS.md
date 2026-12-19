# User Flows

## 1. Roles and access model

A user may participate in multiple events. An event has one organizer
identity, but the organizer is also a participant in that event.

Organizer permissions for event administration do not grant access to
secret assignment information. For secret data, the organizer has the
same restrictions as any other participant.

## 2. Organizer creates an event

1.  Organizer signs in through Cognito.
2.  Organizer selects **Create event**.
3.  Organizer enters event name, gift budget, its single currency, and
    registration close date.
4.  System creates a unique event identifier and enrolls the organizer
    as a participant.
5.  Organizer creates a single-use invitation link for each invitee.
    Each link expires when the draw is performed.
6.  Organizer copies each link and manually distributes it through a
    channel of their choice.

Organizer must not be shown any assignment data at this stage.

## 3. Participant joins

1.  Participant opens the invitation link.
2.  If unauthenticated, participant signs in or creates an account using
    Cognito.
3.  Backend validates the invitation and event state.
4.  Participant confirms joining.
5.  Participant supplies or confirms:
    -   Display name.
    -   Email address associated with their account.
    -   City.
    -   Country, selected using an ISO 3166-1 alpha-2 code.
    -   Optionally, the email address of the person they gifted to last
        year; if supplied, backend validates it against the prior-year
        participant email registry.
6.  Participant creates or edits a private wishlist.
7.  Participant confirms participation.
8.  Organizer sees operational registration status, but not the private
    previous-year email or wishlist.

City and country are separate inputs and are normalized and combined by
the backend for the same-city check. Location cannot be changed after
the draw in V1.

## 4. Wishlist flow

1.  Participant opens their event-specific wishlist.
2.  Participant adds interests, preferences, text, links, and optional
    item images.
3.  Wishlist is saved under the event and participant.
4.  Before assignment, the wishlist is visible only to its owner.
5.  After assignment, the wishlist is visible to the participant
    currently assigned to that owner.
6.  If reassignment changes the giver, access must move to the new
    assigned Santa and be revoked from the former Santa.

Wishlist items may include images uploaded by the participant. If an
item has no image, show the first letter of its title as the icon. V1
does not require external product integrations.

## 5. Participant views the event roster

1.  Participant opens an event they have joined.
2.  Backend verifies event membership before returning the roster.
3.  App displays participant names only.
4.  Participants cannot retrieve rosters for events they have not
    joined, or access private participant fields through the roster.

## 6. Organizer monitors readiness

Organizer dashboard may show: - Event name and budget. - Number of
invited/joined/confirmed participants. - Registration status. - Whether
the draw is eligible to run. - Whether the assignment engine reports
feasible/infeasible. - Whether a recovery case is open or
resolved.

Dashboard must not show: - Full assignment list or graph. - Who drew the
organizer. - Who any participant drew. - Private wishlists. -
Previous-year recipient emails. - Raw constraint edges or private
diagnostic details that reveal pairings.

Event members can view the display-name roster only for events they have
joined. Fields beyond display names are not shown by default; secret
fields remain restricted.

## 7. Initial draw

1.  Organizer requests the draw.
2.  Backend verifies event ownership and event state.
3.  Backend takes a consistent snapshot of active confirmed participants
    and their rule inputs.
4.  Assignment engine checks feasibility.
5.  If feasible, engine returns a complete mapping.
6.  Independent validator checks every rule and one-in/one-out
    invariant.
7.  Backend commits a new assignment version atomically.
8.  Event changes to published/drawn state.
9.  Each participant can retrieve only their own recipient.
10. App makes the assignment available privately and indicates that the
    draw has been released.
11. A dashboard notification tells each participant that their
    assignment is available without naming the recipient.

If infeasible, no assignment is published. The system reports safe
deterministic diagnostics and records the recovery state for human
action. Human resolution may add a participant, postpone, cancel, or
propose a formal rule waiver for approval; removing a participant is not
an allowed recovery action. Waivers are never automatic and remain
blocked on a defined consent/approval process.

## 8. Participant views assignment

1.  Participant opens the event.
2.  Backend validates Cognito identity and event membership.
3.  Backend retrieves the participant's current giver-to-recipient edge
    only.
4.  UI shows recipient details permitted by the privacy policy and that
    recipient's wishlist. The reveal includes the laughing Santa
    animation, or its reduced-motion alternative.
5.  No endpoint exposes other edges or the assignment graph.

Assignment notifications appear in the participant dashboard. A notice
contains no recipient identity or other assignment details and links to
the participant's own assignment view.

## 9. Participant withdraws before the draw

1.  Participant clicks **Withdraw/Drop Out**; withdrawal takes effect
    immediately without a separate confirmation.
2.  Backend marks them withdrawn and removes them from the active draw
    pool.
3.  The next draw uses only active participants.
4.  The engine checks feasibility before publication.

## 10. Participant withdraws after the draw

1.  Participant clicks **Withdraw/Drop Out**; only the participant can
    withdraw themselves, and the action takes effect immediately.
2.  Backend places the event into a recovery-pending state and prevents
    competing draw/recovery writes.
3.  The withdrawn participant is removed from both giver and recipient
    sides.
4.  Backend passes the remaining participants and current assignment
    version to the recovery engine.
5.  Engine searches for a valid assignment and minimizes changed edges
    among valid solutions.
6.  Independent validator verifies the result.
7.  Backend atomically commits the new assignment version using
    optimistic version checks/conditional writes.
8.  Access to wishlists is recalculated from the new assignments.
9.  Only affected participants receive a private indication that their
    assignment has changed through the participant dashboard; the notice
    must not expose recipient identity or other pairings.
10. Organizer sees recovery status, not the assignment mapping.

Previously published assignments may be changed even if participants
have already viewed them. The user's priority is a valid reassignment
while maintaining privacy and mystery, not preserving a "seen"
assignment at all costs.

If recovery is infeasible, do not publish a partial
mapping. Record deterministic diagnostics and require human action
before another attempt: add a participant, postpone, cancel, or propose
a formal rule waiver for approval. Do not remove another participant or
waive a rule automatically.

## 11. Multiple events

-   The event identifier scopes all event-specific data.
-   A participant may join multiple events.
-   A user's assignment in Event A must never be returned while
    requesting Event B.
-   A withdrawal in one event must not change memberships or assignments
    in another event.
-   Organizer permissions are event-scoped.
