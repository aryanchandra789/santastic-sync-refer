"""Privacy-safe deterministic infeasibility diagnostics.

Per docs/ASSIGNMENT_ENGINE_CONTRACT.md Section 11 and docs/DECISIONS.md D-036:
  - Reports participant counts, candidate degree bounds, zero-candidate counts,
    high-level reason categories, and approved human resolution actions.
  - NEVER exposes raw email addresses, display names, location names tied to
    individuals, or secret assignment edges.
"""

from collections import Counter
from typing import Any, Mapping, Sequence

from app.adapters.engine_adapter import (
    ELIGIBLE_DRAW_STATUSES,
    compute_normalized_city_country_key,
    normalize_email,
)

APPROVED_HUMAN_RESOLUTIONS: list[dict[str, Any]] = [
    {
        "action": "add_participant",
        "label": "Add a participant",
        "enabled": True,
        "description": (
            "Generate or share an active invitation link so a participant in another "
            "city/country can join and expand valid pairings."
        ),
    },
    {
        "action": "postpone",
        "label": "Postpone event",
        "enabled": True,
        "description": (
            "Extend the registration close date while inviting additional participants."
        ),
    },
    {
        "action": "cancel",
        "label": "Cancel event",
        "enabled": True,
        "description": (
            "Cancel this Secret Santa event without publishing a partial or invalid draw."
        ),
    },
    {
        "action": "propose_rule_waiver",
        "label": "Propose formal rule waiver (unavailable in V1)",
        "enabled": False,
        "description": (
            "Rule waivers are never automatic and remain disabled until a formal "
            "participant consent and approval workflow is finalized (OQ-025)."
        ),
    },
]


def compute_infeasibility_diagnostics(
    participants: Sequence[Mapping[str, Any]],
    solver_reason: str | None = None,
) -> dict[str, Any]:
    """Computes zero-secret deterministic constraint diagnostics for active participants."""
    active = [
        p
        for p in participants
        if str(p.get("participant_status", "")).strip().lower() in ELIGIBLE_DRAW_STATUSES
    ]
    n = len(active)
    reason_codes: list[str] = []

    if n < 3:
        reason_codes.append("TOO_FEW_PARTICIPANTS")
        return {
            "active_participant_count": n,
            "minimum_required_participants": 3,
            "distinct_location_count": len(
                {
                    compute_normalized_city_country_key(
                        str(p.get("city", "")), str(p.get("country_code", ""))
                    )
                    for p in active
                    if p.get("city") and p.get("country_code")
                }
            ),
            "largest_location_group_size": n,
            "max_allowed_per_location": n // 2,
            "zero_eligible_recipient_count": n,
            "zero_eligible_giver_count": n,
            "min_candidate_recipients": 0,
            "max_candidate_recipients": 0,
            "reason_codes": reason_codes,
            "summary": (
                f"At least 3 active participants are required for a Secret Santa draw; "
                f"currently {n} active."
            ),
            "prohibited_resolution_note": (
                "Removing another participant or automatically relaxing rules is prohibited."
            ),
            "approved_human_resolutions": APPROVED_HUMAN_RESOLUTIONS,
        }

    loc_by_uid: dict[str, str] = {}
    email_by_uid: dict[str, str] = {}
    prev_by_uid: dict[str, str | None] = {}

    for p in active:
        uid = str(p["user_id"])
        loc_by_uid[uid] = compute_normalized_city_country_key(
            str(p.get("city", "")),
            str(p.get("country_code", "")),
        )
        email_by_uid[uid] = normalize_email(str(p.get("email_normalized", "")))
        raw_prev = p.get("previous_year_recipient_email_normalized")
        prev_by_uid[uid] = (
            normalize_email(str(raw_prev)) if raw_prev and str(raw_prev).strip() else None
        )

    loc_counts = Counter(loc_by_uid.values())
    largest_loc = max(loc_counts.values()) if loc_counts else 0
    max_allowed_loc = n // 2

    if largest_loc > max_allowed_loc:
        reason_codes.append("SAME_CITY_MAJORITY_CONCENTRATION")

    uids = list(loc_by_uid.keys())
    out_degrees: dict[str, int] = {u: 0 for u in uids}
    in_degrees: dict[str, int] = {u: 0 for u in uids}

    for g in uids:
        for r in uids:
            if g == r:
                continue
            if loc_by_uid[g] == loc_by_uid[r]:
                continue
            if prev_by_uid[g] is not None and prev_by_uid[g] == email_by_uid[r]:
                continue
            out_degrees[g] += 1
            in_degrees[r] += 1

    zero_out = sum(1 for d in out_degrees.values() if d == 0)
    zero_in = sum(1 for d in in_degrees.values() if d == 0)

    if zero_out > 0:
        reason_codes.append("PARTICIPANT_HAS_ZERO_ELIGIBLE_RECIPIENTS")
    if zero_in > 0:
        reason_codes.append("PARTICIPANT_HAS_ZERO_ELIGIBLE_GIVERS")
    if not reason_codes:
        reason_codes.append("COMBINED_CONSTRAINTS_PREVENT_PERFECT_MATCHING")

    if "SAME_CITY_MAJORITY_CONCENTRATION" in reason_codes:
        summary = (
            f"Too many participants share the same city and country "
            f"({largest_loc} of {n} active participants; at most {max_allowed_loc} can share one city)."
        )
    elif zero_out > 0 or zero_in > 0:
        summary = (
            "Combined city/country and directional previous-year rules leave at least "
            "one participant with zero valid pairings."
        )
    else:
        summary = (
            "No complete one-to-one matching satisfies all three rules simultaneously "
            "for the current active participant set."
        )

    return {
        "active_participant_count": n,
        "minimum_required_participants": 3,
        "distinct_location_count": len(loc_counts),
        "largest_location_group_size": largest_loc,
        "max_allowed_per_location": max_allowed_loc,
        "zero_eligible_recipient_count": zero_out,
        "zero_eligible_giver_count": zero_in,
        "min_candidate_recipients": min(out_degrees.values()),
        "max_candidate_recipients": max(out_degrees.values()),
        "reason_codes": reason_codes,
        "summary": summary,
        "solver_status": "infeasible",
        "prohibited_resolution_note": (
            "Removing another participant or automatically relaxing rules is prohibited."
        ),
        "approved_human_resolutions": APPROVED_HUMAN_RESOLUTIONS,
    }
