"""Narrow adapter around the finalized pure-Python assignment engine.

Per docs/ASSIGNMENT_ENGINE_CONTRACT.md Section 9:
  - Wraps `backend/assignment_and_repair_engine.py` without AWS dependencies.
  - Enforces V1 baseline rules ONLY (never passes custom_exclusions).
  - Strips unrelated profile/wishlist/token fields before invoking the solver.
"""

from typing import Any, Iterable, Sequence

from assignment_and_repair_engine import (
    ELIGIBLE_DRAW_STATUSES,
    INVITATION_STATUS_ACTIVE,
    INVITATION_STATUS_EXPIRED,
    INVITATION_STATUS_USED,
    InfeasibleDrawError,
    InfeasibleRecoveryError,
    PARTICIPANT_STATUS_CONFIRMED,
    PARTICIPANT_STATUS_INVITED,
    PARTICIPANT_STATUS_JOINED,
    PARTICIPANT_STATUS_WITHDRAWN,
    VALID_PARTICIPANT_STATUSES,
    build_allowed_graph,
    build_assignment_notifications,
    compute_normalized_city_country_key,
    create_invitation_record,
    filter_active_participants,
    filter_wishlist_by_budget,
    generate_assignments,
    handle_dropout,
    hash_invite_token,
    normalize_email,
    resolve_previous_year_exclusions,
    validate_previous_year_recipient_email,
    verify_invitation_token,
)

__all__ = [
    "AssignmentEngineAdapter",
    "ELIGIBLE_DRAW_STATUSES",
    "INVITATION_STATUS_ACTIVE",
    "INVITATION_STATUS_EXPIRED",
    "INVITATION_STATUS_USED",
    "InfeasibleDrawError",
    "InfeasibleRecoveryError",
    "PARTICIPANT_STATUS_CONFIRMED",
    "PARTICIPANT_STATUS_INVITED",
    "PARTICIPANT_STATUS_JOINED",
    "PARTICIPANT_STATUS_WITHDRAWN",
    "VALID_PARTICIPANT_STATUSES",
    "build_assignment_notifications",
    "compute_normalized_city_country_key",
    "create_invitation_record",
    "filter_active_participants",
    "filter_wishlist_by_budget",
    "hash_invite_token",
    "normalize_email",
    "resolve_previous_year_exclusions",
    "validate_previous_year_recipient_email",
    "verify_invitation_token",
]


def _project_engine_participant(record: dict[str, Any]) -> dict[str, Any]:
    """Pass only the minimal fields permitted by ASSIGNMENT_ENGINE_CONTRACT.md Section 3."""
    return {
        "user_id": record["user_id"],
        "email_normalized": record["email_normalized"],
        "city": record["city"],
        "country_code": record["country_code"],
        "normalized_city_country_key": record.get("normalized_city_country_key"),
        "previous_year_recipient_email_normalized": record.get(
            "previous_year_recipient_email_normalized"
        ),
        "participant_status": record.get(
            "participant_status", PARTICIPANT_STATUS_CONFIRMED
        ),
    }


class AssignmentEngineAdapter:
    """Adapter enforcing V1 three-rule-only inputs to the pure-Python engine."""

    def check_feasibility(
        self,
        participants: Sequence[dict[str, Any]],
        prior_year_registry: Iterable[str] | None = None,
    ) -> tuple[dict[str, list[str]], dict[str, str], set[tuple[str, str]]]:
        projected = [_project_engine_participant(p) for p in participants]
        return build_allowed_graph(
            participants=projected,
            last_year_pairs=(),
            custom_exclusions=(),
            prior_year_participant_emails=prior_year_registry,
            eligible_statuses=ELIGIBLE_DRAW_STATUSES,
        )

    def run_initial_draw(
        self,
        event_id: str,
        participants: Sequence[dict[str, Any]],
        prior_year_registry: Iterable[str] | None = None,
    ) -> dict[str, Any]:
        projected = [_project_engine_participant(p) for p in participants]
        return generate_assignments(
            participants=projected,
            last_year_pairs=(),
            custom_exclusions=(),
            prior_year_participant_emails=prior_year_registry,
            eligible_statuses=ELIGIBLE_DRAW_STATUSES,
            event_id=event_id,
        )

    def run_dropout_recovery(
        self,
        event_id: str,
        source_assignment_version: int,
        current_assignments: dict[str, str],
        withdrawn_user_id: str,
        participants: Sequence[dict[str, Any]],
    ) -> dict[str, Any]:
        projected = [_project_engine_participant(p) for p in participants]
        location_map = {str(p["user_id"]): p for p in projected}
        directed_last_year = resolve_previous_year_exclusions(projected)
        return handle_dropout(
            current_assignments=current_assignments,
            withdrawn_user_id=withdrawn_user_id,
            location_map=location_map,
            last_year_pairs=directed_last_year,
            custom_exclusions=(),
            event_id=event_id,
            source_assignment_version=source_assignment_version,
        )
