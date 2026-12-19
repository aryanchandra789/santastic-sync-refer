"""
Secret Santa, Sorted — Assignment Engine v4.0 (Aligned with DATA_MODEL.md)

Pure Python Standard Library (Zero third-party dependencies — AWS Lambda ready).

4-Layer Hybrid Graph Engine + DATA_MODEL.md Domain Contract:
  Layer 1: Active participant filtering (`joined`/`confirmed` only), location
           normalization (`normalized_city_country_key` from `city` + ISO 3166-1
           alpha-2 `country_code`), O(V + E) Pigeonhole Principle & degree checks,
           one-way (directed) previous-year exclusions, and bidirectional custom
           exclusions.
  Layer 2: CSPRNG (`secrets.SystemRandom`) MRV-guided Hamiltonian cycle solver
           (zero 2-cycles) + randomized Kuhn's bipartite matching fallback.
  Layer 3: 2-Cycle-Safe 3-Tier Minimal-Disruption Dropout Repair
           (Direct Splice -> Two-Edge Swap -> Shortest Augmenting Path BFS +
           O(V + E) exact BFS fallback), returning immutable AssignmentVersion
           metadata, safe RecoveryCase diagnostics, and zero-secret Notification
           payloads for affected givers only.
  Layer 4: Privacy-preserving wishlist priority/budget filtering (`Decimal` /
           minor units, never binary float), PriorYearParticipantEmail registry
           validation, and single-use hashed Invitation token helpers.
"""

from collections import Counter, deque
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import hashlib
import hmac
import re
import secrets
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple
import uuid

_rng = secrets.SystemRandom()

# ---------------------------------------------------------------------------
# Domain Constants (aligned with DATA_MODEL.md)
# ---------------------------------------------------------------------------

PARTICIPANT_STATUS_INVITED = "invited"
PARTICIPANT_STATUS_JOINED = "joined"
PARTICIPANT_STATUS_CONFIRMED = "confirmed"
PARTICIPANT_STATUS_WITHDRAWN = "withdrawn"

VALID_PARTICIPANT_STATUSES = frozenset(
    {
        PARTICIPANT_STATUS_INVITED,
        PARTICIPANT_STATUS_JOINED,
        PARTICIPANT_STATUS_CONFIRMED,
        PARTICIPANT_STATUS_WITHDRAWN,
    }
)
ELIGIBLE_DRAW_STATUSES = frozenset(
    {
        PARTICIPANT_STATUS_JOINED,
        PARTICIPANT_STATUS_CONFIRMED,
    }
)

INVITATION_STATUS_ACTIVE = "active"
INVITATION_STATUS_USED = "used"
INVITATION_STATUS_EXPIRED = "expired"
INVITATION_STATUS_REVOKED = "revoked"

_ISO_COUNTRY_RE = re.compile(r"^[A-Za-z]{2}$")
_WHITESPACE_RE = re.compile(r"\s+")


# ---------------------------------------------------------------------------
# Typed Domain Exceptions (for RecoveryCase / API status mapping)
# ---------------------------------------------------------------------------

class InfeasibleDrawError(ValueError):
    """Raised when no valid initial assignment exists under current rules."""


class InfeasibleRecoveryError(ValueError):
    """Raised when a post-draw withdrawal cannot be repaired under current rules."""


# ---------------------------------------------------------------------------
# Normalization & Registry Helpers
# ---------------------------------------------------------------------------

def normalize_email(email: str) -> str:
    """Normalizes an email address for comparison and registry lookup."""
    cleaned = (email or "").strip().lower()
    if not cleaned or "@" not in cleaned:
        raise ValueError(f"Invalid email address: '{email}'.")
    return cleaned


def compute_normalized_city_country_key(city: str, country_code: str) -> str:
    """
    Computes the canonical `normalized_city_country_key` defined in DATA_MODEL.md
    from separate `city` and ISO 3166-1 alpha-2 `country_code` inputs.

    Example: ("  New   Delhi ", "in") -> "new delhi|in"
    """
    norm_city = _WHITESPACE_RE.sub(" ", (city or "").strip().lower())
    if not norm_city:
        raise ValueError("Participant is missing a valid 'city'.")

    norm_country = (country_code or "").strip().upper()
    if not _ISO_COUNTRY_RE.match(norm_country):
        raise ValueError(
            f"Invalid ISO 3166-1 alpha-2 country_code: '{country_code}'. "
            "Expected a 2-letter code such as 'IN' or 'US'."
        )
    return f"{norm_city}|{norm_country.lower()}"


