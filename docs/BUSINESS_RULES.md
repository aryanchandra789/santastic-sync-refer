# Business Rules

**This document is authoritative for assignment rules.**

## 1. The only three assignment restrictions

### Rule 1 --- No self-assignment

For every active participant `p`, the assignment `p → p` is forbidden.

### Rule 2 --- No repeat of the same directed giver-to-recipient pairing

The previous-year input records the person whom the participant **gave a
gift to** last year.

If participant A gave a gift to participant B last year:

-   Previous year: `A → B`
-   Prohibited this year: `A → B`
-   Allowed by this rule: `B → A`

The restriction is directional. Do not convert it into an undirected
"these two people were partners" exclusion.

Required participant-facing wording should be equivalent to:

> What is the email address of the person you gave a gift to last year?

Do not label the field merely "previous partner" unless the direction is
made explicit elsewhere.

The input is an email address because the product owner selected email
as the identifier for this purpose. Normalize it consistently before
comparison. It is private participant data. The field is optional. If
provided, verify it against the backend's registry of email addresses
for participants from the prior year; reject an address not in that
registry.

### Rule 3 --- No same-city pairing

A giver and recipient cannot share the same city-and-country identity.

Participants enter city and country as separate fields. Represent
country as an ISO 3166-1 alpha-2 code. The backend normalizes both
values and constructs the logical comparison key:

`normalized_city + normalized_country_code`

Examples: - Hyderabad, India and Hyderabad, India: same city identity;
pairing prohibited. - Hyderabad, India and Hyderabad, Pakistan:
different city-country identities; not prohibited by this rule. - Paris,
France and Paris, Texas, USA: different city-country identities; not
prohibited by this rule.

The app is intended for international use. Do not hard-code India or
assume every country uses the same city naming conventions.

The engine collapses city whitespace, lowercases city text, uppercases
and validates the two-letter country code, and constructs
`"<city_lower>|<country_lower>"` as the canonical comparison key.
Do not silently add a geographic radius, metropolitan-area, state, or
neighboring-city restriction.

## 2. No additional restrictions

The MVP has exactly the three rules above.
They are the baseline rules. A formally approved human waiver is a
separately recorded exception, not an additional assignment rule, and
must never be applied automatically.

In particular: - There is no separate ban on reciprocal assignments. -
There are no arbitrary user-defined exclusions. - There is no family,
colleague, gender, relationship, or wishlist-based assignment
restriction. - Do not invent a "no two-cycle" or "no swap" constraint.

A reciprocal assignment is allowed unless one of the three actual rules
independently prohibits one of its directed edges.

## 3. One-to-one exchange invariant

For a published event with `N` active participants: - Every active
participant appears exactly once as a giver. - Every active participant
appears exactly once as a recipient. - Every giver has exactly one
recipient. - Every recipient has exactly one giver. - No withdrawn
participant appears on either side. - Exactly `N` directed assignments
exist.

This is a constrained permutation / perfect matching problem.

## 4. Previous-year email handling

-       Each participant may submit the email of the person they gifted to last
    year.
-   The email must be normalized consistently (at minimum trim
    surrounding whitespace and apply the chosen case-normalization
    policy).
-   The participant's previous-year email must not be shown to the
    organizer or other participants.
-   If the person is not in the current event, the restriction simply
    blocks no current candidate.
-   The field is optional for a participant without a prior-year
    recipient.
-   If provided, the email must match the stored list of people who
    participated last year.

## 5. City and country handling

-   City and country are required to apply Rule 3.
-   Country uses an ISO 3166-1 alpha-2 code.
-   City and country are entered separately; the backend combines their
    normalized values for the comparison key.
-   City identity is whitespace-collapsed and lowercased consistently.
-   Same-city comparison is on the city-country pair, not city text
    alone.
-   Alias handling (for example, abbreviations, alternate spellings,
    transliteration) is not yet selected.
-   Do not infer a city from IP address or device location.

## 6. Initial draw

-   Draw uses the active confirmed participant set.
-   The engine must establish feasibility before publication.
-   A complete valid matching is required.
-   An independent validator must verify the result.
-   A partial or invalid draw must never be published.
-   Randomness/tie-breaking strategy must be documented by the engine
    implementation. Do not claim uniform random sampling unless it is
    mathematically established.

## 7. Post-draw dropout

-   Only the participant may withdraw themselves.
-   Clicking **Withdraw/Drop Out** immediately withdraws that
    participant; no organizer action or separate confirmation step is
    required.
-   A withdrawal removes the participant as both giver and recipient.
-   All previously published assignments are eligible to change,
    including assignments already viewed.
-   The first objective is to find a valid one-to-one assignment under
    all baseline rules, except any waiver that has been formally
    approved and recorded.
-   Among valid solutions, minimize the number of changed existing
    giver-to-recipient edges where possible.
-   If several equally optimal solutions exist, a documented
    tie-break/randomization policy may select one.
-   A new assignment version must be committed atomically.
-   Only the current assignment version is authoritative for participant
    access.
-   The complete old and new assignment graphs remain private.

## 8. Event budget and dates

-   Gift budget is a core event setting.
-   Each event uses one currency; no currency conversion is required
    within an event.
-   Shipping is excluded from the gift budget.
-   The registration close date is the only V1 event date.
-   Delivery deadline, draw date, and exchange date fields are omitted.
-   City or country changes after draw publication are out of scope for
    V1.
-   Do not require delivery addresses in V1.

## 9. Invitation links

-   Invitation links are distributed manually.
-   Each link can be used once by one participant.
-   An unused link expires when the event draw is performed.

## 10. Organizer rules

-   Organizer is a participant.
-   Organizer has no assignment-graph access.
-   Organizer cannot see private wishlists or previous-year recipient
    emails.
-   Organizer may perform event-administration actions and see
    operational status.
-   As an event participant, the organizer can see the display-name
    roster only for an event they have joined, under the same rules as
    other participants.
-   Display names are the default roster fields; any additional profile
    fields require an explicit policy decision.
-   The roster never exposes email addresses, wishlists, previous-year
    recipient data, or assignment information.

## 11. Failure policy

If no valid matching exists: - Do not relax a rule automatically. -
Report deterministic infeasibility/diagnostics. - Human resolution may
add a participant, postpone, cancel, or propose a formal rule waiver;
removing a participant is not an allowed resolution action. - A waiver
requires an explicit human approval/consent process, which must be
defined before implementation. - Align any waiver support with the
assignment engine contract before enabling it.
