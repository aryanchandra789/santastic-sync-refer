# Product Specification

**Product:** Santastic Sync\
**Snapshot:** 2026-12-17\
**Status:** Product direction mostly locked; implementation details
remain open.

## 1. Product summary

Santastic Sync is a privacy-first web application for running gift
exchanges among friends, families, and distributed groups in different
cities and countries.

The application lets an organizer create an event, set a budget, share
an invitation link, collect participant information and private
wishlists, generate a valid one-to-one assignment, and privately reveal
each participant's recipient. If a participant withdraws after the draw,
the system attempts a valid minimum-disruption reassignment without
revealing the complete assignment graph.

When deterministic algorithms establish that no valid assignment exists,
the system reports deterministic diagnostics and requests human action.

## 2. Problem statement

A basic random draw does not adequately handle: - Self-assignment. -
Repeating the same giver-to-recipient pairing from last year. - Pairing
participants who live in the same city. - A participant withdrawing
after assignments have been distributed. - The privacy risk of exposing
assignments during manual recovery.

The hard problem is not producing a random list. It is maintaining a
valid, confidential exchange when the original plan becomes infeasible.

## 3. Target users

### Organizer

creates and administers an event, configures the budget, shares the
invitation link, monitors registration/readiness, and starts the draw.

The organizer is also a participant. Organizer status does not grant
access to the assignment graph, private wishlists, or previous-year
partner data.

### Participant

Joins one or more events, supplies required profile and previous-year
information, writes a private wishlist, views only their own assignment,
and can withdraw according to the event lifecycle.

### Future audiences

Distributed corporate teams, remote-first organizations, international
families, and online communities are potential audiences. V1 is not
limited to India, but the hackathon eligibility itself is
India-specific.

## 4. Product goals

1.  Generate only assignments that satisfy all three rules unless a
    formally approved rule waiver is recorded.
2.  Give each active participant exactly one recipient and exactly one
    giver.
3.  Keep assignments, wishlists, and previous-year pairing data private.
4.  Recover from a dropout after the draw without exposing the
    assignment graph.
5.  Preserve as many old assignments as possible only after a valid
    recovery is found.
6.  Keep the mathematical engine independent of AWS.
7.  Use AWS services functionally and visibly for the hackathon.

## 5. V1 / hackathon MVP scope

### Event management

-   Support multiple independent events.
-   An account may participate in more than one event.
-   A user may be an organizer in one event and a participant in one or
    more events.
-   Organizer creates an event and sets a gift budget.
-   Each event uses one currency for its budget; shipping is not included.
-   A registration close date is the only event date in V1. Delivery
    deadline, draw date, and exchange date fields are omitted.
-   The organizer is automatically enrolled as a participant.
-   Each manually distributed invitation link is single-use and expires
    when the draw is performed. Create a separate link for each invitee.
-   Registration and event status are visible to the organizer.

### Participant onboarding

-   Authentication through Amazon Cognito.
-   Participant profile includes display name, email, city, and a
    country code. City and country are separate inputs; the backend
    combines their normalized values for the same-city rule.
-   Participant may provide the email address of the person they gifted
    to last year. If provided, it must match an email in the stored list
    of people who participated last year. This is directional data, not
    an undirected partner relationship.
-   Participant creates a wishlist with text and links, and may upload
    images for wishlist items.
-   Participants can view the display-name roster only for events they
    have joined.
-   City or country cannot be changed after draw publication in V1.

### Draw and reveal

-   Validate that a complete matching exists before publication.
-   Generate a valid assignment.
-   Store a versioned assignment set.
-   Reveal only each participant's own recipient.
-   Make the assignment available to every participant after draw
    publication.
-   Do not expose the assignment graph to the organizer.

### Dropout recovery

-   A withdrawal after publication removes the withdrawing participant
    from both giver and recipient sets.
-   Previously published assignments may be changed, including
    assignments participants have already viewed.
-   Validity and privacy take priority over preserving old pairings.
-   Among valid recoveries, minimize the number of changed assignments
    where possible.
-   If no valid recovery exists, do not publish a partial result; open
    a recovery case with deterministic diagnostics for human action.
-   Human resolution may add a participant, postpone, cancel, or propose
    a formal rule waiver; removing a participant is not an allowed
    resolution action. A waiver requires a separately approved process
    and is never automatic.

### Privacy

-   A participant sees only their own assignment and their assigned
    recipient's wishlist.
-   The organizer has no assignment-graph access.
-   Previous-year recipient information is not visible to other users.

## 6. V2 scope --- explicitly deferred

1.  Anonymous Santa-to-recipient messaging.
2.  Gift commitment protection, including purchased/dispatched status
    and assignment locking.

These features are not part of the hackathon MVP. Do not implement them
unless the product owner changes scope.

## 7. Explicit V1 non-goals

-   AI-generated gift recommendations.
-   Payment collection or splitting.
-   Courier/shipping integrations.
-   Gift purchase or dispatch tracking.
-   Anonymous messaging.
-   Native Android or iOS apps.
-   Automated invitation email distribution.
-   Public display of the complete draw.
-   Additional assignment restrictions beyond the three locked rules.

Assignment-available and assignment-changed notifications appear in the
participant dashboard and contain no recipient identity or other
assignment details. Do not send them by email or SMS.

## 8. Product principles

-   **Correctness before convenience:** no assignment is published
    without satisfying the rules or a formally approved waiver.
-   **Privacy by architecture:** server-side authorization, not UI
    hiding.
-   **Mystery preservation:** no public assignment graph or organizer
    override.
-   **Graceful failure:** explain infeasibility and request human action
    rather than silently relaxing rules.
-   **Portability:** business rules and the assignment engine do not
    depend on AWS.
-   **Minimal MVP:** prioritize a working complete workflow over
    peripheral features.

## 9. Success measures

Measure actual outcomes; do not invent targets:

-   Number and percentage of draw attempts producing a valid matching.
-   Unapproved assignment-rule waivers (target: zero).
-   Unauthorized assignment-data access (target: zero).
-   Recovery success rate on feasible test cases.
-   Number of assignments changed during recovery.
-   Recovery execution time.
-   Number of correctly detected infeasible cases.
-   End-to-end completion of event creation, joining, wishlist, draw,
    reveal, and dropout recovery.

## 10. Budget and deadlines

-   Event gift budget is a core feature.
-   Each event uses one currency; no currency conversion is required
    within an event.
-   Shipping is excluded from the gift budget.
-   The registration close date is the only V1 event date.
-   Do not require delivery address collection in V1.