def _extract_location_key(record: Any, uid: str) -> str:
    """
    Resolves `normalized_city_country_key` from either:
      - a participant/location dict with `normalized_city_country_key`
      - a participant/location dict with separate `city` and `country_code`
      - a `(city, country_code)` 2-tuple
      - a precomputed `"city|cc"` string key
    """
    if isinstance(record, dict):
        precomputed = record.get("normalized_city_country_key")
        if precomputed is not None and str(precomputed).strip():
            raw_key = str(precomputed).strip().lower()
            parts = raw_key.split("|")
            if len(parts) != 2 or not parts[0].strip() or not _ISO_COUNTRY_RE.match(parts[1].strip()):
                raise ValueError(
                    f"Participant '{uid}' has invalid normalized_city_country_key: '{precomputed}'."
                )
            return compute_normalized_city_country_key(parts[0], parts[1])
        return compute_normalized_city_country_key(
            record.get("city", ""),
            record.get("country_code", ""),
        )

    if isinstance(record, (tuple, list)) and len(record) == 2:
        return compute_normalized_city_country_key(str(record[0]), str(record[1]))

    if isinstance(record, str) and "|" in record:
        parts = record.split("|", 1)
        return compute_normalized_city_country_key(parts[0], parts[1])

    raise ValueError(
        f"Participant '{uid}' must provide both 'city' and 'country_code' "
        "(or a valid 'normalized_city_country_key' formatted as 'city|cc')."
    )


def _extract_user_id(participant: Dict[str, Any]) -> str:
    """
    Uses stable `user_id` (Cognito `sub` / internal ID) per DATA_MODEL.md.
    Falls back to `id` only if `user_id` is absent.
    """
    raw = participant.get("user_id")
    if raw is None:
        raw = participant.get("id")
    uid = str(raw or "").strip()
    if not uid:
        raise ValueError("Every participant must have a non-empty stable 'user_id'.")
    return uid


def filter_active_participants(
    participants: Sequence[Dict[str, Any]],
    eligible_statuses: Iterable[str] = ELIGIBLE_DRAW_STATUSES,
) -> List[Dict[str, Any]]:
    """
    Filters `EventParticipant` records according to DATA_MODEL.md lifecycle rules.
    Only participants whose `participant_status` is in `eligible_statuses`
    (default: `joined` or `confirmed`) enter the draw; `invited` and `withdrawn`
    members are excluded.
    """
    allowed = {s.strip().lower() for s in eligible_statuses}
    active: List[Dict[str, Any]] = []
    for p in participants:
        status = str(p.get("participant_status", PARTICIPANT_STATUS_CONFIRMED)).strip().lower()
        if status not in VALID_PARTICIPANT_STATUSES:
            raise ValueError(
                f"Invalid participant_status '{status}'. "
                f"Expected one of {sorted(VALID_PARTICIPANT_STATUSES)}."
            )
        if status in allowed:
            active.append(p)
    return active


def validate_previous_year_recipient_email(
    recipient_email: Optional[str],
    prior_year_participant_emails: Iterable[str],
) -> Optional[str]:
    """
    Validates an optional `previous_year_recipient_email` against the backend-only
    `PriorYearParticipantEmail` registry defined in DATA_MODEL.md.
    Returns the normalized email or None if blank.
    """
    if recipient_email is None or not str(recipient_email).strip():
        return None

    norm_email = normalize_email(recipient_email)
    registry = {normalize_email(e) for e in prior_year_participant_emails}
    if norm_email not in registry:
        raise ValueError(
            "Previous-year recipient email was not found in the prior-year participant registry."
        )
    return norm_email


