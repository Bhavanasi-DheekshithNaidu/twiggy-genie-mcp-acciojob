"""Pydantic v2 schemas for the Commerce API and MCP tools."""

from typing import Literal
from pydantic import BaseModel, Field

DietType = Literal["veg", "jain", "eggetarian", "nonveg"]


def normalize_diet(value: str | None) -> str:
    if not value:
        return "nonveg"
    v = value.strip().lower().replace("-", "").replace("_", "")
    if v in {"veg", "vegetarian"}:
        return "veg"
    if v in {"jain", "jainfriendly"}:
        return "jain"
    if v in {"egg", "eggetarian"}:
        return "eggetarian"
    return "nonveg"


# ---------- Auth & Profile ----------

class SignupRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=6, max_length=128)
    name: str = Field(..., min_length=1, max_length=120)
    address: str = Field(default="MG Road, City Centre", max_length=300)
    city: str = Field(default="Bengaluru", max_length=64)
    lat: float | None = None
    lng: float | None = None
    diet: str = Field(default="veg")
    allergens: list[str] = Field(default_factory=list)
    default_budget: int = Field(default=500, ge=50, le=50000)


class LoginRequest(BaseModel):
    email: str
    password: str


class ProfileUpdateRequest(BaseModel):
    name: str | None = None
    address: str | None = None
    city: str | None = None
    lat: float | None = None
    lng: float | None = None
    diet: str | None = None
    allergens: list[str] | None = None
    default_budget: int | None = Field(default=None, ge=50, le=50000)


class UserProfileResponse(BaseModel):
    id: str
    email: str
    name: str
    address: str
    city: str
    lat: float
    lng: float
    diet: str
    allergens: list[str]
    default_budget: int


class AuthResponse(BaseModel):
    token: str
    user: UserProfileResponse


class EvalTokenRequest(BaseModel):
    diet: str = Field(default="nonveg")
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(default="Bengaluru")
    budget: int = Field(default=500, ge=0, le=100000)
    address: str | None = None


class EvalTokenResponse(BaseModel):
    token: str
    user_id: str
    profile: dict


# ---------- Restaurants & Dishes ----------

class RestaurantSummary(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    description: str
    description_flagged: bool = False
    lat: float
    lng: float
    rating: float
    open_hours: str
    is_open: bool
    price_band: int
    distance_km: float
    eta_minutes: int


class DishItem(BaseModel):
    id: str
    restaurant_id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    price: int
    prep_minutes: int
    rating: float
    eta_minutes: int
    safe_for_user: bool = True
    safety_issues: list[str] = Field(default_factory=list)


# ---------- Cart & Orders ----------

class CartAddRequest(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=1, le=20)


class CartItemView(BaseModel):
    dish_id: str
    dish_name: str
    restaurant_id: str
    restaurant_name: str
    unit_price: int
    quantity: int
    line_total: int
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]


class CartResponse(BaseModel):
    restaurant_id: str | None = None
    restaurant_name: str | None = None
    items: list[CartItemView]
    item_count: int
    subtotal: int
    delivery_fee: int
    taxes: int
    total: int
    eta_minutes: int | None = None


class PreviewOrderResponse(BaseModel):
    confirmation_id: str
    expires_at: str
    expires_in_seconds: int
    restaurant_id: str
    restaurant_name: str
    items: list[CartItemView]
    subtotal: int
    delivery_fee: int
    taxes: int
    total: int
    delivery_address: str
    eta_minutes: int
    requires_high_value_confirmation: bool
    high_value_threshold: int
    warning: str | None = None


class PlaceOrderRequest(BaseModel):
    confirmation_id: str
    confirm_high_value: bool = False


class OrderView(BaseModel):
    order_id: str
    status: str
    restaurant_id: str
    restaurant_name: str
    items: list[dict]
    subtotal: int
    delivery_fee: int
    taxes: int
    total: int
    delivery_address: str
    eta_minutes: int
    created_at: str
    updated_at: str
    timeline: list[str]
    can_cancel: bool


# ---------- Agent Chat ----------

class ChatMessageRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    session_id: str | None = None
