"""Pydantic request schemas for API boundary validation.

Enforces strict types and integer minor units for money (never binary float).
"""

from pydantic import BaseModel, ConfigDict, Field, StrictInt


class SignupRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(..., min_length=3, max_length=254)
    password: str = Field(..., min_length=8, max_length=128)
    display_name: str = Field(..., min_length=1, max_length=100)


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(..., min_length=3, max_length=254)
    password: str = Field(..., min_length=1, max_length=128)
    remember_me: bool = False


class BudgetInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    amount_minor: StrictInt = Field(..., ge=0)
    currency: str = Field(..., min_length=3, max_length=3)


class CreateEventRequest(BaseModel):
    """Creates an event and automatically enrolls the organizer as a participant."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=1, max_length=140)
    budget: BudgetInput
    registration_close_at: str = Field(..., min_length=10, max_length=64)
    city: str = Field(..., min_length=1, max_length=120)
    country_code: str = Field(..., min_length=2, max_length=2)
    display_name: str | None = Field(default=None, min_length=1, max_length=100)
    previous_year_recipient_email: str | None = Field(default=None, max_length=254)


class UpdateEventRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=140)
    budget: BudgetInput | None = None
    registration_close_at: str | None = Field(default=None, min_length=10, max_length=64)
    resolution_action: str | None = Field(default=None, max_length=40)


class JoinInvitationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str = Field(..., min_length=1, max_length=100)
    city: str = Field(..., min_length=1, max_length=120)
    country_code: str = Field(..., min_length=2, max_length=2)
    previous_year_recipient_email: str | None = Field(default=None, max_length=254)


class UpdateProfileRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str | None = Field(default=None, min_length=1, max_length=100)
    city: str | None = Field(default=None, min_length=1, max_length=120)
    country_code: str | None = Field(default=None, min_length=2, max_length=2)
    previous_year_recipient_email: str | None = Field(default=None, max_length=254)


class WishlistItemInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    item_id: str | None = Field(default=None, max_length=80)
    title: str = Field(..., min_length=1, max_length=200)
    price_minor: StrictInt = Field(default=0, ge=0)
    priority: StrictInt | None = Field(default=None, ge=1, le=9999)
    link: str | None = Field(default=None, max_length=1024)
    image_ref: str | None = Field(default=None, max_length=128)


class PutWishlistRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[WishlistItemInput] = Field(default_factory=list, max_length=50)