def resolve_previous_year_exclusions(
    participants: Sequence[Dict[str, Any]],
    prior_year_participant_emails: Optional[Iterable[str]] = None,
) -> List[Tuple[str, str]]:
    """
    Converts private per-participant `previous_year_recipient_email_normalized`
    values into directed (one-way) `(giver_user_id, recipient_user_id)` tuples.

    Rule: If A drew B last year, `(A, B)` is blocked this year, while `(B, A)`
    remains allowed unless blocked by location or custom exclusions.
    """
    email_to_user_id: Dict[str, str] = {}
    for p in participants:
        uid = _extract_user_id(p)
        raw_email = p.get("email_normalized") or p.get("email")
        if raw_email and str(raw_email).strip():
            email_to_user_id[normalize_email(str(raw_email))] = uid

    registry = (
        {normalize_email(e) for e in prior_year_participant_emails}
        if prior_year_participant_emails is not None
        else None
    )

    directed_pairs: List[Tuple[str, str]] = []
    for p in participants:
        giver_uid = _extract_user_id(p)
        prev_email = (
            p.get("previous_year_recipient_email_normalized")
            or p.get("previous_year_recipient_email")
        )
        if not prev_email or not str(prev_email).strip():
            continue

        norm_prev = normalize_email(str(prev_email))
        if registry is not None and norm_prev not in registry:
            raise ValueError(
                "Previous-year recipient email was not found in the prior-year participant registry."
            )

        recipient_uid = email_to_user_id.get(norm_prev)
        if recipient_uid and recipient_uid != giver_uid:
            directed_pairs.append((giver_uid, recipient_uid))

    return directed_pairs


def _normalize_blocked_edges(
    last_year_pairs: Iterable[Tuple[str, str]] = (),
    custom_exclusions: Iterable[Tuple[str, str]] = (),
    custom_exclusions_bidirectional: bool = True,
) -> Set[Tuple[str, str]]:
    """
    Builds the set of forbidden directed edges `(giver_user_id, recipient_user_id)`:
      - `last_year_pairs` are ALWAYS one-way (directed): `(A, B)` blocks `A -> B`
        while still allowing `B -> A`.
      - `custom_exclusions` are bidirectional by default (`(A, B)` blocks both
        `A -> B` and `B -> A`), following engine rules.
    """
    blocked: Set[Tuple[str, str]] = set()

    for pair in last_year_pairs:
        a, b = str(pair[0]).strip(), str(pair[1]).strip()
        if a and b:
            blocked.add((a, b))

    for pair in custom_exclusions:
        a, b = str(pair[0]).strip(), str(pair[1]).strip()
        if a and b:
            blocked.add((a, b))
            if custom_exclusions_bidirectional:
                blocked.add((b, a))

    return blocked


def _two_cycle_pairs(assignment: Dict[str, str]) -> Set[Tuple[str, str]]:
    pairs: Set[Tuple[str, str]] = set()
    for g, r in assignment.items():
        if assignment.get(r) == g and g < r:
            pairs.add((g, r))
    return pairs


def _has_two_cycle(assignment: Dict[str, str]) -> bool:
    return any(assignment.get(r) == g for g, r in assignment.items())


def _is_valid_edge(
    giver: str,
    receiver: str,
    location_map: Dict[str, str],
    blocked: Set[Tuple[str, str]],
) -> bool:
    return (
        giver != receiver
        and location_map[giver] != location_map[receiver]
        and (giver, receiver) not in blocked
    )


# ---------------------------------------------------------------------------
# Layer 1: Pre-Flight Validation & Directed Constraint Graph Builder
# ---------------------------------------------------------------------------

