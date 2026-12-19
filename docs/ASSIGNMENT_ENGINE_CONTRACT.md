# Assignment Engine Integration Contract

## 1. Purpose

The assignment engine is the sole mathematical authority for initial
draw feasibility, assignment generation, and post-draw recovery. The
backend integrates it through a narrow Python interface.

This document specifies the finalized pure-Python integration contract
for `backend/assignment_and_repair_engine.py`.

## 2. Engine responsibilities

The engine must: - Accept a normalized list of event participants. -
Filter participants to `joined`/`confirmed` active status. - Apply exactly
the three locked rules. - Require at least three active participants. -
Determine whether a complete one-to-one assignment exists. - Generate a
complete assignment when feasible. - For recovery, remove the withdrawn
participant from both giver and recipient sides. - Find a valid
reassignment among remaining participants. - Prefer a valid solution
with the fewest changed existing giver-to-recipient edges. - Raise typed
`InfeasibleDrawError` or `InfeasibleRecoveryError` when no valid solution
exists. - Provide safe diagnostics and notifications without exposing
secret pairings to the frontend.

The engine must not: - Call AWS services or external services. - Send
notifications. - Persist assignment records. - Decide privacy
permissions. - Relax business rules. - Publish or commit a mapping.

## 3. Input data

A normalized participant record is a dictionary containing:

  --------------------------------------------------------------------------------
  Field                                        Meaning
  -------------------------------------------- -----------------------------------
  `user_id`                                    Stable internal user ID

  `email_normalized`                           Participant email used to match
                                               previous-year recipient input

  `city`                                       Raw or normalized city input

  `country_code`                               ISO 3166-1 alpha-2 country code

  `previous_year_recipient_email_normalized`   Optional normalized email of
                                               the person this participant
                                               gifted to last year
  --------------------------------------------------------------------------------

Initial draw input: - A participant sequence. - Optional explicit
`last_year_pairs`, if the backend already resolved them. - Optional
prior-year email registry for validation. - Optional eligible statuses.
The default eligible statuses are `joined` and `confirmed`.

Recovery input additionally includes: - Current published assignment
mapping. - Withdrawn participant ID. - A location mapping keyed by
participant ID. - Optional source assignment version. - Optional
explicit previous-year pairs and custom exclusions.

Do not pass wishlist contents, street addresses, phone numbers,
authentication tokens, or unrelated profile data to the engine.

## 4. Required rule semantics

For every proposed edge `giver → recipient`: 1. `giver != recipient`. 2.
`recipient.email_normalized != giver.previous_year_recipient_email_normalized`.
3. `giver.normalized_city_country_key != recipient.normalized_city_country_key`.

Rule 2 is directional. If A's previous-year recipient email identifies
B, A → B is blocked. B → A is not blocked by A's record.

No separate reciprocal-pairing restriction exists.

## 5. Output contract

Initial-draw result shape from `generate_assignments(...)`:

``` json
{
  "assignments": {
    "giver-id": "recipient-id"
  },
  "participant_count": 8,
  "strategy": "hamiltonian_cycle_mrv",
  "algorithm_metadata": {
    "strategy": "hamiltonian_cycle_mrv",
    "participant_count": 8,
    "has_two_cycles": false
  },
  "notifications": []
}
```

The engine does not return a generic status object or an
`INDETERMINATE` result. It raises `InfeasibleDrawError` for proven
infeasible or insufficient initial constraints and raises `ValueError`
subclasses or `ValueError` for malformed normalized input.
`generate_assignments(...)` uses MRV Hamiltonian-cycle search with a
`max_steps` cap, then a guaranteed Kuhn augmenting-path fallback.
If the fallback cannot find a perfect matching, it raises
`InfeasibleDrawError`.

For success, the assignment dictionary must contain exactly one outgoing
and one incoming edge per active participant. The independent backend
validator remains mandatory.

## 6. Initial draw behavior

-   Check feasibility.
-   Generate a valid complete matching.
-   If multiple valid matchings exist, use a documented
    randomization/tie-break approach.
-   Do not claim uniform sampling over all valid permutations unless the
    implementation proves it.
-   Return no partial mapping.

## 7. Recovery behavior

1.  Remove the withdrawn participant from giver set and recipient set.
2.  Retain the current assignment version as the baseline.
3.  Recompute a valid complete matching among remaining participants.
4.  Validity is the first priority.
5.  Among valid matchings, minimize the number of giver-to-recipient
    edges that differ from the previous version, excluding the withdrawn
    participant's edges.
6.  If several equally optimal solutions exist, apply a documented
    tie-break policy.
7.  Previously viewed assignments are eligible to change. There is no
    "seen assignment is locked" rule.
8.  Do not use gift-purchase/dispatch locks in V1; that is a V2 feature.

A simple objective is:

`minimize count(new_assignment[giver] != old_assignment[giver])`

subject to all three rules and the one-in/one-out constraints.

## 8. Independent validation

Backend must independently verify: - All active participants appear
exactly once as giver. - All active participants appear exactly once as
recipient. - No self-assignment. - No repeated directed previous-year
pairing. - No same-city-and-country pairing. - No withdrawn participant
appears in the mapping. - Assignment count equals active participant
count.

If validation fails, do not commit. Treat it as an engine/integration
defect.

## 9. Finalized Python interface

The backend imports the engine through an adapter around these public
entry points:

- `normalize_email(email) -> str`
- `compute_normalized_city_country_key(city, country_code) -> str`
- `filter_active_participants(participants, eligible_statuses=...)`
- `validate_previous_year_recipient_email(recipient_email, registry)`
- `resolve_previous_year_exclusions(participants, prior_year_registry=None)`
- `build_allowed_graph(...) -> (graph, location_map, blocked_edges)`
- `generate_assignments(...) -> dict`
- `handle_dropout(...) -> dict`
- `build_assignment_notifications(...) -> list`
- `filter_wishlist_by_budget(wishlist_items, max_budget, budget_currency_code=None)`
- `create_invitation_record(...) -> (raw_token, invitation_record)`
- `verify_invitation_token(...) -> bool`

The canonical location key is `"city_lower|country_lower"`, for example
`"new delhi|in"`. The country code is ISO 3166-1 alpha-2, and the
engine normalizes city whitespace/case and country case.

The engine has optional custom-exclusion arguments for low-level testing.
They must receive no values from the V1 application. V1 uses only the
three locked baseline rules.

Recovery success is returned by `handle_dropout(...)` with fields
including `assignments`, `affected_givers`,
`unaffected_touched_count`, `strategy`, `recovery_status`,
`algorithm_metadata`, `safe_diagnostic_summary`, and privacy-safe
`notifications`. Its three tiers are `direct_splice`,
`two_edge_swap`, and `bfs_minimal_repair`, with
`bfs_standard_repair` as an exact fallback.

No complete assignment graph is included in API-facing diagnostics.

## 10. Concurrency and commit

The engine is a pure computation step. The backend owns: - Consistent
input snapshot. - Assignment version. - Conditional commit. -
Transactional persistence. - State transition. - Notifications. - Access
control.

If the event version changes while the solver runs, reject the stale
commit and recompute against the latest state.

## 11. Diagnostics

Safe diagnostics may include: - Participant count. - Count of candidates
per participant. - Number of participants with zero eligible
recipients. - High-level reason categories. - Solver status and runtime.

Do not send raw email addresses, display names, or full assignment
mappings to the organizer.
