"""Local OIDC-compatible JWT authentication adapter for portable self-hosted deployments.

Follows SECURITY_PRIVACY.md Section 2:
  - Backend validates JWT signature, issuer, audience, expiry, `jti`, `iat`, and `sub` claim.
  - Never trusts client-supplied `user_id` or `email` in request bodies for authorization.
  - Stores only salted PBKDF2-HMAC-SHA256 password hashes.
"""

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import secrets
from typing import Any
import uuid

import jwt

from app.config import Settings
from app.errors import UnauthenticatedError
from app.ports.auth import AuthenticatedIdentity

_PBKDF2_ITERATIONS = 210_000


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        _PBKDF2_ITERATIONS,
    )
    return f"pbkdf2_sha256${_PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, encoded_hash: str) -> bool:
    try:
        algo, iter_str, salt_hex, digest_hex = encoded_hash.split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
    except (ValueError, TypeError):
        return False

    candidate = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        iterations,
    )
    return hmac.compare_digest(candidate, expected)


def _parse_optional_int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


class LocalJwtAuthAdapter:
    """Signs and validates HS256 JWT tokens with verified `sub` and single-session `jti`."""

    def __init__(self, settings: Settings) -> None:
        self._secret = settings.jwt_secret
        self._issuer = settings.jwt_issuer
        self._audience = settings.jwt_audience
        self._ttl_seconds = settings.jwt_ttl_seconds

    def issue_access_token(
        self,
        user_id: str,
        email_normalized: str | None = None,
        display_name: str | None = None,
        session_jti: str | None = None,
        issued_at_epoch: int | None = None,
        ttl_seconds: int | None = None,
    ) -> str:
        now = datetime.now(timezone.utc)
        iat = issued_at_epoch if issued_at_epoch is not None else int(now.timestamp())
        jti = session_jti or str(uuid.uuid4())
        effective_ttl = ttl_seconds if ttl_seconds is not None else self._ttl_seconds
        payload: dict[str, Any] = {
            "sub": user_id,
            "jti": jti,
            "iss": self._issuer,
            "aud": self._audience,
            "iat": iat,
            "exp": iat + effective_ttl,
            "token_use": "access",
        }
        if email_normalized:
            payload["email"] = email_normalized
        if display_name:
            payload["name"] = display_name
        return jwt.encode(payload, self._secret, algorithm="HS256")

    def verify_bearer_token(self, token: str) -> AuthenticatedIdentity:
        if not token or not token.strip():
            raise UnauthenticatedError("Missing access token.")
        try:
            claims = jwt.decode(
                token.strip(),
                self._secret,
                algorithms=["HS256"],
                issuer=self._issuer,
                audience=self._audience,
                options={"require": ["sub", "iss", "aud", "exp"]},
            )
        except jwt.ExpiredSignatureError as exc:
            raise UnauthenticatedError("Access token has expired.") from exc
        except jwt.InvalidTokenError as exc:
            raise UnauthenticatedError("Invalid access token.") from exc

        return self.verify_request_claims(claims)

    def verify_request_claims(self, claims: dict[str, Any]) -> AuthenticatedIdentity:
        sub = str(claims.get("sub") or "").strip()
        if not sub:
            raise UnauthenticatedError("Token is missing verified subject claim.")
        raw_jti = str(claims.get("jti") or "").strip() or None
        iat = _parse_optional_int(claims.get("iat"))
        email = claims.get("email")
        name = claims.get("name")
        return AuthenticatedIdentity(
            user_id=sub,
            email_normalized=str(email).strip().lower() if email else None,
            display_name=str(name).strip() if name else None,
            token_jti=raw_jti,
            issued_at_epoch=iat,
        )
