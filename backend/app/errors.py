"""Stable error model aligned with docs/API_SPEC.md Section 8.

Client-facing error payloads NEVER include private emails, wishlists,
assignment edges, or internal stack traces.
"""

from typing import Any


class AppError(Exception):
    """Base application exception with stable error code and HTTP status."""

    def __init__(
        self,
        code: str,
        message: str,
        http_status: int = 400,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status
        self.details = details or {}


class UnauthenticatedError(AppError):
    def __init__(self, message: str = "Authentication is required.") -> None:
        super().__init__("UNAUTHENTICATED", message, http_status=401)


class ForbiddenError(AppError):
    def __init__(self, message: str = "You do not have permission for this action.") -> None:
        super().__init__("FORBIDDEN", message, http_status=403)


class EventNotFoundError(AppError):
    def __init__(self, message: str = "The requested resource was not found.") -> None:
        super().__init__("EVENT_NOT_FOUND", message, http_status=404)


class EventNotOpenError(AppError):
    def __init__(self, message: str = "This event is not open for this action.") -> None:
        super().__init__("EVENT_NOT_OPEN", message, http_status=409)


class AlreadyJoinedError(AppError):
    def __init__(self, message: str = "You have already joined this event.") -> None:
        super().__init__("ALREADY_JOINED", message, http_status=409)


class InvalidParticipantDataError(AppError):
    def __init__(self, message: str = "Invalid participant or request data.") -> None:
        super().__init__("INVALID_PARTICIPANT_DATA", message, http_status=400)


class DrawNotFeasibleError(AppError):
    def __init__(
        self,
        message: str = "No valid assignment exists under the three baseline rules.",
        diagnostics: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            "DRAW_NOT_FEASIBLE",
            message,
            http_status=422,
            details={"diagnostics": diagnostics} if diagnostics else None,
        )


class AssignmentVersionConflictError(AppError):
    def __init__(
        self,
        message: str = "Concurrent assignment state change detected. Please retry.",
    ) -> None:
        super().__init__("ASSIGNMENT_VERSION_CONFLICT", message, http_status=409)


class RecoveryNotFeasibleError(AppError):
    def __init__(
        self,
        message: str = "Post-draw withdrawal left no valid reassignment; human action is required.",
        recovery_case_id: str | None = None,
        diagnostics: dict[str, Any] | None = None,
    ) -> None:
        details: dict[str, Any] = {}
        if recovery_case_id:
            details["recovery_case_id"] = recovery_case_id
        if diagnostics:
            details["diagnostics"] = diagnostics
        super().__init__(
            "RECOVERY_NOT_FEASIBLE",
            message,
            http_status=422,
            details=details or None,
        )


class RecoveryInProgressError(AppError):
    def __init__(self, message: str = "A recovery operation is currently in progress.") -> None:
        super().__init__("RECOVERY_IN_PROGRESS", message, http_status=409)


class InvitationInvalidError(AppError):
    def __init__(self, message: str = "This invitation link is invalid or has already been used.") -> None:
        super().__init__("INVITATION_INVALID", message, http_status=404)


class InvitationExpiredError(AppError):
    def __init__(self, message: str = "This invitation link has expired.") -> None:
        super().__init__("INVITATION_EXPIRED", message, http_status=410)


class ValidatorViolationError(AppError):
    """Raised when the independent validator rejects a candidate mapping."""

    def __init__(self, message: str = "Candidate assignment failed independent validation.") -> None:
        super().__init__("INTERNAL_ERROR", message, http_status=500)