def build_allowed_graph(
    participants: Sequence[Dict[str, Any]],
    last_year_pairs: Iterable[Tuple[str, str]] = (),
    custom_exclusions: Iterable[Tuple[str, str]] = (),
    custom_exclusions_bidirectional: bool = True,
    prior_year_participant_emails: Optional[Iterable[str]] = None,
    eligible_statuses: Iterable[str] = ELIGIBLE_DRAW_STATUSES,
) -> Tuple[Dict[str, List[str]], Dict[str, str], Set[Tuple[str, str]]]:
    """
    Layer 1: O(V + E) Pre-Flight Validator & Directed Constraint Graph Builder.

    Steps:
      1. Filter `participants` to active eligible statuses (`joined`/`confirmed`).
      2. Require `N >= 3` active participants and unique stable `user_id`s.
      3. Compute `normalized_city_country_key` (`city` + ISO `country_code`) per
         participant and enforce the Pigeonhole Principle (`count <= floor(N / 2)`).
      4. Merge one-way previous-year exclusions (from both explicit `last_year_pairs`
         and private `previous_year_recipient_email_normalized` fields) with
         bidirectional `custom_exclusions`.
      5. Verify every participant has `out_degree >= 1` and `in_degree >= 1`.
    """
    active = filter_active_participants(participants, eligible_statuses=eligible_statuses)
    n = len(active)
    if n < 3:
        raise InfeasibleDrawError(
            "Need at least 3 active (joined/confirmed) participants for an anonymous draw."
        )

    ids: List[str] = []
    location_map: Dict[str, str] = {}
    for p in active:
        uid = _extract_user_id(p)
        if uid in location_map:
            raise ValueError(f"Duplicate participant user_id detected: '{uid}'.")
        location_map[uid] = _extract_location_key(p, uid)
        ids.append(uid)

    # Pigeonhole Principle check on normalized_city_country_key
    loc_counts = Counter(location_map.values())
    for loc_key, count in loc_counts.items():
        if count > n // 2:
            raise InfeasibleDrawError(
                f"Impossible draw: {count} of {n} active participants share location "
                f"'{loc_key}' (maximum allowed is {n // 2})."
            )

    inferred_last_year = resolve_previous_year_exclusions(
        active,
        prior_year_participant_emails=prior_year_participant_emails,
    )
    all_last_year = list(last_year_pairs) + inferred_last_year

    blocked = _normalize_blocked_edges(
        last_year_pairs=all_last_year,
        custom_exclusions=custom_exclusions,
        custom_exclusions_bidirectional=custom_exclusions_bidirectional,
    )

    graph: Dict[str, List[str]] = {}
    in_degree: Dict[str, int] = {uid: 0 for uid in ids}

    for g in ids:
        allowed = [r for r in ids if _is_valid_edge(g, r, location_map, blocked)]
        if not allowed:
            raise InfeasibleDrawError(
                "No valid recipient available for at least one active participant under current rules."
            )
        graph[g] = allowed
        for r in allowed:
            in_degree[r] += 1

    for deg in in_degree.values():
        if deg == 0:
            raise InfeasibleDrawError(
                "No valid giver can be assigned to at least one active participant under current rules."
            )

    return graph, location_map, blocked


# ---------------------------------------------------------------------------
# Layer 2: Initial Draw Solvers (MRV Hamiltonian Cycle + Kuhn's Fallback)
# ---------------------------------------------------------------------------

def _solve_hamiltonian_cycle_mrv(
    graph: Dict[str, List[str]],
    max_steps: int = 5000,
) -> Optional[Dict[str, str]]:
    """
    Primary Solver: Capped MRV-guided backtracking for a single closed
    Hamiltonian cycle. Guarantees zero 2-cycles (A <-> B) for all N >= 3.
    """
    nodes = list(graph.keys())
    n = len(nodes)
    adj_sets = {u: set(neighbors) for u, neighbors in graph.items()}

    min_deg = min(len(graph[u]) for u in nodes)
    start_candidates = [u for u in nodes if len(graph[u]) == min_deg]
    start = _rng.choice(start_candidates)

    visited = {start}
    path = [start]
    steps = 0

    def backtrack(curr: str) -> bool:
        nonlocal steps
        steps += 1
        if steps > max_steps:
            return False

        if len(path) == n:
            return start in adj_sets[curr]

        candidates = [nxt for nxt in graph[curr] if nxt not in visited]
        if not candidates:
            return False

        _rng.shuffle(candidates)
        candidates.sort(
            key=lambda u: sum(1 for w in graph[u] if w not in visited)
        )

        for nxt in candidates:
            visited.add(nxt)
            path.append(nxt)
            if backtrack(nxt):
                return True
            path.pop()
            visited.remove(nxt)
            if steps > max_steps:
                return False

        return False

    if backtrack(start):
        return {path[i]: path[(i + 1) % n] for i in range(n)}

    return None


def _solve_kuhn_bipartite(graph: Dict[str, List[str]]) -> Optional[Dict[str, str]]:
    """
    Guaranteed Fallback: Randomized Kuhn's DFS augmenting-path bipartite
    matching (O(V * E)). Guaranteed to find a perfect matching if one exists.
    """
    givers = list(graph.keys())
    _rng.shuffle(givers)

    shuffled_adj: Dict[str, List[str]] = {}
    for g in givers:
        neighbors = list(graph[g])
        _rng.shuffle(neighbors)
        shuffled_adj[g] = neighbors

    match_receiver_to_giver: Dict[str, str] = {}

    def dfs(giver: str, seen_receivers: Set[str]) -> bool:
        for receiver in shuffled_adj[giver]:
            if receiver in seen_receivers:
                continue
            seen_receivers.add(receiver)
            if (
                receiver not in match_receiver_to_giver
                or dfs(match_receiver_to_giver[receiver], seen_receivers)
            ):
                match_receiver_to_giver[receiver] = giver
                return True
        return False

    for g in givers:
        if not dfs(g, set()):
            return None

    return {giver: receiver for receiver, giver in match_receiver_to_giver.items()}


