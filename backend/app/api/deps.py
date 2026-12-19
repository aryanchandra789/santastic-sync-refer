"""FastAPI dependency wiring for service and verified identity resolution."""

from fastapi import Depends, Request

from app.domain.services import SantasticSyncService
from app.errors import UnauthenticatedError
from app.ports.auth import AuthenticatedIdentity, IdentityProviderPort


def get_service(request: Request) -> SantasticSyncService:
    return request.app.state.service


def get_auth_provider(request: Request) -> IdentityProviderPort:
    return request.app.state.auth_provider


def get_current_identity(
    request: Request,
    auth_provider: IdentityProviderPort = Depends(get_auth_provider),
) -> AuthenticatedIdentity:
    """Resolves caller `user_id` strictly from verified JWT or API Gateway authorizer claims.

    NEVER trusts client-supplied `user_id` or `email` in request JSON or query params.
    """
    # 1. Prefer direct cryptographic Bearer token validation whenever Authorization header is present
    auth_header = request.headers.get("Authorization", "").strip()
    if auth_header:
        parts = auth_header.split(" ", 1)
        if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
            raise UnauthenticatedError("Authorization header must use Bearer token scheme.")
        return auth_provider.verify_bearer_token(parts[1].strip())

    # 2. Fallback to AWS API Gateway HTTP API verified JWT authorizer claims
    aws_event = request.scope.get("aws.event")
    if isinstance(aws_event, dict):
        req_ctx = aws_event.get("requestContext") or {}
        authorizer = req_ctx.get("authorizer") or {}
        claims = (authorizer.get("jwt") or {}).get("claims") or authorizer.get("claims")
        if isinstance(claims, dict) and claims.get("sub"):
            return auth_provider.verify_request_claims(claims)

    raise UnauthenticatedError("Missing Authorization header.")
