"""Core domain services orchestrating Santastic Sync workflows.

Architectural guarantees (AGENTS.md):
  - Zero AWS SDK (`boto3`) imports in domain services.
  - Organizer is auto-enrolled as a participant and receives NO access to the
    assignment graph, private wishlists, or previous-year recipient emails.
  - Every initial draw and dropout recovery candidate passes the independent
    deterministic validator before atomic persistence.
  - Only the authenticated participant may withdraw themselves, immediately.
  - Wishlist text and uploaded wishlist images obey identical dynamic access
    control: visible ONLY to the owner and their currently assigned Santa.
"""

from datetime import datetime, timedelta, timezone
from decimal import Decimal
import re
from typing import Any
import uuid

from app.adapters.engine_adapter import (
    AssignmentEngineAdapter,
    ELIGIBLE_DRAW_STATUSES,
    InfeasibleDrawError,
    InfeasibleRecoveryError,
    PARTICIPANT_STATUS_CONFIRMED,
    PARTICIPANT_STATUS_WITHDRAWN,
    compute_normalized_city_country_key,
    create_invitation_record,
    filter_wishlist_by_budget,
    hash_invite_token,
    normalize_email,
    verify_invitation_token,
)
from app.adapters.local_auth import LocalJwtAuthAdapter, hash_password, verify_password
from app.config import Settings
from app.domain.diagnostics import compute_infeasibility_diagnostics
from app.domain.validator import validate_assignment_mapping
from app.errors import (
    EventNotFoundError,
    EventNotOpenError,
    ForbiddenError,
    InvalidParticipantDataError,
    InvitationExpiredError,
    InvitationInvalidError,
    UnauthenticatedError,
    DrawNotFeasibleError,
)
from app.ports.auth import AuthenticatedIdentity
from app.ports.repositories import RepositoryPort

ONE_YEAR_SECONDS = 365 * 24 * 60 * 60
_CURRENCY_RE = re.compile(r"^[A-Z]{3}$")
_ALLOWED_IMAGE_TYPES = frozenset(
    {"image/png", "image/jpeg", "image/jpg", "image/webp", "image/gif"}
)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _one_year_ttl_epoch() -> int:
    return int((datetime.now(timezone.utc) + timedelta(seconds=ONE_YEAR_SECONDS)).timestamp())


def _validate_iso_timestamp(raw: str, field_name: str = "registration_close_at") -> str:
    cleaned = (raw or "").strip()
    if not cleaned:
        raise InvalidParticipantDataError(f"'{field_name}' is required (ISO-8601 UTC timestamp).")
    try:
        dt = datetime.fromisoformat(cleaned.replace("Z", "+00:00"))
    except ValueError as exc:
        raise InvalidParticipantDataError(
            f"'{field_name}' must be a valid ISO-8601 timestamp."
        ) from exc
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat()


def _validate_currency(code: str) -> str:
    cleaned = (code or "").strip().upper()
    if not _CURRENCY_RE.match(cleaned):
        raise InvalidParticipantDataError(
            "Budget currency must be a 3-letter ISO 4217 code (e.g. INR, USD, EUR)."
        )
    return cleaned


def _validate_non_negative_minor_units(amount_minor: Any, field_name: str) -> int:
    if isinstance(amount_minor, bool) or amount_minor is None:
        raise InvalidParticipantDataError(f"'{field_name}' must be a non-negative integer.")
    if isinstance(amount_minor, float):
        raise InvalidParticipantDataError(
            f"'{field_name}' must use integer minor units, not binary floating-point."
        )
    try:
        val = int(amount_minor)
    except (TypeError, ValueError) as exc:
        raise InvalidParticipantDataError(
            f"'{field_name}' must be a non-negative integer in minor currency units."
        ) from exc
    if val < 0:
        raise InvalidParticipantDataError(f"'{field_name}' cannot be negative.")
    return val


