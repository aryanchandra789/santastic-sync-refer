"""Authentication and identity provider port interfaces."""

from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True)
class AuthenticatedIdentity:
    """Verified caller identity extracted from a validated token."""

    user_id: str  # Stable Cognito `sub` or internal user UUID
    email_normalized: str | None = None
    display_name: str | None = None
    token_jti: str | None = None
    issued_at_epoch: int | None = None


class IdentityProviderPort(Protocol):
    """Verifies bearer tokens and resolves stable caller `user_id`."""

    def verify_bearer_token(self, token: str) -> AuthenticatedIdentity:
        ...

    def verify_request_claims(self, claims: dict[str, Any]) -> AuthenticatedIdentity:
        ...
