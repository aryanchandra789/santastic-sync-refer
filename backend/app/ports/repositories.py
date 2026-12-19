"""Repository port interface covering the 10 logical stores in DATA_MODEL.md."""

from typing import Any, Iterable, Protocol


class RepositoryPort(Protocol):
    """Persistence contract shared by SQLite and Multi-Table DynamoDB adapters."""

    # --- Users ---
    def upsert_user(self, user_item: dict[str, Any]) -> dict[str, Any]:
        ...

    def get_user(self, user_id: str) -> dict[str, Any] | None:
        ...

    def get_user_by_email(self, email_normalized: str) -> dict[str, Any] | None:
        ...

    def update_user_session(
        self,
        user_id: str,
        active_session_jti: str | None,
        active_session_iat: int | None,
        last_revoked_jti: str | None = None,
        revoked_at_epoch: int | None = None,
    ) -> None:
        ...

    # --- Events ---
    def create_event_with_organizer(
        self,
        event_item: dict[str, Any],
        organizer_participant: dict[str, Any],
    ) -> None:
        ...

    def get_event(self, event_id: str) -> dict[str, Any] | None:
        ...

    def list_events_for_user(self, user_id: str) -> list[dict[str, Any]]:
        ...

    def update_event(self, event_id: str, updates: dict[str, Any]) -> dict[str, Any]:
        ...

    # --- EventParticipants ---
    def get_participant(self, event_id: str, user_id: str) -> dict[str, Any] | None:
        ...

    def list_participants(self, event_id: str) -> list[dict[str, Any]]:
        ...

    def put_participant(self, participant_item: dict[str, Any]) -> None:
        ...

    def update_participant_profile(
        self,
        event_id: str,
        user_id: str,
        updates: dict[str, Any],
    ) -> dict[str, Any]:
        ...

    def update_participant_status(
        self,
        event_id: str,
        user_id: str,
        status: str,
    ) -> None:
        ...

    # --- PriorYearParticipantEmails (backend-only, 1-year retention) ---
    def prior_year_email_exists(self, email_normalized: str) -> bool:
        ...

    def list_prior_year_emails(self) -> set[str]:
        ...

    def record_prior_year_emails(
        self,
        emails_normalized: Iterable[str],
        expires_at_epoch: int,
    ) -> None:
        ...

    # --- Wishlists & Private Images ---
    def get_wishlist(self, event_id: str, owner_user_id: str) -> dict[str, Any] | None:
        ...

    def put_wishlist(
        self,
        event_id: str,
        owner_user_id: str,
        items: list[dict[str, Any]],
    ) -> dict[str, Any]:
        ...

    def put_wishlist_image(
        self,
        image_id: str,
        event_id: str,
        owner_user_id: str,
        content_type: str,
        data: bytes,
    ) -> None:
        ...

    def get_wishlist_image(self, image_id: str) -> dict[str, Any] | None:
        ...

    # --- Invitations (stores SHA-256 token_hash only) ---
    def put_invitation(self, invitation_item: dict[str, Any]) -> None:
        ...

    def get_invitation_by_hash(self, token_hash: str) -> dict[str, Any] | None:
        ...

    def list_invitations_for_event(self, event_id: str) -> list[dict[str, Any]]:
        ...

    def redeem_invitation_and_join(
        self,
        token_hash: str,
        participant_item: dict[str, Any],
        max_participants: int,
    ) -> None:
        ...

    def expire_event_invitations(self, event_id: str) -> None:
        ...

    # --- AssignmentVersions & Assignments (backend-only full graph) ---
    def get_single_assignment(
        self,
        event_id: str,
        version: int,
        giver_user_id: str,
    ) -> dict[str, Any] | None:
        ...

    def get_assignments_for_version(
        self,
        event_id: str,
        version: int,
    ) -> dict[str, str]:
        ...

    def is_current_assigned_santa(
        self,
        event_id: str,
        version: int,
        santa_user_id: str,
        recipient_user_id: str,
    ) -> bool:
        ...

    def get_assignment_version_metadata(
        self,
        event_id: str,
        version: int,
    ) -> dict[str, Any] | None:
        ...

    def publish_initial_draw(
        self,
        event_id: str,
        expected_version: int,
        new_version: int,
        assignments: dict[str, str],
        algorithm_metadata: dict[str, Any],
        notifications: list[dict[str, Any]],
        participant_emails: Iterable[str],
        ttl_epoch: int,
    ) -> None:
        ...

    def commit_dropout_recovery(
        self,
        event_id: str,
        withdrawn_user_id: str,
        expected_version: int,
        new_version: int,
        recovery_case: dict[str, Any],
        assignments: dict[str, str],
        algorithm_metadata: dict[str, Any],
        notifications: list[dict[str, Any]],
        ttl_epoch: int,
    ) -> None:
        ...

    def record_infeasible_withdrawal(
        self,
        event_id: str,
        withdrawn_user_id: str,
        expected_version: int,
        recovery_case: dict[str, Any],
    ) -> None:
        ...

    # --- RecoveryCases ---
    def put_recovery_case(self, recovery_case: dict[str, Any]) -> None:
        ...

    def list_recovery_cases(self, event_id: str) -> list[dict[str, Any]]:
        ...

    # --- Notifications ---
    def list_notifications(
        self,
        event_id: str,
        recipient_user_id: str,
    ) -> list[dict[str, Any]]:
        ...

    def list_all_user_notifications(
        self,
        recipient_user_id: str,
    ) -> list[dict[str, Any]]:
        ...

    def mark_notification_read(
        self,
        notification_id: str,
        recipient_user_id: str,
    ) -> bool:
        ...