class SantasticSyncService:
    """Application domain service coordinating all V1 use cases."""

    def __init__(
        self,
        repo: RepositoryPort,
        engine: AssignmentEngineAdapter,
        settings: Settings,
        local_auth: LocalJwtAuthAdapter | None = None,
    ) -> None:
        self._repo = repo
        self._engine = engine
        self._settings = settings
        self._local_auth = local_auth

    # ------------------------------------------------------------------
    # Authentication & Single-Session Account Identity
    # ------------------------------------------------------------------

    def signup_local_user(
        self,
        email: str,
        password: str,
        display_name: str,
    ) -> dict[str, Any]:
        if self._local_auth is None:
            raise InvalidParticipantDataError("Local sign-up is disabled in Cognito auth mode.")
        try:
            email_norm = normalize_email(email)
        except ValueError as exc:
            raise InvalidParticipantDataError("Please enter a valid email address.") from exc

        clean_name = (display_name or "").strip()
        if not clean_name or len(clean_name) > 100:
            raise InvalidParticipantDataError(
                "Display name is required (1–100 characters)."
            )
        if not password or len(password) < 8:
            raise InvalidParticipantDataError("Password must be at least 8 characters.")

        if self._repo.get_user_by_email(email_norm):
            raise InvalidParticipantDataError("An account with this email already exists.")

        user_id = str(uuid.uuid4())
        session_jti = str(uuid.uuid4())
        now_epoch = int(datetime.now(timezone.utc).timestamp())
        user_doc = self._repo.upsert_user(
            {
                "user_id": user_id,
                "email_normalized": email_norm,
                "display_name": clean_name,
                "password_hash": hash_password(password),
                "account_status": "active",
                "active_session_jti": session_jti,
                "active_session_iat": now_epoch,
                "last_revoked_jti": None,
                "revoked_at_epoch": None,
                "created_at": _utc_now_iso(),
            }
        )
        token = self._local_auth.issue_access_token(
            user_id=user_id,
            email_normalized=email_norm,
            display_name=clean_name,
            session_jti=session_jti,
            issued_at_epoch=now_epoch,
        )
        return {
            "access_token": token,
            "token_type": "Bearer",
            "user": self._safe_user_view(user_doc),
        }

    def login_local_user(
        self,
        email: str,
        password: str,
        remember_me: bool = False,
    ) -> dict[str, Any]:
        if self._local_auth is None:
            raise InvalidParticipantDataError("Local sign-in is disabled in Cognito auth mode.")
        try:
            email_norm = normalize_email(email)
        except ValueError as exc:
            raise UnauthenticatedError("Invalid email or password.") from exc

        user = self._repo.get_user_by_email(email_norm)
        if not user or not user.get("password_hash"):
            raise UnauthenticatedError("Invalid email or password.")
        if not verify_password(password or "", str(user["password_hash"])):
            raise UnauthenticatedError("Invalid email or password.")

        # Enforce single active login session: rotate active_session_jti and revoke previous session
        session_jti = str(uuid.uuid4())
        now_epoch = int(datetime.now(timezone.utc).timestamp())
        previous_jti = user.get("active_session_jti")
        self._repo.update_user_session(
            user_id=user["user_id"],
            active_session_jti=session_jti,
            active_session_iat=now_epoch,
            last_revoked_jti=previous_jti or user.get("last_revoked_jti"),
            revoked_at_epoch=now_epoch if previous_jti else user.get("revoked_at_epoch"),
        )
        ttl_seconds = (
            self._settings.jwt_remember_me_ttl_seconds
            if remember_me
            else self._settings.jwt_ttl_seconds
        )
        token = self._local_auth.issue_access_token(
            user_id=user["user_id"],
            email_normalized=user["email_normalized"],
            display_name=user["display_name"],
            session_jti=session_jti,
            issued_at_epoch=now_epoch,
            ttl_seconds=ttl_seconds,
        )
        return {
            "access_token": token,
            "token_type": "Bearer",
            "expires_in": ttl_seconds,
            "remember_me": bool(remember_me),
            "user": self._safe_user_view(user),
        }

    def establish_authenticated_session(
        self,
        identity: AuthenticatedIdentity,
    ) -> dict[str, Any]:
        """Binds a verified login token (e.g. Cognito IdToken) as the sole active session."""
        user = self._repo.get_user(identity.user_id)
        now_epoch = int(datetime.now(timezone.utc).timestamp())

        if not user:
            if not identity.email_normalized:
                raise UnauthenticatedError("Authenticated user profile could not be resolved.")
            synced = self._repo.upsert_user(
                {
                    "user_id": identity.user_id,
                    "email_normalized": normalize_email(identity.email_normalized),
                    "display_name": (
                        identity.display_name or identity.email_normalized.split("@")[0]
                    ).strip(),
                    "account_status": "active",
                    "active_session_jti": identity.token_jti,
                    "active_session_iat": identity.issued_at_epoch or now_epoch,
                    "last_revoked_jti": None,
                    "revoked_at_epoch": None,
                    "created_at": _utc_now_iso(),
                }
            )
            return self._safe_user_view(synced)

        if user.get("account_status", "active") != "active":
            raise UnauthenticatedError("Account is not active.")

        if identity.token_jti and identity.token_jti == user.get("last_revoked_jti"):
            raise UnauthenticatedError("This session token has already been signed out.")

        if identity.issued_at_epoch is not None:
            current_iat = user.get("active_session_iat")
            if current_iat is not None and identity.issued_at_epoch < int(current_iat):
                raise UnauthenticatedError(
                    "Stale token cannot replace a newer active session."
                )
            revoked_at = user.get("revoked_at_epoch")
            if revoked_at is not None and identity.issued_at_epoch < int(revoked_at):
                raise UnauthenticatedError("Token was issued before the last sign-out.")

        prev_jti = user.get("active_session_jti")
        revoked_jti = (
            prev_jti
            if (prev_jti and prev_jti != identity.token_jti)
            else user.get("last_revoked_jti")
        )
        self._repo.update_user_session(
            user_id=user["user_id"],
            active_session_jti=identity.token_jti,
            active_session_iat=identity.issued_at_epoch or now_epoch,
            last_revoked_jti=revoked_jti,
            revoked_at_epoch=now_epoch if (prev_jti and prev_jti != identity.token_jti) else user.get("revoked_at_epoch"),
        )
        return self._safe_user_view(user)

    def logout_authenticated_session(
        self,
        identity: AuthenticatedIdentity,
    ) -> dict[str, Any]:
        """Immediately revokes the caller's active session server-side."""
        user = self._repo.get_user(identity.user_id)
        if user:
            self._enforce_single_active_session(user, identity)
            now_epoch = int(datetime.now(timezone.utc).timestamp())
            self._repo.update_user_session(
                user_id=user["user_id"],
                active_session_jti=None,
                active_session_iat=user.get("active_session_iat"),
                last_revoked_jti=identity.token_jti or user.get("active_session_jti"),
                revoked_at_epoch=now_epoch,
            )
        return {"status": "signed_out"}

    @staticmethod
    def _enforce_single_active_session(
        user: dict[str, Any],
        identity: AuthenticatedIdentity,
    ) -> None:
        if user.get("account_status", "active") != "active":
            raise UnauthenticatedError("Account is not active.")
        active_jti = user.get("active_session_jti")
        last_revoked = user.get("last_revoked_jti")
        revoked_at = user.get("revoked_at_epoch")

        if identity.token_jti:
            if last_revoked and identity.token_jti == last_revoked:
                raise UnauthenticatedError("Session has ended. Please sign in again.")
            if active_jti is None:
                raise UnauthenticatedError("Session has ended. Please sign in again.")
            if active_jti != identity.token_jti:
                raise UnauthenticatedError(
                    "Only one active login session is permitted. Please sign in again."
                )
        elif revoked_at is not None and active_jti is None:
            raise UnauthenticatedError("Session has ended. Please sign in again.")

    def get_or_sync_authenticated_user(
        self,
        identity: AuthenticatedIdentity,
    ) -> dict[str, Any]:
        user = self._repo.get_user(identity.user_id)
        if user:
            self._enforce_single_active_session(user, identity)
            return self._safe_user_view(user)
        if not identity.email_normalized:
            raise UnauthenticatedError("Authenticated user profile could not be resolved.")
        synced = self._repo.upsert_user(
            {
                "user_id": identity.user_id,
                "email_normalized": normalize_email(identity.email_normalized),
                "display_name": (identity.display_name or identity.email_normalized.split("@")[0]).strip(),
                "account_status": "active",
                "active_session_jti": identity.token_jti,
                "active_session_iat": identity.issued_at_epoch,
                "last_revoked_jti": None,
                "revoked_at_epoch": None,
                "created_at": _utc_now_iso(),
            }
        )
        return self._safe_user_view(synced)

    @staticmethod
    def _safe_user_view(user: dict[str, Any]) -> dict[str, Any]:
        return {
            "user_id": user["user_id"],
            "email": user["email_normalized"],
            "display_name": user["display_name"],
            "created_at": user["created_at"],
        }

    # ------------------------------------------------------------------
    # Participant Input Normalization & Prior-Year Registry Verification
    # ------------------------------------------------------------------

    def _validate_location(self, city: str, country_code: str) -> tuple[str, str, str]:
        clean_city = " ".join((city or "").strip().split())
        clean_cc = (country_code or "").strip().upper()
        try:
            loc_key = compute_normalized_city_country_key(clean_city, clean_cc)
        except ValueError as exc:
            raise InvalidParticipantDataError(str(exc)) from exc
        return clean_city, clean_cc, loc_key

    def _validate_optional_previous_year_email(
        self,
        raw_prev_email: str | None,
    ) -> str | None:
        if raw_prev_email is None or not str(raw_prev_email).strip():
            return None
        try:
            norm_prev = normalize_email(str(raw_prev_email))
        except ValueError as exc:
            raise InvalidParticipantDataError(
                "Previous-year recipient email must be a valid email address."
            ) from exc

        if not self._repo.prior_year_email_exists(norm_prev):
            raise InvalidParticipantDataError(
                "Previous-year recipient email was not found in the prior-year participant registry."
            )
        return norm_prev

    # ------------------------------------------------------------------
    # Events & Membership
    # ------------------------------------------------------------------

    def create_event(
        self,
        identity: AuthenticatedIdentity,
        name: str,
        budget_amount_minor: int,
        budget_currency: str,
        registration_close_at: str,
        city: str,
        country_code: str,
        display_name: str | None = None,
        previous_year_recipient_email: str | None = None,
    ) -> dict[str, Any]:
        user = self.get_or_sync_authenticated_user(identity)
        clean_name = (name or "").strip()
        if not clean_name or len(clean_name) > 140:
            raise InvalidParticipantDataError("Event name is required (1–140 characters).")

        minor = _validate_non_negative_minor_units(budget_amount_minor, "budget.amount_minor")
        currency = _validate_currency(budget_currency)
        close_iso = _validate_iso_timestamp(registration_close_at, "registration_close_at")
        clean_city, clean_cc, loc_key = self._validate_location(city, country_code)
        prev_email_norm = self._validate_optional_previous_year_email(
            previous_year_recipient_email
        )
        org_display_name = (display_name or user["display_name"]).strip()
        if not org_display_name:
            raise InvalidParticipantDataError("Organizer display name is required.")

        now = _utc_now_iso()
        event_id = str(uuid.uuid4())
        event_item = {
            "event_id": event_id,
            "organizer_user_id": user["user_id"],
            "name": clean_name,
            "budget_amount_minor": minor,
            "budget_currency_code": currency,
            "registration_close_at": close_iso,
            "status": "open",
            "current_assignment_version": 0,
            "created_at": now,
            "updated_at": now,
        }
        # Locked Decision D-010: Organizer is automatically enrolled as a participant.
        organizer_participant = {
            "event_id": event_id,
            "user_id": user["user_id"],
            "display_name_snapshot": org_display_name,
            "email_normalized": user["email"],
            "city": clean_city,
            "country_code": clean_cc,
            "normalized_city_country_key": loc_key,
            "previous_year_recipient_email_normalized": prev_email_norm,
            "participant_status": PARTICIPANT_STATUS_CONFIRMED,
            "joined_at": now,
            "updated_at": now,
            "previous_year_data_expires_at": _one_year_ttl_epoch(),
        }
        self._repo.create_event_with_organizer(event_item, organizer_participant)
        return self._format_event_response(
            event_item,
            caller_user_id=user["user_id"],
            my_status=PARTICIPANT_STATUS_CONFIRMED,
            active_participant_count=1,
        )

    def list_my_events(self, identity: AuthenticatedIdentity) -> list[dict[str, Any]]:
        user = self.get_or_sync_authenticated_user(identity)
        events = self._repo.list_events_for_user(user["user_id"])
        notices = self._repo.list_all_user_notifications(user["user_id"])
        unread_by_event: dict[str, int] = {}
        for notice in notices:
            if not notice.get("read_at"):
                eid = str(notice["event_id"])
                unread_by_event[eid] = unread_by_event.get(eid, 0) + 1

        results: list[dict[str, Any]] = []
        for ev in events:
            participants = self._repo.list_participants(ev["event_id"])
            active_count = sum(
                1 for p in participants if p.get("participant_status") in ELIGIBLE_DRAW_STATUSES
            )
            results.append(
                self._format_event_response(
                    ev,
                    caller_user_id=user["user_id"],
                    my_status=str(ev.get("my_participant_status", PARTICIPANT_STATUS_CONFIRMED)),
                    unread_notification_count=unread_by_event.get(ev["event_id"], 0),
                    active_participant_count=active_count,
                )
            )
        return results

    def _require_event_and_membership(
        self,
        event_id: str,
        user_id: str,
        require_active: bool = False,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        ev = self._repo.get_event(event_id)
        if not ev:
            raise EventNotFoundError()
        member = self._repo.get_participant(event_id, user_id)
        if not member:
            raise ForbiddenError("You are not a member of this event.")
        if require_active and member.get("participant_status") not in ELIGIBLE_DRAW_STATUSES:
            raise ForbiddenError("Active event membership is required for this action.")
        return ev, member

    def _require_organizer(
        self,
        event_id: str,
        user_id: str,
    ) -> dict[str, Any]:
        ev = self._repo.get_event(event_id)
        if not ev:
            raise EventNotFoundError()
        if ev.get("organizer_user_id") != user_id:
            raise ForbiddenError("Only the event organizer can perform this action.")
        return ev

    def get_event_details(
        self,
        identity: AuthenticatedIdentity,
        event_id: str,
    ) -> dict[str, Any]:
        user = self.get_or_sync_authenticated_user(identity)
        ev, member = self._require_event_and_membership(event_id, user["user_id"])
        participants = self._repo.list_participants(event_id)
        active_count = sum(
            1 for p in participants if p.get("participant_status") in ELIGIBLE_DRAW_STATUSES
        )
        withdrawn_count = sum(
            1 for p in participants if p.get("participant_status") == PARTICIPANT_STATUS_WITHDRAWN
        )

        is_organizer = ev["organizer_user_id"] == user["user_id"]
        payload = self._format_event_response(
            ev,
            caller_user_id=user["user_id"],
            my_status=member["participant_status"],
            active_participant_count=active_count,
        )
        payload["withdrawn_participant_count"] = withdrawn_count

        if is_organizer:
            invitations = self._repo.list_invitations_for_event(event_id)
            feasibility = self._compute_operational_readiness(participants)
            recovery_cases = self._repo.list_recovery_cases(event_id)
            payload["organizer_operations"] = {
                "active_participant_count": active_count,
                "withdrawn_participant_count": withdrawn_count,
                "invitation_counts": {
                    "active": sum(1 for i in invitations if i["status"] == "active"),
                    "used": sum(1 for i in invitations if i["status"] == "used"),
                    "expired": sum(1 for i in invitations if i["status"] == "expired"),
                },
                "draw_eligible": ev["status"] in {"open", "recovery_needed"} and feasibility["feasible"],
                "feasibility": feasibility,
                "latest_recovery_case": recovery_cases[0] if recovery_cases else None,
            }

        return payload

    def _compute_operational_readiness(
        self,
        participants: list[dict[str, Any]],
    ) -> dict[str, Any]:
        try:
            self._engine.check_feasibility(participants)
            active_count = sum(
                1 for p in participants if p.get("participant_status") in ELIGIBLE_DRAW_STATUSES
            )
            return {
                "feasible": True,
                "active_participant_count": active_count,
                "diagnostics": None,
            }
        except InfeasibleDrawError as exc:
            return {
                "feasible": False,
                "active_participant_count": sum(
                    1
                    for p in participants
                    if p.get("participant_status") in ELIGIBLE_DRAW_STATUSES
                ),
                "diagnostics": compute_infeasibility_diagnostics(participants, str(exc)),
            }

    def update_event_settings(
        self,
        identity: AuthenticatedIdentity,
        event_id: str,
        name: str | None = None,
        budget_amount_minor: int | None = None,
        budget_currency: str | None = None,
        registration_close_at: str | None = None,
        resolution_action: str | None = None,
    ) -> dict[str, Any]:
        user = self.get_or_sync_authenticated_user(identity)
        ev = self._require_organizer(event_id, user["user_id"])
        is_drawn = int(ev.get("current_assignment_version", 0)) > 0 and ev["status"] == "drawn"

        updates: dict[str, Any] = {}
        if name is not None:
            clean_name = name.strip()
            if not clean_name or len(clean_name) > 140:
                raise InvalidParticipantDataError("Event name must be 1–140 characters.")
            updates["name"] = clean_name

        if budget_amount_minor is not None or budget_currency is not None:
            if is_drawn:
                raise EventNotOpenError("Budget cannot be modified while a draw is active.")
            if budget_amount_minor is not None:
                updates["budget_amount_minor"] = _validate_non_negative_minor_units(
                    budget_amount_minor, "budget.amount_minor"
                )
            if budget_currency is not None:
                updates["budget_currency_code"] = _validate_currency(budget_currency)

        if registration_close_at is not None:
            updates["registration_close_at"] = _validate_iso_timestamp(
                registration_close_at, "registration_close_at"
            )

        # Approved human operational actions (D-036): postpone, cancel, reopen
        if resolution_action is not None:
            act = resolution_action.strip().lower()
            if act == "postpone":
                updates["status"] = "postponed"
            elif act == "cancel":
                updates["status"] = "cancelled"
            elif act == "reopen":
                if ev["status"] == "cancelled":
                    raise EventNotOpenError("A cancelled event cannot be reopened.")
                updates["status"] = (
                    "recovery_needed"
                    if int(ev.get("current_assignment_version", 0)) > 0
                    else "open"
                )
            elif act == "propose_rule_waiver":
                raise EventNotOpenError(
                    "Rule waivers are not enabled in V1 until the formal participant consent "
                    "and approval workflow is finalized (OQ-025)."
                )
            else:
                raise InvalidParticipantDataError(
                    f"Unsupported operational action '{resolution_action}'."
                )

        participants = self._repo.list_participants(event_id)
        active_count = sum(
            1 for p in participants if p.get("participant_status") in ELIGIBLE_DRAW_STATUSES
        )
        if not updates:
            member = self._repo.get_participant(event_id, user["user_id"])
            return self._format_event_response(
                ev,
                caller_user_id=user["user_id"],
                my_status=member["participant_status"] if member else PARTICIPANT_STATUS_CONFIRMED,
                active_participant_count=active_count,
            )

        updated = self._repo.update_event(event_id, updates)
        if updates.get("status") == "cancelled":
            self._repo.expire_event_invitations(event_id)

        member = self._repo.get_participant(event_id, user["user_id"])
        return self._format_event_response(
            updated,
            caller_user_id=user["user_id"],
            my_status=member["participant_status"] if member else PARTICIPANT_STATUS_CONFIRMED,
            active_participant_count=active_count,
        )

    @staticmethod
    def _format_event_response(
        ev: dict[str, Any],
        caller_user_id: str,
        my_status: str,
        unread_notification_count: int = 0,
        active_participant_count: int = 0,
    ) -> dict[str, Any]:
        return {
            "event_id": ev["event_id"],
            "name": ev["name"],
            "budget": {
                "amount_minor": int(ev["budget_amount_minor"]),
                "currency": ev["budget_currency_code"],
            },
            "registration_close_at": ev["registration_close_at"],
            "status": ev["status"],
            "current_assignment_version": int(ev.get("current_assignment_version", 0)),
            "is_organizer": ev["organizer_user_id"] == caller_user_id,
            "my_participant_status": my_status,
            "active_participant_count": active_participant_count,
            "unread_notification_count": unread_notification_count,
            "created_at": ev["created_at"],
            "updated_at": ev["updated_at"],
        }

    # ------------------------------------------------------------------
    # Multi-Use Invitations & Join Flow (expire immediately on draw)
    # ------------------------------------------------------------------

    def create_invitation(
        self,
        identity: AuthenticatedIdentity,
        event_id: str,
    ) -> dict[str, Any]:
        user = self.get_or_sync_authenticated_user(identity)
        ev = self._require_organizer(event_id, user["user_id"])
        if ev["status"] not in {"open", "recovery_needed"}:
            raise EventNotOpenError(
                "Invitations can only be created while the event is open or awaiting recovery."
            )

        # Ensure expiry is in the future if an organizer adds a participant during recovery
        close_dt = datetime.fromisoformat(ev["registration_close_at"].replace("Z", "+00:00"))
        now_dt = datetime.now(timezone.utc)
        expires_dt = max(close_dt, now_dt + timedelta(days=7))
        raw_token, inv_record = create_invitation_record(
            event_id=event_id,
            created_by=user["user_id"],
            expires_at=expires_dt.isoformat(),
        )
        self._repo.put_invitation(inv_record)
        return {
            "invitation_id": inv_record["invitation_id"],
            "event_id": event_id,
            "token": raw_token,
            "join_path": f"/join/{raw_token}",
            "status": inv_record["status"],
            "expires_at": inv_record["expires_at"],
            "created_at": inv_record["created_at"],
        }

    def list_invitations(
        self,
        identity: AuthenticatedIdentity,
        event_id: str,
    ) -> list[dict[str, Any]]:
        user = self.get_or_sync_authenticated_user(identity)
        self._require_organizer(event_id, user["user_id"])
        return self._repo.list_invitations_for_event(event_id)

    def preview_invitation(self, raw_token: str) -> dict[str, Any]:
        if not raw_token or not raw_token.strip():
            raise InvitationInvalidError()
        token_hash = hash_invite_token(raw_token.strip())
        inv = self._repo.get_invitation_by_hash(token_hash)
        if not inv:
            raise InvitationInvalidError()
        ev = self._repo.get_event(inv["event_id"])
        if not ev:
            raise EventNotFoundError()

        if inv["status"] == "expired" or ev["status"] not in {"open", "recovery_needed"}:
            raise InvitationExpiredError("This invitation link has expired.")
        if inv["status"] != "active":
            raise InvitationInvalidError("This invitation link is no longer active.")

        if not verify_invitation_token(raw_token.strip(), inv, event_drawn=False):
            raise InvitationExpiredError("This invitation link has expired.")

        return {
            "event_id": ev["event_id"],
            "event_name": ev["name"],
            "budget": {
                "amount_minor": int(ev["budget_amount_minor"]),
                "currency": ev["budget_currency_code"],
            },
            "registration_close_at": ev["registration_close_at"],
            "status": "valid",
        }

    def join_event_with_invitation(
        self,
        identity: AuthenticatedIdentity,
        raw_token: str,
        display_name: str,
        city: str,
        country_code: str,
        previous_year_recipient_email: str | None = None,
    ) -> dict[str, Any]:
        user = self.get_or_sync_authenticated_user(identity)
        if not raw_token or not raw_token.strip():
            raise InvitationInvalidError()

        token_hash = hash_invite_token(raw_token.strip())
        inv = self._repo.get_invitation_by_hash(token_hash)
        if not inv:
            raise InvitationInvalidError()

        clean_name = (display_name or user["display_name"]).strip()
        if not clean_name or len(clean_name) > 100:
            raise InvalidParticipantDataError("Display name is required (1–100 characters).")

        clean_city, clean_cc, loc_key = self._validate_location(city, country_code)
        prev_email_norm = self._validate_optional_previous_year_email(
            previous_year_recipient_email
        )

        now = _utc_now_iso()
        participant_item = {
            "event_id": inv["event_id"],
            "user_id": user["user_id"],
            "display_name_snapshot": clean_name,
            "email_normalized": user["email"],
            "city": clean_city,
            "country_code": clean_cc,
            "normalized_city_country_key": loc_key,
            "previous_year_recipient_email_normalized": prev_email_norm,
            "participant_status": PARTICIPANT_STATUS_CONFIRMED,
            "joined_at": now,
            "updated_at": now,
            "previous_year_data_expires_at": _one_year_ttl_epoch(),
        }
        self._repo.redeem_invitation_and_join(
            token_hash=token_hash,
            participant_item=participant_item,
            max_participants=self._settings.max_event_participants,
        )
        ev = self._repo.get_event(inv["event_id"])
        assert ev is not None
        participants = self._repo.list_participants(inv["event_id"])
        active_count = sum(
            1 for p in participants if p.get("participant_status") in ELIGIBLE_DRAW_STATUSES
        )
        return self._format_event_response(
            ev,
            caller_user_id=user["user_id"],
            my_status=PARTICIPANT_STATUS_CONFIRMED,
            active_participant_count=active_count,
        )

    # ------------------------------------------------------------------
    # Member Roster & Own Event Profile
    # ------------------------------------------------------------------

    def get_member_roster(
        self,
        identity: AuthenticatedIdentity,
        event_id: str,
    ) -> dict[str, Any]:
        """D-021 & BUSINESS_RULES.md Sec 10: Event members receive display names ONLY."""
        user = self.get_or_sync_authenticated_user(identity)
        self._require_event_and_membership(event_id, user["user_id"], require_active=False)
        participants = self._repo.list_participants(event_id)
        active_members = [
            {"display_name": p["display_name_snapshot"]}
            for p in participants
            if p.get("participant_status") in ELIGIBLE_DRAW_STATUSES
        ]
        return {
            "event_id": event_id,
            "active_count": len(active_members),
            "participants": active_members,
        }

    def get_own_profile(
        self,
        identity: AuthenticatedIdentity,
        event_id: str,
    ) -> dict[str, Any]:
        user = self.get_or_sync_authenticated_user(identity)
        ev, member = self._require_event_and_membership(event_id, user["user_id"])
        location_locked = int(ev.get("current_assignment_version", 0)) > 0
        return {
            "event_id": event_id,
            "display_name": member["display_name_snapshot"],
            "email": member["email_normalized"],
            "city": member["city"],
            "country_code": member["country_code"],
            "previous_year_recipient_email": member.get(
                "previous_year_recipient_email_normalized"
            ),
            "participant_status": member["participant_status"],
            "location_locked": location_locked,
            "joined_at": member["joined_at"],
            "updated_at": member["updated_at"],
        }

    def update_own_profile(
        self,
        identity: AuthenticatedIdentity,
        event_id: str,
        display_name: str | None = None,
        city: str | None = None,
        country_code: str | None = None,
        previous_year_recipient_email: str | None = None,
        update_previous_year_field: bool = False,
    ) -> dict[str, Any]:
        user = self.get_or_sync_authenticated_user(identity)
        ev, member = self._require_event_and_membership(
            event_id,
            user["user_id"],
            require_active=True,
        )
        location_locked = int(ev.get("current_assignment_version", 0)) > 0

        updates: dict[str, Any] = {}
        if display_name is not None:
            clean_name = display_name.strip()
            if not clean_name or len(clean_name) > 100:
                raise InvalidParticipantDataError("Display name must be 1–100 characters.")
            updates["display_name_snapshot"] = clean_name

        # D-030: City/country cannot be changed after draw publication in V1.
        if city is not None or country_code is not None:
            new_city_raw = city if city is not None else member["city"]
            new_cc_raw = country_code if country_code is not None else member["country_code"]
            clean_city, clean_cc, new_loc_key = self._validate_location(new_city_raw, new_cc_raw)
            if location_locked and (
                clean_city != member["city"]
                or clean_cc != member["country_code"]
                or new_loc_key != member["normalized_city_country_key"]
            ):
                raise EventNotOpenError(
                    "City and country cannot be changed after draw publication in V1."
                )
            updates["city"] = clean_city
            updates["country_code"] = clean_cc
            updates["normalized_city_country_key"] = new_loc_key

        if update_previous_year_field:
            if location_locked:
                raise EventNotOpenError(
                    "Previous-year recipient constraint cannot be modified after draw publication."
                )
            updates["previous_year_recipient_email_normalized"] = (
                self._validate_optional_previous_year_email(previous_year_recipient_email)
            )

        if updates:
            member = self._repo.update_participant_profile(event_id, user["user_id"], updates)

        return {
            "event_id": event_id,
            "display_name": member["display_name_snapshot"],
            "email": member["email_normalized"],
            "city": member["city"],
            "country_code": member["country_code"],
            "previous_year_recipient_email": member.get(
                "previous_year_recipient_email_normalized"
            ),
            "participant_status": member["participant_status"],
            "location_locked": location_locked,
            "joined_at": member["joined_at"],
            "updated_at": member["updated_at"],
        }

    # ------------------------------------------------------------------
    # Private Wishlists & Uploaded Wishlist Images
    # ------------------------------------------------------------------

    def _format_wishlist_item(self, event_id: str, item: dict[str, Any]) -> dict[str, Any]:
        image_ref = item.get("image_ref")
        return {
            "item_id": item["item_id"],
            "title": item["title"],
            "price_minor": int(item["price_minor"]),
            "priority": int(item.get("priority", 999)),
            "link": item.get("link"),
            "image_ref": image_ref,
            "image_url": (
                f"/api/v1/events/{event_id}/wishlist-images/{image_ref}"
                if image_ref
                else None
            ),
        }

    def get_own_wishlist(
        self,
        identity: AuthenticatedIdentity,
        event_id: str,
    ) -> dict[str, Any]:
        user = self.get_or_sync_authenticated_user(identity)
        ev, _ = self._require_event_and_membership(event_id, user["user_id"])
        doc = self._repo.get_wishlist(event_id, user["user_id"])
        items = [
            self._format_wishlist_item(event_id, i)
            for i in (doc.get("items", []) if doc else [])
        ]
        return {
            "event_id": event_id,
            "currency": ev["budget_currency_code"],
            "budget_amount_minor": int(ev["budget_amount_minor"]),
            "items": items,
            "updated_at": doc["updated_at"] if doc else None,
        }

    def update_own_wishlist(
        self,
        identity: AuthenticatedIdentity,
        event_id: str,
        raw_items: list[dict[str, Any]],
    ) -> dict[str, Any]:
        user = self.get_or_sync_authenticated_user(identity)
        ev, _ = self._require_event_and_membership(
            event_id,
            user["user_id"],
            require_active=True,
        )
        if len(raw_items) > 50:
            raise InvalidParticipantDataError("A wishlist may contain at most 50 items.")

        sanitized: list[dict[str, Any]] = []
        for raw in raw_items:
            title = str(raw.get("title") or "").strip()
            if not title or len(title) > 200:
                raise InvalidParticipantDataError(
                    "Each wishlist item requires a title (1–200 characters)."
                )
            price_minor = _validate_non_negative_minor_units(
                raw.get("price_minor", 0), "items.price_minor"
            )
            raw_prio = raw.get("priority")
            if raw_prio is None or raw_prio == "":
                priority = 999
            else:
                if isinstance(raw_prio, bool):
                    raise InvalidParticipantDataError("Wishlist priority must be an integer >= 1.")
                try:
                    priority = int(raw_prio)
                except (TypeError, ValueError) as exc:
                    raise InvalidParticipantDataError(
                        "Wishlist priority must be an integer >= 1."
                    ) from exc
                if priority < 1:
                    raise InvalidParticipantDataError("Wishlist priority must be >= 1.")

            link_raw = str(raw.get("link") or "").strip() or None
            if link_raw and not (
                link_raw.startswith("http://") or link_raw.startswith("https://")
            ):
                raise InvalidParticipantDataError(
                    "Wishlist item link must start with http:// or https://."
                )

            image_ref = str(raw.get("image_ref") or "").strip() or None
            if image_ref:
                img = self._repo.get_wishlist_image(image_ref)
                if (
                    not img
                    or img["event_id"] != event_id
                    or img["owner_user_id"] != user["user_id"]
                ):
                    raise ForbiddenError("Invalid wishlist image reference.")

            sanitized.append(
                {
                    "item_id": str(raw.get("item_id") or uuid.uuid4()),
                    "title": title,
                    "price_minor": price_minor,
                    "priority": priority,
                    "link": link_raw,
                    "image_ref": image_ref,
                }
            )

        saved = self._repo.put_wishlist(event_id, user["user_id"], sanitized)
        return {
            "event_id": event_id,
            "currency": ev["budget_currency_code"],
            "budget_amount_minor": int(ev["budget_amount_minor"]),
            "items": [self._format_wishlist_item(event_id, i) for i in saved["items"]],
            "updated_at": saved["updated_at"],
        }

    def upload_wishlist_image(
        self,
        identity: AuthenticatedIdentity,
        event_id: str,
        content_type: str,
        image_bytes: bytes,
    ) -> dict[str, Any]:
        user = self.get_or_sync_authenticated_user(identity)
        self._require_event_and_membership(event_id, user["user_id"], require_active=True)

        clean_ct = (content_type or "").split(";")[0].strip().lower()
        if clean_ct not in _ALLOWED_IMAGE_TYPES:
            raise InvalidParticipantDataError(
                "Unsupported image format. Upload PNG, JPEG, WEBP, or GIF."
            )
        if not image_bytes:
            raise InvalidParticipantDataError("Uploaded image is empty.")
        if len(image_bytes) > self._settings.max_wishlist_image_bytes:
            raise InvalidParticipantDataError("Uploaded image exceeds the 2 MB size limit.")

        image_id = str(uuid.uuid4())
        self._repo.put_wishlist_image(
            image_id=image_id,
            event_id=event_id,
            owner_user_id=user["user_id"],
            content_type=clean_ct,
            data=image_bytes,
        )
        return {
            "image_ref": image_id,
            "image_url": f"/api/v1/events/{event_id}/wishlist-images/{image_id}",
        }

    def get_authorized_wishlist_image(
        self,
        identity: AuthenticatedIdentity,
        event_id: str,
        image_id: str,
    ) -> tuple[bytes, str]:
        """Dynamic owner-or-currently-assigned-Santa access check on every read."""
        user = self.get_or_sync_authenticated_user(identity)
        ev, member = self._require_event_and_membership(event_id, user["user_id"])
        img = self._repo.get_wishlist_image(image_id)
        if not img or img["event_id"] != event_id:
            raise EventNotFoundError("Wishlist image not found.")

        if img["owner_user_id"] == user["user_id"]:
            return img["image_bytes"], img["content_type"]

        # Non-owner access: allowed ONLY if caller is an active participant AND is
        # the currently assigned Santa in the active published draw!
        current_version = int(ev.get("current_assignment_version", 0))
        if (
            ev["status"] == "drawn"
            and current_version > 0
            and member.get("participant_status") in ELIGIBLE_DRAW_STATUSES
            and self._repo.is_current_assigned_santa(
                event_id=event_id,
                version=current_version,
                santa_user_id=user["user_id"],
                recipient_user_id=img["owner_user_id"],
            )
        ):
            return img["image_bytes"], img["content_type"]

        raise ForbiddenError("You do not have access to this private wishlist image.")

    # ------------------------------------------------------------------
    # Initial Draw & Own Assignment Reveal
    # ------------------------------------------------------------------

    def execute_draw(
        self,
        identity: AuthenticatedIdentity,
        event_id: str,
    ) -> dict[str, Any]:
        user = self.get_or_sync_authenticated_user(identity)
        ev = self._require_organizer(event_id, user["user_id"])

        if ev["status"] not in {"open", "recovery_needed"}:
            raise EventNotOpenError(
                f"Cannot execute draw while event status is '{ev['status']}'."
            )

        expected_version = int(ev.get("current_assignment_version", 0))
        participants = self._repo.list_participants(event_id)
        prior_registry = self._repo.list_prior_year_emails()

        try:
            draw_result = self._engine.run_initial_draw(
                event_id=event_id,
                participants=participants,
                prior_year_registry=prior_registry or None,
            )
        except InfeasibleDrawError as exc:
            diagnostics = compute_infeasibility_diagnostics(participants, str(exc))
            raise DrawNotFeasibleError(
                message="No valid assignment exists under the three baseline rules.",
                diagnostics=diagnostics,
            ) from exc

        candidate_assignments: dict[str, str] = draw_result["assignments"]

        # Mandatory Independent Validator check BEFORE persistence (P-004)
        validate_assignment_mapping(candidate_assignments, participants)

        new_version = expected_version + 1
        active_emails = [
            p["email_normalized"]
            for p in participants
            if p.get("participant_status") in ELIGIBLE_DRAW_STATUSES
        ]

        self._repo.publish_initial_draw(
            event_id=event_id,
            expected_version=expected_version,
            new_version=new_version,
            assignments=candidate_assignments,
            algorithm_metadata=draw_result["algorithm_metadata"],
            notifications=draw_result["notifications"],
            participant_emails=active_emails,
            ttl_epoch=_one_year_ttl_epoch(),
        )

        # NEVER return `assignments` to the organizer or any API client!
        return {
            "event_id": event_id,
            "status": "drawn",
            "assignment_version": new_version,
            "participant_count": draw_result["participant_count"],
            "algorithm_metadata": draw_result["algorithm_metadata"],
        }

    def get_own_assignment(
        self,
        identity: AuthenticatedIdentity,
        event_id: str,
    ) -> dict[str, Any]:
        user = self.get_or_sync_authenticated_user(identity)
        ev, _ = self._require_event_and_membership(
            event_id,
            user["user_id"],
            require_active=True,
        )

        current_version = int(ev.get("current_assignment_version", 0))
        if ev["status"] == "recovery_needed":
            raise EventNotOpenError(
                "A withdrawal required human recovery intervention. Assignments are paused until resolved."
            )
        if ev["status"] != "drawn" or current_version <= 0:
            raise EventNotFoundError("Assignments have not been drawn for this event yet.")

        edge = self._repo.get_single_assignment(
            event_id=event_id,
            version=current_version,
            giver_user_id=user["user_id"],
        )
        if not edge:
            raise EventNotFoundError("No active assignment found for your account.")

        recipient_id = str(edge["recipient_user_id"])
        recipient_member = self._repo.get_participant(event_id, recipient_id)
        if not recipient_member:
            raise EventNotFoundError("Assigned recipient record not found.")

        wishlist_doc = self._repo.get_wishlist(event_id, recipient_id)
        raw_items = wishlist_doc.get("items", []) if wishlist_doc else []
        formatted_items = [self._format_wishlist_item(event_id, i) for i in raw_items]

        # Engine budget/priority partition using exact integer minor units (Decimal, never float)
        engine_items = [
            {**item, "price": Decimal(int(item["price_minor"]))}
            for item in formatted_items
        ]
        partitioned = filter_wishlist_by_budget(
            wishlist_items=engine_items,
            max_budget=Decimal(int(ev["budget_amount_minor"])),
            budget_currency_code=ev["budget_currency_code"],
        )

        def _strip_temp_price(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
            cleaned: list[dict[str, Any]] = []
            for r in rows:
                copy_item = dict(r)
                copy_item.pop("price", None)
                cleaned.append(copy_item)
            return cleaned

        within_budget = _strip_temp_price(partitioned["within_budget"])
        over_budget = _strip_temp_price(partitioned["over_budget"])

        recipient_view: dict[str, Any] = {
            "display_name": recipient_member["display_name_snapshot"],
        }
        if self._settings.expose_recipient_location:
            recipient_view["city"] = recipient_member["city"]
            recipient_view["country_code"] = recipient_member["country_code"]

        return {
            "event_id": event_id,
            "assignment_version": current_version,
            "budget": {
                "amount_minor": int(ev["budget_amount_minor"]),
                "currency": ev["budget_currency_code"],
            },
            "recipient": recipient_view,
            "wishlist": {
                "items": within_budget + over_budget,
                "within_budget": within_budget,
                "over_budget": over_budget,
                "updated_at": wishlist_doc["updated_at"] if wishlist_doc else None,
            },
            "updated_at": edge["created_at"],
        }

    # ------------------------------------------------------------------
    # Immediate Self-Withdrawal & Dropout Recovery
    # ------------------------------------------------------------------

    def withdraw_self(
        self,
        identity: AuthenticatedIdentity,
        event_id: str,
    ) -> dict[str, Any]:
        """D-031: Only the authenticated participant may withdraw themselves, immediately."""
        user = self.get_or_sync_authenticated_user(identity)
        ev, member = self._require_event_and_membership(event_id, user["user_id"])

        if member["participant_status"] == PARTICIPANT_STATUS_WITHDRAWN:
            return {
                "event_id": event_id,
                "participant_status": PARTICIPANT_STATUS_WITHDRAWN,
                "recovery_status": "already_withdrawn",
            }

        source_version = int(ev.get("current_assignment_version", 0))

        # Case 1: Pre-draw withdrawal (or event already in recovery_needed)
        if source_version == 0 or ev["status"] != "drawn":
            self._repo.update_participant_status(
                event_id,
                user["user_id"],
                PARTICIPANT_STATUS_WITHDRAWN,
            )
            return {
                "event_id": event_id,
                "participant_status": PARTICIPANT_STATUS_WITHDRAWN,
                "event_status": ev["status"],
                "recovery_status": "not_required",
            }

        # Case 2: Post-draw withdrawal -> immediate minimum-disruption recovery
        participants = self._repo.list_participants(event_id)
        current_assignments = self._repo.get_assignments_for_version(event_id, source_version)
        recovery_case_id = str(uuid.uuid4())
        now = _utc_now_iso()

        remaining_snapshot = [
            (
                {**p, "participant_status": PARTICIPANT_STATUS_WITHDRAWN}
                if p["user_id"] == user["user_id"]
                else p
            )
            for p in participants
        ]

        try:
            repair = self._engine.run_dropout_recovery(
                event_id=event_id,
                source_assignment_version=source_version,
                current_assignments=current_assignments,
                withdrawn_user_id=user["user_id"],
                participants=participants,
            )
        except InfeasibleRecoveryError as exc:
            diagnostics = compute_infeasibility_diagnostics(remaining_snapshot, str(exc))
            infeasible_case = {
                "recovery_case_id": recovery_case_id,
                "event_id": event_id,
                "withdrawn_user_id": user["user_id"],
                "source_assignment_version": source_version,
                "target_assignment_version": None,
                "status": "infeasible",
                "created_at": now,
                "resolved_at": None,
                "diagnostic_summary": {
                    "recovery_status": "infeasible",
                    "diagnostics": diagnostics,
                },
            }
            self._repo.record_infeasible_withdrawal(
                event_id=event_id,
                withdrawn_user_id=user["user_id"],
                expected_version=source_version,
                recovery_case=infeasible_case,
            )
            return {
                "event_id": event_id,
                "participant_status": PARTICIPANT_STATUS_WITHDRAWN,
                "event_status": "recovery_needed",
                "recovery_status": "infeasible",
                "recovery_case_id": recovery_case_id,
            }

        # Mandatory Independent Validator check BEFORE recovery commit (P-004)
        validate_assignment_mapping(repair["assignments"], remaining_snapshot)

        new_version = source_version + 1
        succeeded_case = {
            "recovery_case_id": recovery_case_id,
            "event_id": event_id,
            "withdrawn_user_id": user["user_id"],
            "source_assignment_version": source_version,
            "target_assignment_version": new_version,
            "status": "succeeded",
            "created_at": now,
            "resolved_at": now,
            "diagnostic_summary": repair["safe_diagnostic_summary"],
        }
        self._repo.commit_dropout_recovery(
            event_id=event_id,
            withdrawn_user_id=user["user_id"],
            expected_version=source_version,
            new_version=new_version,
            recovery_case=succeeded_case,
            assignments=repair["assignments"],
            algorithm_metadata=repair["algorithm_metadata"],
            notifications=repair["notifications"],
            ttl_epoch=_one_year_ttl_epoch(),
        )

        # NEVER return `assignments` or `affected_givers` IDs!
        return {
            "event_id": event_id,
            "participant_status": PARTICIPANT_STATUS_WITHDRAWN,
            "event_status": "drawn",
            "recovery_status": "succeeded",
            "recovery_case_id": recovery_case_id,
            "assignment_version": new_version,
        }

    def get_recovery_status(
        self,
        identity: AuthenticatedIdentity,
        event_id: str,
    ) -> dict[str, Any]:
        user = self.get_or_sync_authenticated_user(identity)
        ev, _ = self._require_event_and_membership(event_id, user["user_id"])
        is_organizer = ev["organizer_user_id"] == user["user_id"]
        cases = self._repo.list_recovery_cases(event_id)

        if not is_organizer:
            # Non-organizer participants receive only high-level event operational status
            return {
                "event_id": event_id,
                "event_status": ev["status"],
                "current_assignment_version": int(ev.get("current_assignment_version", 0)),
                "recovery_needed": ev["status"] == "recovery_needed",
            }

        participants = self._repo.list_participants(event_id)
        feasibility = self._compute_operational_readiness(participants)
        return {
            "event_id": event_id,
            "event_status": ev["status"],
            "current_assignment_version": int(ev.get("current_assignment_version", 0)),
            "recovery_needed": ev["status"] == "recovery_needed",
            "current_feasibility": feasibility,
            "recovery_cases": cases,
        }

    # ------------------------------------------------------------------
    # Dashboard Notifications (Zero-Secret Notices)
    # ------------------------------------------------------------------

    def list_event_notifications(
        self,
        identity: AuthenticatedIdentity,
        event_id: str,
    ) -> dict[str, Any]:
        user = self.get_or_sync_authenticated_user(identity)
        self._require_event_and_membership(event_id, user["user_id"])
        notices = self._repo.list_notifications(event_id, user["user_id"])
        return {"event_id": event_id, "notifications": notices}

    def list_all_notifications(
        self,
        identity: AuthenticatedIdentity,
    ) -> dict[str, Any]:
        user = self.get_or_sync_authenticated_user(identity)
        notices = self._repo.list_all_user_notifications(user["user_id"])
        return {"notifications": notices}

    def acknowledge_notification(
        self,
        identity: AuthenticatedIdentity,
        event_id: str,
        notification_id: str,
    ) -> dict[str, Any]:
        user = self.get_or_sync_authenticated_user(identity)
        self._require_event_and_membership(event_id, user["user_id"])
        found = self._repo.mark_notification_read(notification_id, user["user_id"])
        if not found:
            raise EventNotFoundError("Notification not found.")
        return {"notification_id": notification_id, "status": "read"}