def build_assignment_notifications(
    event_id: str,
    recipient_user_ids: Iterable[str],
    notification_type: str = "assignment_available",
    created_at: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    Creates privacy-safe in-app `Notification` payloads conforming to DATA_MODEL.md.
    NEVER includes the assigned recipient's name or secret assignment details.
    """
    if notification_type not in {"assignment_available", "assignment_changed"}:
        raise ValueError(f"Unsupported notification type: '{notification_type}'.")

    timestamp = created_at or datetime.now(timezone.utc).isoformat()
    message = (
        "Your Secret Santa assignment is now available. Open the event to view your match."
        if notification_type == "assignment_available"
        else "Your Secret Santa assignment was updated following a group change. Please re-check your match."
    )

    notices: List[Dict[str, Any]] = []
    for uid in recipient_user_ids:
        notices.append(
            {
                "notification_id": str(uuid.uuid4()),
                "event_id": event_id,
                "recipient_user_id": uid,
                "type": notification_type,
                "created_at": timestamp,
                "read_at": None,
                "message": message,
            }
        )
    return notices


def generate_assignments(
    participants: Sequence[Dict[str, Any]],
    last_year_pairs: Iterable[Tuple[str, str]] = (),
    custom_exclusions: Iterable[Tuple[str, str]] = (),
    custom_exclusions_bidirectional: bool = True,
    prior_year_participant_emails: Optional[Iterable[str]] = None,
    eligible_statuses: Iterable[str] = ELIGIBLE_DRAW_STATUSES,
    event_id: Optional[str] = None,
    max_steps: int = 5000,
) -> Dict[str, Any]:
    """
    Runs Layer 1 + Layer 2 to produce an immutable candidate draw snapshot.

    Returns:
      {
        "assignments": {giver_user_id: recipient_user_id, ...},   # backend-only
        "participant_count": int,
        "strategy": "hamiltonian_cycle_mrv" | "kuhn_bipartite_fallback",
        "algorithm_metadata": {...},                              # safe for AssignmentVersion
        "notifications": [...]                                    # zero-secret notices (if event_id supplied)
      }
    """
    graph, _, _ = build_allowed_graph(
        participants=participants,
        last_year_pairs=last_year_pairs,
        custom_exclusions=custom_exclusions,
        custom_exclusions_bidirectional=custom_exclusions_bidirectional,
        prior_year_participant_emails=prior_year_participant_emails,
        eligible_statuses=eligible_statuses,
    )

    assignments = _solve_hamiltonian_cycle_mrv(graph, max_steps=max_steps)
    strategy = "hamiltonian_cycle_mrv"
    if assignments is None:
        assignments = _solve_kuhn_bipartite(graph)
        strategy = "kuhn_bipartite_fallback"

    if assignments is None:
        raise InfeasibleDrawError(
            "No valid draw exists with the current location and exclusion rules."
        )

    metadata = {
        "strategy": strategy,
        "participant_count": len(assignments),
        "has_two_cycles": _has_two_cycle(assignments),
    }

    notifications = (
        build_assignment_notifications(
            event_id=event_id,
            recipient_user_ids=assignments.keys(),
            notification_type="assignment_available",
        )
        if event_id
        else []
    )

    return {
        "assignments": assignments,
        "participant_count": len(assignments),
        "strategy": strategy,
        "algorithm_metadata": metadata,
        "notifications": notifications,
    }


# ---------------------------------------------------------------------------
# Layer 3: 2-Cycle-Safe 3-Tier Minimal-Disruption Dropout Repair
# ---------------------------------------------------------------------------

def _apply_augmenting_path(
    surviving: Dict[str, str],
    path: Sequence[Tuple[str, str]],
) -> Dict[str, str]:
    candidate = dict(surviving)
    for g, r in path:
        candidate[g] = r
    return candidate


def handle_dropout(
    current_assignments: Dict[str, str],
    withdrawn_user_id: str,
    location_map: Dict[str, Any],
    last_year_pairs: Iterable[Tuple[str, str]] = (),
    custom_exclusions: Iterable[Tuple[str, str]] = (),
    custom_exclusions_bidirectional: bool = True,
    event_id: Optional[str] = None,
    source_assignment_version: Optional[int] = None,
    max_bfs_states: int = 5000,
) -> Dict[str, Any]:
    """
    Layer 3: 2-Cycle-Safe 3-Tier Minimal-Disruption Dropout Repair.

    When `withdrawn_user_id` leaves (`orphan_giver -> withdrawn_user_id -> orphan_receiver`):
      - Post-withdrawal validation: `N >= 3` and Pigeonhole check on
        `normalized_city_country_key`.
      - Enforces one-way `last_year_pairs` and bidirectional `custom_exclusions`.
      - Tier 1 (`direct_splice`): 0 unaffected givers touched.
      - Tier 2 (`two_edge_swap`): 1 unaffected giver touched.
      - Tier 3 (`bfs_minimal_repair`): shortest augmenting path BFS touching
        the mathematical minimum of unaffected givers while avoiding new 2-cycles,
        with an O(V + E) exact `bfs_standard_repair` fallback.

    Returns a backend-ready payload aligned with `AssignmentVersion`,
    `RecoveryCase`, and zero-secret `Notification` entities in DATA_MODEL.md.
    """
    if withdrawn_user_id not in current_assignments:
        raise InfeasibleRecoveryError(
            f"Participant '{withdrawn_user_id}' is not in the active draw."
        )

    orphan_receiver = current_assignments[withdrawn_user_id]
    orphan_giver = next(
        (g for g, r in current_assignments.items() if r == withdrawn_user_id), None
    )
    if orphan_giver is None:
        raise InfeasibleRecoveryError(
            "Invalid assignment state: no giver is assigned to the withdrawn participant."
        )

    surviving = {
        g: r for g, r in current_assignments.items() if g != withdrawn_user_id
    }
    remaining_ids = list(surviving.keys())
    n_rem = len(remaining_ids)

    if n_rem < 3:
        raise InfeasibleRecoveryError(
            "Cannot repair: fewer than 3 active participants remain for an anonymous draw."
        )

    norm_loc: Dict[str, str] = {}
    for uid in remaining_ids:
        if uid not in location_map:
            raise ValueError(f"Missing location record for remaining participant '{uid}'.")
        norm_loc[uid] = _extract_location_key(location_map[uid], uid)

    # Re-run Pigeonhole Principle check on remaining participants' city+country keys
    loc_counts = Counter(norm_loc.values())
    for loc_key, count in loc_counts.items():
        if count > n_rem // 2:
            raise InfeasibleRecoveryError(
                f"Impossible repair: {count} of {n_rem} remaining participants share location "
                f"'{loc_key}' (maximum allowed is {n_rem // 2})."
            )

    blocked = _normalize_blocked_edges(
        last_year_pairs=last_year_pairs,
        custom_exclusions=custom_exclusions,
        custom_exclusions_bidirectional=custom_exclusions_bidirectional,
    )

    del surviving[orphan_giver]
    preexisting_two_cycles = _two_cycle_pairs(surviving)

    def _creates_new_two_cycle(candidate: Dict[str, str]) -> bool:
        return bool(_two_cycle_pairs(candidate) - preexisting_two_cycles)

    def _package(
        candidate: Dict[str, str],
        affected: List[str],
        strategy: str,
    ) -> Dict[str, Any]:
        unaffected_touched = max(0, len(affected) - 1)
        untouched_count = max(0, n_rem - len(affected))
        safe_summary = {
            "recovery_status": "succeeded",
            "strategy": strategy,
            "source_assignment_version": source_assignment_version,
            "remaining_participant_count": n_rem,
            "affected_giver_count": len(affected),
            "unaffected_touched_count": unaffected_touched,
            "untouched_giver_count": untouched_count,
            "has_two_cycles": _has_two_cycle(candidate),
        }
        notifications = (
            build_assignment_notifications(
                event_id=event_id,
                recipient_user_ids=affected,
                notification_type="assignment_changed",
            )
            if event_id
            else []
        )
        return {
            "assignments": candidate,
            "affected_givers": affected,
            "unaffected_touched_count": unaffected_touched,
            "untouched_count": untouched_count,
            "strategy": strategy,
            "recovery_status": "succeeded",
            "algorithm_metadata": safe_summary,
            "safe_diagnostic_summary": safe_summary,
            "notifications": notifications,
        }

    # --- TIER 1: Direct Splice (0 unaffected givers touched) ---
    if _is_valid_edge(orphan_giver, orphan_receiver, norm_loc, blocked):
        candidate = dict(surviving)
        candidate[orphan_giver] = orphan_receiver
        if not _creates_new_two_cycle(candidate):
            return _package(candidate, [orphan_giver], "direct_splice")

    # --- TIER 2: Two-Edge Swap (1 unaffected giver touched) ---
    existing_edges = list(surviving.items())
    _rng.shuffle(existing_edges)
    for x, y in existing_edges:
        if (
            _is_valid_edge(orphan_giver, y, norm_loc, blocked)
            and _is_valid_edge(x, orphan_receiver, norm_loc, blocked)
        ):
            candidate = dict(surviving)
            candidate[orphan_giver] = y
            candidate[x] = orphan_receiver
            if not _creates_new_two_cycle(candidate):
                return _package(candidate, [orphan_giver, x], "two_edge_swap")

    # --- TIER 3: Shortest Augmenting Path BFS (minimum unaffected givers touched) ---
    adj: Dict[str, List[str]] = {}
    for g in remaining_ids:
        neighbors = [r for r in remaining_ids if _is_valid_edge(g, r, norm_loc, blocked)]
        _rng.shuffle(neighbors)
        adj[g] = neighbors

    rev_match = {r: g for g, r in surviving.items()}

    queue = deque([(orphan_giver, [], frozenset())])
    fallback_with_two_cycle: Optional[Dict[str, Any]] = None
    states_explored = 0

    while queue and states_explored < max_bfs_states:
        curr_g, path, used_r = queue.popleft()
        states_explored += 1

        for next_r in adj[curr_g]:
            if next_r in used_r:
                continue

            new_path = path + [(curr_g, next_r)]

            if next_r == orphan_receiver:
                candidate = _apply_augmenting_path(surviving, new_path)
                affected = [g for g, _ in new_path]
                if not _creates_new_two_cycle(candidate):
                    return _package(candidate, affected, "bfs_minimal_repair")
                if fallback_with_two_cycle is None:
                    fallback_with_two_cycle = _package(
                        candidate, affected, "bfs_minimal_repair_with_2cycle"
                    )
                continue

            matched_g = rev_match.get(next_r)
            if matched_g is not None:
                queue.append((matched_g, new_path, used_r | {next_r}))

    if fallback_with_two_cycle is not None:
        return fallback_with_two_cycle

    # O(V + E) exact standard BFS fallback if state cap is reached on very large groups
    parent_g: Dict[str, str] = {}
    visited_r: Set[str] = set()
    q = deque([orphan_giver])
    found = False
    while q and not found:
        g = q.popleft()
        for r in adj[g]:
            if r in visited_r:
                continue
            visited_r.add(r)
            parent_g[r] = g
            if r == orphan_receiver:
                found = True
                break
            if r in rev_match:
                q.append(rev_match[r])

    if found:
        path = []
        r = orphan_receiver
        while True:
            g = parent_g[r]
            path.append((g, r))
            if g == orphan_giver:
                break
            r = surviving[g]
        path.reverse()
        candidate = _apply_augmenting_path(surviving, path)
        affected = [g for g, _ in path]
        return _package(candidate, affected, "bfs_standard_repair")

    raise InfeasibleRecoveryError(
        "No valid reassignment exists after withdrawal under current rules."
    )


# ---------------------------------------------------------------------------
# Layer 4: Wishlist Budget/Priority Filtering & Single-Use Hashed Invitations
# ---------------------------------------------------------------------------

def _parse_non_negative_decimal(value: Any, field_name: str) -> Decimal:
    if value is None or isinstance(value, bool):
        raise ValueError(f"Invalid {field_name}: value cannot be empty or boolean.")
    try:
        dec = Decimal(str(value).strip())
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"Invalid {field_name}: '{value}' is not a valid number.") from exc
    if not dec.is_finite() or dec < 0:
        raise ValueError(f"Invalid {field_name}: must be a finite number >= 0.")
    return dec


def _parse_priority(value: Any) -> int:
    if value is None or value == "":
        return 999
    if isinstance(value, bool):
        raise ValueError("Invalid priority: boolean values are not allowed.")
    try:
        prio = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid priority: '{value}' must be an integer.") from exc
    if prio < 1:
        raise ValueError("Invalid priority: must be an integer >= 1.")
    return prio


def filter_wishlist_by_budget(
    wishlist_items: Sequence[Dict[str, Any]],
    max_budget: Any,
    budget_currency_code: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Validates prices (finite Decimal >= 0, never binary float) and priorities
    (integer >= 1, default 999), stably sorts wishlist items by ascending
    `priority`, and splits them into `within_budget` (price <= max_budget) and
    `over_budget` (price > max_budget).

    Preserves DATA_MODEL.md wishlist item fields (`text`/`title`, optional `link`,
    optional `image_ref`, `price`, `priority`).
    """
    cap = _parse_non_negative_decimal(max_budget, "max_budget")

    parsed_rows: List[Tuple[int, int, Decimal, Dict[str, Any]]] = []
    for idx, item in enumerate(wishlist_items):
        price = _parse_non_negative_decimal(item.get("price"), "price")
        priority = _parse_priority(item.get("priority"))
        parsed_rows.append((priority, idx, price, item))

    # Stable ascending sort by priority (original insertion order breaks ties)
    parsed_rows.sort(key=lambda row: (row[0], row[1]))

    within_budget: List[Dict[str, Any]] = []
    over_budget: List[Dict[str, Any]] = []
    for _, _, price, item in parsed_rows:
        if price <= cap:
            within_budget.append(item)
        else:
            over_budget.append(item)

    result: Dict[str, Any] = {
        "within_budget": within_budget,
        "over_budget": over_budget,
    }
    if budget_currency_code is not None:
        result["budget_currency_code"] = str(budget_currency_code).strip().upper()
    return result


def generate_invite_token() -> str:
    """Generates a cryptographically strong URL-safe raw invite token (256 bits)."""
    return secrets.token_urlsafe(32)


def hash_invite_token(raw_token: str) -> str:
    """
    Returns the SHA-256 hex digest of an invitation token.
    Per DATA_MODEL.md, ONLY the token hash is stored in the `Invitation` table.
    """
    token = (raw_token or "").strip()
    if not token:
        raise ValueError("Invitation token cannot be empty.")
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_invitation_record(
    event_id: str,
    created_by: str,
    expires_at: str,
    created_at: Optional[str] = None,
) -> Tuple[str, Dict[str, Any]]:
    """
    Creates a single-use `Invitation` record aligned with DATA_MODEL.md:
      - Returns `(raw_token, invitation_record)`.
      - `raw_token` is sent once in the invite link and NEVER persisted.
      - `invitation_record` stores only `token_hash` and sets `expires_at`
        to the event draw time.
    """
    raw_token = generate_invite_token()
    record = {
        "invitation_id": str(uuid.uuid4()),
        "event_id": str(event_id).strip(),
        "token_hash": hash_invite_token(raw_token),
        "created_by": str(created_by).strip(),
        "created_at": created_at or datetime.now(timezone.utc).isoformat(),
        "expires_at": str(expires_at).strip(),
        "used_at": None,
        "status": INVITATION_STATUS_ACTIVE,
    }
    return raw_token, record


def _parse_iso_utc(iso_str: str) -> datetime:
    dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def verify_invitation_token(
    raw_token: str,
    invitation_record: Dict[str, Any],
    now_iso: Optional[str] = None,
    event_drawn: bool = False,
) -> bool:
    """
    Verifies a single-use invitation link against its stored `Invitation` record:
      1. Event has not yet been drawn (`event_drawn` is False).
      2. Record status is `"active"` and `used_at` is None.
      3. Current UTC time is strictly before `expires_at`.
      4. Constant-time comparison of SHA-256 token hashes succeeds.
    """
    if event_drawn:
        return False
    if invitation_record.get("status") != INVITATION_STATUS_ACTIVE:
        return False
    if invitation_record.get("used_at") is not None:
        return False

    stored_hash = str(invitation_record.get("token_hash", "")).strip()
    if not stored_hash or not raw_token or not raw_token.strip():
        return False

    try:
        candidate_hash = hash_invite_token(raw_token)
        now_dt = _parse_iso_utc(now_iso) if now_iso else datetime.now(timezone.utc)
        exp_dt = _parse_iso_utc(str(invitation_record["expires_at"]))
    except (KeyError, ValueError):
        return False

    if now_dt >= exp_dt:
        return False

    return hmac.compare_digest(candidate_hash, stored_hash)
