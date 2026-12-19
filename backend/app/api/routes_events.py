"""REST endpoints implementing docs/API_SPEC.md with strict server-side authorization."""

from typing import Any

from fastapi import APIRouter, Depends, File, Response, UploadFile, status

from app.api.deps import get_current_identity, get_service
from app.domain.services import SantasticSyncService
from app.ports.auth import AuthenticatedIdentity
from app.schemas import (
    CreateEventRequest,
    JoinInvitationRequest,
    PutWishlistRequest,
    UpdateEventRequest,
    UpdateProfileRequest,
)

router = APIRouter(tags=["events"])


# --- Events ---


@router.post("/events", status_code=status.HTTP_201_CREATED)
def create_event(
    payload: CreateEventRequest,
    identity: AuthenticatedIdentity = Depends(get_current_identity),
    service: SantasticSyncService = Depends(get_service),
) -> dict[str, Any]:
    return service.create_event(
        identity=identity,
        name=payload.name,
        budget_amount_minor=payload.budget.amount_minor,
        budget_currency=payload.budget.currency,
        registration_close_at=payload.registration_close_at,
        city=payload.city,
        country_code=payload.country_code,
        display_name=payload.display_name,
        previous_year_recipient_email=payload.previous_year_recipient_email,
    )


@router.get("/events")
def list_events(
    identity: AuthenticatedIdentity = Depends(get_current_identity),
    service: SantasticSyncService = Depends(get_service),
) -> dict[str, Any]:
    return {"events": service.list_my_events(identity)}


@router.get("/events/{event_id}")
def get_event(
    event_id: str,
    identity: AuthenticatedIdentity = Depends(get_current_identity),
    service: SantasticSyncService = Depends(get_service),
) -> dict[str, Any]:
    return service.get_event_details(identity=identity, event_id=event_id)


@router.patch("/events/{event_id}")
def update_event(
    event_id: str,
    payload: UpdateEventRequest,
    identity: AuthenticatedIdentity = Depends(get_current_identity),
    service: SantasticSyncService = Depends(get_service),
) -> dict[str, Any]:
    return service.update_event_settings(
        identity=identity,
        event_id=event_id,
        name=payload.name,
        budget_amount_minor=payload.budget.amount_minor if payload.budget else None,
        budget_currency=payload.budget.currency if payload.budget else None,
        registration_close_at=payload.registration_close_at,
        resolution_action=payload.resolution_action,
    )


# --- Single-Use Invitations & Join ---


@router.post("/events/{event_id}/invitations", status_code=status.HTTP_201_CREATED)
def create_invitation(
    event_id: str,
    identity: AuthenticatedIdentity = Depends(get_current_identity),
    service: SantasticSyncService = Depends(get_service),
) -> dict[str, Any]:
    return service.create_invitation(identity=identity, event_id=event_id)


@router.get("/events/{event_id}/invitations")
def list_invitations(
    event_id: str,
    identity: AuthenticatedIdentity = Depends(get_current_identity),
    service: SantasticSyncService = Depends(get_service),
) -> dict[str, Any]:
    return {"invitations": service.list_invitations(identity=identity, event_id=event_id)}


@router.get("/invitations/{token}")
def preview_invitation(
    token: str,
    service: SantasticSyncService = Depends(get_service),
) -> dict[str, Any]:
    return service.preview_invitation(raw_token=token)


@router.post("/invitations/{token}/join")
def join_with_invitation(
    token: str,
    payload: JoinInvitationRequest,
    identity: AuthenticatedIdentity = Depends(get_current_identity),
    service: SantasticSyncService = Depends(get_service),
) -> dict[str, Any]:
    return service.join_event_with_invitation(
        identity=identity,
        raw_token=token,
        display_name=payload.display_name,
        city=payload.city,
        country_code=payload.country_code,
        previous_year_recipient_email=payload.previous_year_recipient_email,
    )


# --- Member Roster & Own Profile ---


@router.get("/events/{event_id}/participants")
def list_event_participants(
    event_id: str,
    identity: AuthenticatedIdentity = Depends(get_current_identity),
    service: SantasticSyncService = Depends(get_service),
) -> dict[str, Any]:
    return service.get_member_roster(identity=identity, event_id=event_id)


@router.get("/events/{event_id}/me/profile")
def get_my_profile(
    event_id: str,
    identity: AuthenticatedIdentity = Depends(get_current_identity),
    service: SantasticSyncService = Depends(get_service),
) -> dict[str, Any]:
    return service.get_own_profile(identity=identity, event_id=event_id)


