"""Authentication and single-session identity routes."""

from typing import Any

from fastapi import APIRouter, Depends, Request, status

from app.api.deps import get_current_identity, get_service
from app.config import Settings
from app.domain.services import SantasticSyncService
from app.ports.auth import AuthenticatedIdentity
from app.schemas import LoginRequest, SignupRequest

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/config")
def get_auth_config(request: Request) -> dict[str, Any]:
    settings: Settings = request.app.state.settings
    return {
        "auth_mode": settings.auth_mode,
        "cognito": (
            {
                "region": settings.aws_region,
                "user_pool_id": settings.cognito_user_pool_id,
                "app_client_id": settings.cognito_app_client_id,
            }
            if settings.auth_mode == "cognito"
            else None
        ),
    }


@router.post("/signup", status_code=status.HTTP_201_CREATED)
def signup(
    payload: SignupRequest,
    service: SantasticSyncService = Depends(get_service),
) -> dict[str, Any]:
    return service.signup_local_user(
        email=payload.email,
        password=payload.password,
        display_name=payload.display_name,
    )


@router.post("/login")
def login(
    payload: LoginRequest,
    service: SantasticSyncService = Depends(get_service),
) -> dict[str, Any]:
    return service.login_local_user(
        email=payload.email,
        password=payload.password,
        remember_me=payload.remember_me,
    )


@router.post("/session")
def establish_session(
    identity: AuthenticatedIdentity = Depends(get_current_identity),
    service: SantasticSyncService = Depends(get_service),
) -> dict[str, Any]:
    """Binds a newly authenticated token (Cognito or local) as the sole active user session."""
    return {"user": service.establish_authenticated_session(identity)}


@router.post("/logout")
def logout(
    identity: AuthenticatedIdentity = Depends(get_current_identity),
    service: SantasticSyncService = Depends(get_service),
) -> dict[str, Any]:
    """Revokes the caller's active session server-side immediately."""
    return service.logout_authenticated_session(identity)


@router.get("/me")
def get_me(
    identity: AuthenticatedIdentity = Depends(get_current_identity),
    service: SantasticSyncService = Depends(get_service),
) -> dict[str, Any]:
    return {"user": service.get_or_sync_authenticated_user(identity)}
