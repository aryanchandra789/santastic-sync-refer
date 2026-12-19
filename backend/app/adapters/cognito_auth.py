"""Amazon Cognito JWT identity adapter for deployed AWS environments.

Validates Cognito RS256 tokens against the User Pool JWKS endpoint and extracts
the immutable Cognito `sub`, `jti`, and `iat` claims per SECURITY_PRIVACY.md Section 2.

Includes an RFC 8017 Section 8.2.2 RSASSA-PKCS1-v1_5 SHA-256 verifier fallback when
`PyJWT` is installed without the binary `cryptography` C-extension, ensuring cross-platform
Windows/Linux AWS SAM Lambda packaging works reliably while automatically preferring
`cryptography` whenever present.
"""

import base64
import hashlib
import hmac
import json
import time
from typing import Any
import urllib.request

import jwt

from app.config import Settings
from app.errors import UnauthenticatedError
from app.ports.auth import AuthenticatedIdentity

# RFC 8017 Section 9.2 DER-encoded DigestInfo prefix for SHA-256 (19 bytes)
_SHA256_DIGEST_INFO_PREFIX = bytes.fromhex("3031300d060960864801650304020105000420")
_JWKS_CACHE_TTL_SECONDS = 3600


def _b64url_decode(segment: str) -> bytes:
    padded = segment + "=" * ((4 - len(segment) % 4) % 4)
    return base64.urlsafe_b64decode(padded.encode("ascii"))


def _verify_rs256_jwk_rfc8017(
    signing_input: bytes,
    signature: bytes,
    jwk_dict: dict[str, Any],
) -> bool:
    """RFC 8017 §8.2.2 deterministic RSASSA-PKCS1-v1_5 SHA-256 verification."""
    if jwk_dict.get("kty") != "RSA":
        return False
    alg = jwk_dict.get("alg")
    if alg and alg != "RS256":
        return False
    use = jwk_dict.get("use")
    if use and use != "sig":
        return False

    n_b64 = jwk_dict.get("n")
    e_b64 = jwk_dict.get("e")
    if not isinstance(n_b64, str) or not isinstance(e_b64, str):
        return False

    n_bytes = _b64url_decode(n_b64)
    e_bytes = _b64url_decode(e_b64)
    n = int.from_bytes(n_bytes, "big")
    e = int.from_bytes(e_bytes, "big")

    # Enforce strong RSA modulus (>= 2048 bits) and valid odd public exponent
    if n.bit_length() < 2048 or e < 65537 or e % 2 == 0 or e >= n:
        return False

    k = (n.bit_length() + 7) // 8
    if len(signature) != k:
        return False

    s = int.from_bytes(signature, "big")
    if s < 0 or s >= n:
        return False

    m = pow(s, e, n)
    em = m.to_bytes(k, "big")

    digest = hashlib.sha256(signing_input).digest()
    t = _SHA256_DIGEST_INFO_PREFIX + digest
    if k < len(t) + 11:
        return False

    ps_len = k - len(t) - 3
    expected_em = b"\x00\x01" + (b"\xff" * ps_len) + b"\x00" + t
    return hmac.compare_digest(em, expected_em)


def _parse_optional_int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