@router.patch("/events/{event_id}/me/profile")
def update_my_profile(
    event_id: str,
    payload: UpdateProfileRequest,
    identity: AuthenticatedIdentity = Depends(get_current_identity),
    service: SantasticSyncService = Depends(get_service),
) -> dict[str, Any]:
    update_prev = "previous_year_recipient_email" in payload.model_fields_set
    return service.update_own_profile(
        identity=identity,
        event_id=event_id,
        display_name=payload.display_name,
        city=payload.city,
        country_code=payload.country_code,
        previous_year_recipient_email=payload.previous_year_recipient_email,
        update_previous_year_field=update_prev,
    )


# --- Private Wishlists & Images ---


@router.get("/events/{event_id}/me/wishlist")
def get_my_wishlist(
    event_id: str,
    identity: AuthenticatedIdentity = Depends(get_current_identity),
    service: SantasticSyncService = Depends(get_service),
) -> dict[str, Any]:
    return service.get_own_wishlist(identity=identity, event_id=event_id)


@router.put("/events/{event_id}/me/wishlist")
def put_my_wishlist(
    event_id: str,
    payload: PutWishlistRequest,
    identity: AuthenticatedIdentity = Depends(get_current_identity),
    service: SantasticSyncService = Depends(get_service),
) -> dict[str, Any]:
    return service.update_own_wishlist(
        identity=identity,
        event_id=event_id,
        raw_items=[item.model_dump() for item in payload.items],
    )


@router.post("/events/{event_id}/me/wishlist/images", status_code=status.HTTP_201_CREATED)
async def upload_wishlist_image(
    event_id: str,
    file: UploadFile = File(...),
    identity: AuthenticatedIdentity = Depends(get_current_identity),
    service: SantasticSyncService = Depends(get_service),
) -> dict[str, Any]:
    data = await file.read()
    return service.upload_wishlist_image(
        identity=identity,
        event_id=event_id,
        content_type=file.content_type or "application/octet-stream",
        image_bytes=data,
    )


@router.get("/events/{event_id}/wishlist-images/{image_id}")
def get_wishlist_image(
    event_id: str,
    image_id: str,
    identity: AuthenticatedIdentity = Depends(get_current_identity),
    service: SantasticSyncService = Depends(get_service),
) -> Response:
    image_bytes, content_type = service.get_authorized_wishlist_image(
        identity=identity,
        event_id=event_id,
        image_id=image_id,
    )
    return Response(
        content=image_bytes,
        media_type=content_type,
        headers={"Cache-Control": "private, no-store"},
    )


# --- Draw, Own Assignment Reveal, Immediate Self-Withdrawal & Recovery ---


@router.post("/events/{event_id}/draw")
def run_event_draw(
    event_id: str,
    identity: AuthenticatedIdentity = Depends(get_current_identity),
    service: SantasticSyncService = Depends(get_service),
) -> dict[str, Any]:
    return service.execute_draw(identity=identity, event_id=event_id)


@router.get("/events/{event_id}/me/assignment")
def get_my_assignment(
    event_id: str,
    identity: AuthenticatedIdentity = Depends(get_current_identity),
    service: SantasticSyncService = Depends(get_service),
) -> dict[str, Any]:
    return service.get_own_assignment(identity=identity, event_id=event_id)


@router.post("/events/{event_id}/withdraw")
def withdraw_self_from_event(
    event_id: str,
    identity: AuthenticatedIdentity = Depends(get_current_identity),
    service: SantasticSyncService = Depends(get_service),
) -> dict[str, Any]:
    return service.withdraw_self(identity=identity, event_id=event_id)


@router.get("/events/{event_id}/recovery-status")
def get_event_recovery_status(
    event_id: str,
    identity: AuthenticatedIdentity = Depends(get_current_identity),
    service: SantasticSyncService = Depends(get_service),
) -> dict[str, Any]:
    return service.get_recovery_status(identity=identity, event_id=event_id)


# --- Zero-Secret Dashboard Notifications ---


@router.get("/events/{event_id}/me/notifications")
def list_event_notifications(
    event_id: str,
    identity: AuthenticatedIdentity = Depends(get_current_identity),
    service: SantasticSyncService = Depends(get_service),
) -> dict[str, Any]:
    return service.list_event_notifications(identity=identity, event_id=event_id)


@router.get("/me/notifications")
def list_all_my_notifications(
    identity: AuthenticatedIdentity = Depends(get_current_identity),
    service: SantasticSyncService = Depends(get_service),
) -> dict[str, Any]:
    return service.list_all_notifications(identity=identity)


@router.post("/events/{event_id}/me/notifications/{notification_id}/read")
def mark_notification_read(
    event_id: str,
    notification_id: str,
    identity: AuthenticatedIdentity = Depends(get_current_identity),
    service: SantasticSyncService = Depends(get_service),
) -> dict[str, Any]:
    return service.acknowledge_notification(
        identity=identity,
        event_id=event_id,
        notification_id=notification_id,
    )
