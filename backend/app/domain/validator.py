"""Independent deterministic assignment validator.

Per AGENTS.md, docs/ARCHITECTURE.md, and docs/ASSIGNMENT_ENGINE_CONTRACT.md Section 8:
  - Must be separate from the solver's internal checks.
  - Runs before initial draw publication and before recovery commit.
  - Verifies one-in/one-out bijection across active participants, zero withdrawn
    participants, and all three baseline rules:
      Rule 1: No self-assignment (`giver != recipient`).
      Rule 2: No repeat of directed previous-year pairing (`A -> B` blocked if A
              gifted to B last year; `B -> A` allowed unless B gifted to A).
      Rule 3: No same normalized city-and-country pairing.
  - Does NOT add any reciprocal-pairing restriction or custom exclusions.
"""

import re
from typing import Any, Mapping, Sequence

from app.errors import ValidatorViolationError

_ACTIVE_STATUSES = frozenset({"joined", "confirmed"})
_ISO_ALPHA2 = re.compile(r"^[A-Za-z]{2}$")
_WS = re.compile(r"\s+")


def _independent_normalize_email(raw: Any) -> str:
    val = str(raw or "").strip().lower()
    if not val or "@" not in val:
        raise ValidatorViolationError("Active participant has malformed normalized email.")
    return val


def _independent_location_key(city: Any, country_code: Any) -> str:
    norm_city = _WS.sub(" ", str(city or "").strip().lower())
    norm_cc = str(country_code or "").strip().upper()
    if not norm_city or not _ISO_ALPHA2.match(norm_cc):
        raise ValidatorViolationError("Active participant has invalid city or ISO country code.")
    return f"{norm_city}|{norm_cc.lower()}"


def validate_assignment_mapping(
    assignments: Mapping[str, str],
    all_event_participants: Sequence[Mapping[str, Any]],
) -> None:
    """Independently verifies a candidate assignment graph against all V1 invariants.

    Raises `ValidatorViolationError` with a zero-secret message if any check fails.
    """
    if not isinstance(assignments, Mapping):
        raise ValidatorViolationError("Candidate assignment is not a key-value mapping.")

    active_by_id: dict[str, Mapping[str, Any]] = {}
    non_active_ids: set[str] = set()

    for participant in all_event_participants:
        uid = str(participant.get("user_id") or "").strip()
        if not uid:
            raise ValidatorViolationError("Participant record is missing user_id.")
        status = str(participant.get("participant_status") or "").strip().lower()
        if status in _ACTIVE_STATUSES:
            if uid in active_by_id:
                raise ValidatorViolationError("Duplicate active participant detected.")
            active_by_id[uid] = participant
        else:
            non_active_ids.add(uid)

    active_ids = set(active_by_id.keys())
    if len(active_ids) < 3:
        raise ValidatorViolationError("Published draw requires at least 3 active participants.")

    giver_ids = set(assignments.keys())
    recipient_list = list(assignments.values())
    recipient_ids = set(recipient_list)

    # 1. No withdrawn/invited participant may appear on either side
    if giver_ids & non_active_ids or recipient_ids & non_active_ids:
        raise ValidatorViolationError("Non-active or withdrawn participant appeared in assignment.")

    # 2. One-to-one exchange invariant (bijection over active participants)
    if len(assignments) != len(active_ids):
        raise ValidatorViolationError("Assignment edge count does not match active participant count.")
    if giver_ids != active_ids:
        raise ValidatorViolationError("Giver set does not match active participant set.")
    if len(recipient_list) != len(active_ids) or recipient_ids != active_ids:
        raise ValidatorViolationError("Recipient set is not a one-to-one permutation of active participants.")

    # Precompute independent email and location maps
    email_by_id: dict[str, str] = {}
    prev_recipient_email_by_id: dict[str, str | None] = {}
    location_by_id: dict[str, str] = {}

    for uid, p in active_by_id.items():
        email_by_id[uid] = _independent_normalize_email(p.get("email_normalized"))
        raw_prev = p.get("previous_year_recipient_email_normalized")
        prev_recipient_email_by_id[uid] = (
            _independent_normalize_email(raw_prev)
            if raw_prev and str(raw_prev).strip()
            else None
        )
        location_by_id[uid] = _independent_location_key(
            p.get("city"),
            p.get("country_code"),
        )

    # 3. Verify the three baseline rules on every directed edge
    for giver_id, recipient_id in assignments.items():
        # Rule 1: No self-assignment
        if giver_id == recipient_id:
            raise ValidatorViolationError("Rule 1 violation: self-assignment detected.")

        # Rule 2: No repeat of the same directed pairing from last year
        forbidden_prev_email = prev_recipient_email_by_id[giver_id]
        if forbidden_prev_email is not None and email_by_id[recipient_id] == forbidden_prev_email:
            raise ValidatorViolationError(
                "Rule 2 violation: repeated directed previous-year pairing detected."
            )

        # Rule 3: No same-city-and-country pairing
        if location_by_id[giver_id] == location_by_id[recipient_id]:
            raise ValidatorViolationError(
                "Rule 3 violation: same city-and-country pairing detected."
            )