class CognitoJwtAuthAdapter:
    """Verifies Amazon Cognito RS256 JWT tokens and API Gateway authorizer claims."""

    def __init__(
        self,
        settings: Settings,
        jwks_fetcher: Any | None = None,
    ) -> None:
        if not settings.cognito_user_pool_id:
            raise ValueError("COGNITO_USER_POOL_ID is required when AUTH_MODE=cognito.")
        self._issuer = (
            f"https://cognito-idp.{settings.aws_region}.amazonaws.com/"
            f"{settings.cognito_user_pool_id}"
        )
        self._jwks_url = f"{self._issuer}/.well-known/jwks.json"
        self._client_id = settings.cognito_app_client_id
        self._jwks_fetcher = jwks_fetcher
        self._cached_keys_by_kid: dict[str, dict[str, Any]] = {}
        self._cache_expires_at: float = 0.0

    def _fetch_jwks(self) -> dict[str, dict[str, Any]]:
        if self._jwks_fetcher is not None:
            payload = self._jwks_fetcher(self._jwks_url)
        else:
            req = urllib.request.Request(
                self._jwks_url,
                headers={"Accept": "application/json"},
                method="GET",
            )
            with urllib.request.urlopen(req, timeout=5.0) as resp:
                payload = json.loads(resp.read().decode("utf-8"))

        keys = payload.get("keys") if isinstance(payload, dict) else None
        if not isinstance(keys, list):
            raise UnauthenticatedError("Invalid Cognito JWKS metadata.")

        by_kid: dict[str, dict[str, Any]] = {}
        for entry in keys:
            if isinstance(entry, dict) and isinstance(entry.get("kid"), str):
                by_kid[entry["kid"]] = entry
        self._cached_keys_by_kid = by_kid
        self._cache_expires_at = time.monotonic() + _JWKS_CACHE_TTL_SECONDS
        return by_kid

    def _get_jwk_for_kid(self, kid: str) -> dict[str, Any]:
        now = time.monotonic()
        if now >= self._cache_expires_at or kid not in self._cached_keys_by_kid:
            self._fetch_jwks()
        jwk_entry = self._cached_keys_by_kid.get(kid)
        if not jwk_entry:
            raise UnauthenticatedError("Unknown Cognito signing key identifier.")
        return jwk_entry

    def verify_bearer_token(self, token: str) -> AuthenticatedIdentity:
        clean_token = (token or "").strip()
        if not clean_token:
            raise UnauthenticatedError("Missing Cognito bearer token.")

        parts = clean_token.split(".")
        if len(parts) != 3:
            raise UnauthenticatedError("Malformed Cognito JWT.")

        try:
            header = jwt.get_unverified_header(clean_token)
        except jwt.InvalidTokenError as exc:
            raise UnauthenticatedError("Malformed Cognito JWT header.") from exc

        if header.get("alg") != "RS256":
            raise UnauthenticatedError("Unsupported Cognito JWT signing algorithm.")
        kid = header.get("kid")
        if not isinstance(kid, str) or not kid.strip():
            raise UnauthenticatedError("Missing Cognito JWT key identifier.")

        jwk_entry = self._get_jwk_for_kid(kid.strip())

        # Verify cryptographic RS256 signature (prefer PyJWT/cryptography if available, else RFC 8017)
        has_native_rs256 = "RS256" in jwt.algorithms.get_default_algorithms()
        try:
            if has_native_rs256:
                from jwt.algorithms import RSAAlgorithm

                public_key = RSAAlgorithm.from_jwk(json.dumps(jwk_entry))
                claims = jwt.decode(
                    clean_token,
                    public_key,
                    algorithms=["RS256"],
                    issuer=self._issuer,
                    options={"require": ["sub", "iss", "exp"], "verify_aud": False},
                )
            else:
                signing_input = f"{parts[0]}.{parts[1]}".encode("ascii")
                signature = _b64url_decode(parts[2])
                if not _verify_rs256_jwk_rfc8017(signing_input, signature, jwk_entry):
                    raise UnauthenticatedError("Invalid Cognito token signature.")
                claims = jwt.decode(
                    clean_token,
                    options={
                        "verify_signature": False,
                        "require": ["sub", "iss", "exp"],
                        "verify_exp": True,
                        "verify_iss": True,
                        "verify_aud": False,
                    },
                    issuer=self._issuer,
                )
        except UnauthenticatedError:
            raise
        except jwt.ExpiredSignatureError as exc:
            raise UnauthenticatedError("Cognito token has expired.") from exc
        except Exception as exc:
            raise UnauthenticatedError("Invalid Cognito token.") from exc

        return self.verify_request_claims(claims)

    def verify_request_claims(self, claims: dict[str, Any]) -> AuthenticatedIdentity:
        iss = str(claims.get("iss") or "").strip()
        if iss and iss != self._issuer:
            raise UnauthenticatedError("Cognito token issuer mismatch.")

        token_use = str(claims.get("token_use") or "").strip()
        if token_use and token_use not in {"id", "access"}:
            raise UnauthenticatedError("Invalid Cognito token_use claim.")

        if self._client_id:
            if token_use == "id":
                token_client = claims.get("aud")
            elif token_use == "access":
                token_client = claims.get("client_id")
            else:
                token_client = claims.get("aud") or claims.get("client_id")
            if token_client != self._client_id:
                raise UnauthenticatedError("Cognito token audience mismatch.")

        sub = str(claims.get("sub") or "").strip()
        if not sub:
            raise UnauthenticatedError("Missing Cognito 'sub' claim.")

        email = claims.get("email")
        raw_name = claims.get("name")
        raw_username = claims.get("cognito:username")
        # Avoid exposing raw UUID `sub` as display_name when email is the username
        display_name: str | None = None
        if raw_name and str(raw_name).strip():
            display_name = str(raw_name).strip()
        elif raw_username and str(raw_username).strip() and str(raw_username).strip() != sub:
            display_name = str(raw_username).strip()

        raw_jti = str(claims.get("jti") or claims.get("origin_jti") or "").strip() or None
        iat = _parse_optional_int(claims.get("iat"))

        return AuthenticatedIdentity(
            user_id=sub,
            email_normalized=str(email).strip().lower() if email else None,
            display_name=display_name,
            token_jti=raw_jti,
            issued_at_epoch=iat,
        )
