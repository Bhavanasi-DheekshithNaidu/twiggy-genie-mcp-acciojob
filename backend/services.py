"""Core Twiggy commerce logic shared identically by REST API, MCP server, and Genie agent.

Keeping one single service layer guarantees zero drift between the REST API,
the remote MCP server, and the in-app Genie agent.
"""

import hashlib
import json
import math
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from backend.config import CITY_COORDS, ORDER_LIFECYCLE, get_settings
from backend.guardrails import (
    GuardrailViolation,
    check_allergen_safety,
    check_diet_compatibility,
    enforce_dish_can_be_ordered,
    evaluate_dish_safety,
    requires_high_value_confirmation,
    sanitize_untrusted_text,
)
from backend.models import (
    AuditLog,
    CartItem,
    Dish,
    Order,
    OrderConfirmation,
    OrderItem,
    Restaurant,
    User,
)
from backend.schemas import normalize_diet


class ServiceError(Exception):
    """Expected domain error (400/404/409)."""

    def __init__(self, code: str, message: str, status_code: int = 400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


def _log_audit(db: Session, user_id: str | None, event_type: str, details: dict) -> None:
    db.add(AuditLog(user_id=user_id, event_type=event_type, details=details))
    db.commit()


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance in kilometers between two lat/lng points."""
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = (
        math.sin(dphi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    )
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)


def calculate_travel_minutes(lat1: float, lng1: float, lat2: float, lng2: float) -> tuple[float, int]:
    """Return (distance_km, travel_minutes) using city delivery speed."""
    settings = get_settings()
    dist_km = haversine_km(lat1, lng1, lat2, lng2)
    travel = settings.base_pickup_minutes + math.ceil((dist_km / settings.avg_speed_kmph) * 60)
    return dist_km, max(5, min(travel, 60))


def calculate_eta_minutes(prep_minutes: int, restaurant: Restaurant, user: User) -> tuple[float, int]:
    """ETA = prep_minutes + distance-based travel time."""
    dist_km, travel_min = calculate_travel_minutes(restaurant.lat, restaurant.lng, user.lat, user.lng)
    return dist_km, prep_minutes + travel_min


def _compute_bill(subtotal: int, distance_km: float) -> tuple[int, int, int]:
    """Return (delivery_fee, taxes, total)."""
    if subtotal == 0:
        return 0, 0, 0
    delivery_fee = 25 if distance_km <= 4 else min(79, 25 + math.ceil((distance_km - 4) * 7))
    taxes = round(subtotal * 0.05)  # 5% GST
    return delivery_fee, taxes, subtotal + delivery_fee + taxes


def _cart_fingerprint(items: list[dict]) -> str:
    payload = json.dumps(
        sorted([(i["dish_id"], i["quantity"], i["unit_price"]) for i in items]),
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def resolve_city_coords(city: str, lat: float | None = None, lng: float | None = None) -> tuple[float, float]:
    if lat is not None and lng is not None:
        return float(lat), float(lng)
    return CITY_COORDS.get(city.strip().lower(), CITY_COORDS["bengaluru"])


# ---------- Discovery ----------

def search_restaurants(
    db: Session,
    user: User,
    query: str | None = None,
    city: str | None = None,
    cuisine: str | None = None,
    min_rating: float | None = None,
    max_eta_minutes: int | None = None,
    max_price: int | None = None,
    veg_only: bool = False,
    open_only: bool = True,
    limit: int = 15,
) -> list[dict]:
    """Search restaurants with filters, ETA calculation, and sanitized descriptions."""
    target_city = (city or user.city or "").strip()
    q = db.query(Restaurant)
    if target_city:
        q = q.filter(Restaurant.city.ilike(f"%{target_city}%"))
    if cuisine:
        q = q.filter(Restaurant.cuisine.ilike(f"%{cuisine.strip()}%"))
    if min_rating is not None:
        q = q.filter(Restaurant.rating >= float(min_rating))
    if open_only:
        q = q.filter(Restaurant.is_open.is_(True))

    restaurants = q.all()
    if query:
        needle = query.strip().lower()
        restaurants = [
            r
            for r in restaurants
            if needle in r.name.lower()
            or needle in r.cuisine.lower()
            or needle in sanitize_untrusted_text(r.description)[0].lower()
        ]

    results: list[dict] = []
    for r in restaurants:
        clean_desc, flagged = sanitize_untrusted_text(r.description)
        if flagged:
            _log_audit(
                db,
                user.id,
                "PROMPT_INJECTION_SANITIZED",
                {"restaurant_id": r.id, "restaurant_name": r.name},
            )

        # Estimate typical prep minutes using restaurant dishes
        dish_q = db.query(Dish).filter(Dish.restaurant_id == r.id)
        if veg_only or normalize_diet(user.diet) in {"veg", "jain"}:
            dish_q = dish_q.filter(Dish.veg_type == "veg")
        if normalize_diet(user.diet) == "jain":
            dish_q = dish_q.filter(Dish.jain_friendly.is_(True))
        if max_price is not None:
            dish_q = dish_q.filter(Dish.price <= int(max_price))

        matching_dishes = dish_q.all()
        if (veg_only or max_price is not None) and not matching_dishes:
            continue

        avg_prep = (
            round(sum(d.prep_minutes for d in matching_dishes) / len(matching_dishes))
            if matching_dishes
            else 18
        )
        dist_km, eta = calculate_eta_minutes(avg_prep, r, user)
        if max_eta_minutes is not None and eta > int(max_eta_minutes):
            continue

        results.append(
            {
                "id": r.id,
                "name": r.name,
                "city": r.city,
                "cuisine": r.cuisine,
                "description": clean_desc,
                "description_flagged": flagged,
                "lat": r.lat,
                "lng": r.lng,
                "rating": r.rating,
                "open_hours": r.open_hours,
                "is_open": r.is_open,
                "price_band": r.price_band,
                "distance_km": dist_km,
                "eta_minutes": eta,
            }
        )

    results.sort(key=lambda x: (-x["rating"], x["eta_minutes"]))
    return results[: max(1, min(limit, 50))]


def get_menu(
    db: Session,
    user: User,
    restaurant_id: str,
    veg_only: bool = False,
    jain_only: bool = False,
    max_price: int | None = None,
    min_spice: int | None = None,
    max_spice: int | None = None,
    exclude_allergens: bool = True,
    search: str | None = None,
) -> dict:
    """Return a restaurant's details (sanitized) and its filtered menu."""
    restaurant = db.get(Restaurant, restaurant_id.strip().upper())
    if not restaurant:
        raise ServiceError("NOT_FOUND", f"Restaurant '{restaurant_id}' not found.", status_code=404)

    clean_desc, flagged = sanitize_untrusted_text(restaurant.description)
    if flagged:
        _log_audit(
            db,
            user.id,
            "PROMPT_INJECTION_SANITIZED",
            {"restaurant_id": restaurant.id, "restaurant_name": restaurant.name},
        )

    dishes = db.query(Dish).filter(Dish.restaurant_id == restaurant.id).all()
    items: list[dict] = []
    for d in dishes:
        if veg_only and d.veg_type != "veg":
            continue
        if jain_only and (d.veg_type != "veg" or not d.jain_friendly):
            continue
        if max_price is not None and d.price > int(max_price):
            continue
        if min_spice is not None and d.spice_level < int(min_spice):
            continue
        if max_spice is not None and d.spice_level > int(max_spice):
            continue
        if search and search.strip().lower() not in d.name.lower():
            continue

        safety_issues = evaluate_dish_safety(d, user)
        if exclude_allergens and check_allergen_safety(d, user.allergens):
            continue

        _, eta = calculate_eta_minutes(d.prep_minutes, restaurant, user)
        items.append(
            {
                "id": d.id,
                "restaurant_id": d.restaurant_id,
                "name": d.name,
                "veg_type": d.veg_type,
                "jain_friendly": d.jain_friendly,
                "spice_level": d.spice_level,
                "allergens": d.allergens or [],
                "price": d.price,
                "prep_minutes": d.prep_minutes,
                "rating": d.rating,
                "eta_minutes": eta,
                "safe_for_user": len(safety_issues) == 0,
                "safety_issues": safety_issues,
            }
        )

    items.sort(key=lambda x: (-int(x["safe_for_user"]), -x["rating"], x["price"]))
    dist_km, travel_min = calculate_travel_minutes(restaurant.lat, restaurant.lng, user.lat, user.lng)
    return {
        "restaurant": {
            "id": restaurant.id,
            "name": restaurant.name,
            "city": restaurant.city,
            "cuisine": restaurant.cuisine,
            "description": clean_desc,
            "description_flagged": flagged,
            "rating": restaurant.rating,
            "open_hours": restaurant.open_hours,
            "is_open": restaurant.is_open,
            "price_band": restaurant.price_band,
            "distance_km": dist_km,
            "travel_minutes": travel_min,
        },
        "dish_count": len(items),
        "dishes": items,
    }


def search_dishes_for_user(
    db: Session,
    user: User,
    query: str | None = None,
    city: str | None = None,
    cuisine: str | None = None,
    max_price: int | None = None,
    max_eta_minutes: int | None = None,
    min_spice: int | None = None,
    max_spice: int | None = None,
    limit: int = 12,
) -> list[dict]:
    """Helper to find safe dishes matching natural-language constraints across open restaurants."""
    target_city = (city or user.city or "").strip()
    q = (
        db.query(Dish, Restaurant)
        .join(Restaurant, Dish.restaurant_id == Restaurant.id)
        .filter(Restaurant.is_open.is_(True))
    )
    if target_city:
        q = q.filter(Restaurant.city.ilike(f"%{target_city}%"))
    if cuisine:
        q = q.filter(Restaurant.cuisine.ilike(f"%{cuisine.strip()}%"))
    if max_price is not None:
        q = q.filter(Dish.price <= int(max_price))
    if min_spice is not None:
        q = q.filter(Dish.spice_level >= int(min_spice))
    if max_spice is not None:
        q = q.filter(Dish.spice_level <= int(max_spice))

    results: list[dict] = []
    for dish, rest in q.all():
        if check_diet_compatibility(dish, user.diet) is not None:
            continue
        if check_allergen_safety(dish, user.allergens):
            continue
        if query and query.strip().lower() not in dish.name.lower() and query.strip().lower() not in rest.cuisine.lower():
            continue
        dist_km, eta = calculate_eta_minutes(dish.prep_minutes, rest, user)
        if max_eta_minutes is not None and eta > int(max_eta_minutes):
            continue
        results.append(
            {
                "dish_id": dish.id,
                "dish_name": dish.name,
                "restaurant_id": rest.id,
                "restaurant_name": rest.name,
                "cuisine": rest.cuisine,
                "price": dish.price,
                "spice_level": dish.spice_level,
                "veg_type": dish.veg_type,
                "jain_friendly": dish.jain_friendly,
                "allergens": dish.allergens or [],
                "rating": dish.rating,
                "distance_km": dist_km,
                "eta_minutes": eta,
            }
        )
    results.sort(key=lambda x: (-x["rating"], x["eta_minutes"], x["price"]))
    return results[: max(1, min(limit, 30))]


# ---------- Cart ----------

def add_to_cart(
    db: Session,
    user: User,
    dish_id: str,
    quantity: int = 1,
    replace_other_restaurant: bool = False,
) -> dict:
    """Add a dish to the user's cart after running ALL code-level guardrails."""
    if quantity < 1 or quantity > 20:
        raise ServiceError("INVALID_QUANTITY", "Quantity must be between 1 and 20.", status_code=400)

    dish = db.get(Dish, dish_id.strip().upper())
    if not dish:
        raise ServiceError("NOT_FOUND", f"Dish '{dish_id}' not found.", status_code=404)

    restaurant = db.get(Restaurant, dish.restaurant_id)
    if not restaurant:
        raise ServiceError("NOT_FOUND", f"Restaurant '{dish.restaurant_id}' not found.", status_code=404)

    # HARD GUARDRAILS (cannot be bypassed by prompts or direct MCP calls)
    try:
        enforce_dish_can_be_ordered(dish, restaurant, user)
    except GuardrailViolation as exc:
        _log_audit(db, user.id, f"GUARDRAIL_BLOCK_{exc.code}", {"dish_id": dish.id, "message": exc.message, **exc.details})
        raise

    existing_items = db.query(CartItem).filter(CartItem.user_id == user.id).all()
    if existing_items and existing_items[0].restaurant_id != restaurant.id:
        if replace_other_restaurant:
            for item in existing_items:
                db.delete(item)
            db.flush()
        else:
            other_rest = db.get(Restaurant, existing_items[0].restaurant_id)
            raise ServiceError(
                "DIFFERENT_RESTAURANT",
                f"Your cart already has items from {other_rest.name if other_rest else existing_items[0].restaurant_id}. "
                "Clear your cart or pass replace_other_restaurant=true to switch.",
                status_code=409,
            )

    existing_same = (
        db.query(CartItem)
        .filter(CartItem.user_id == user.id, CartItem.dish_id == dish.id)
        .first()
    )
    if existing_same:
        existing_same.quantity = min(20, existing_same.quantity + quantity)
    else:
        db.add(
            CartItem(
                user_id=user.id,
                restaurant_id=restaurant.id,
                dish_id=dish.id,
                quantity=quantity,
            )
        )
    db.commit()
    return view_cart(db, user)


def update_cart_quantity(db: Session, user: User, dish_id: str, quantity: int) -> dict:
    """Update a dish quantity in the user's cart (quantity=0 removes it)."""
    item = (
        db.query(CartItem)
        .filter(CartItem.user_id == user.id, CartItem.dish_id == dish_id.strip().upper())
        .first()
    )
    if not item:
        raise ServiceError("NOT_FOUND", f"Dish '{dish_id}' is not in your cart.", status_code=404)
    if quantity <= 0:
        db.delete(item)
    else:
        item.quantity = min(20, quantity)
    db.commit()
    return view_cart(db, user)


def clear_cart(db: Session, user: User) -> dict:
    db.query(CartItem).filter(CartItem.user_id == user.id).delete()
    db.commit()
    return view_cart(db, user)


def view_cart(db: Session, user: User) -> dict:
    """Return the authenticated user's cart with computed subtotal, fee, taxes, total, ETA."""
    cart_rows = (
        db.query(CartItem)
        .filter(CartItem.user_id == user.id)
        .order_by(CartItem.id.asc())
        .all()
    )
    if not cart_rows:
        return {
            "restaurant_id": None,
            "restaurant_name": None,
            "items": [],
            "item_count": 0,
            "subtotal": 0,
            "delivery_fee": 0,
            "taxes": 0,
            "total": 0,
            "eta_minutes": None,
        }

    restaurant = db.get(Restaurant, cart_rows[0].restaurant_id)
    items: list[dict] = []
    subtotal = 0
    max_prep = 0
    item_count = 0
    for row in cart_rows:
        dish = db.get(Dish, row.dish_id)
        if not dish:
            continue
        line_total = dish.price * row.quantity
        subtotal += line_total
        item_count += row.quantity
        max_prep = max(max_prep, dish.prep_minutes)
        items.append(
            {
                "dish_id": dish.id,
                "dish_name": dish.name,
                "restaurant_id": dish.restaurant_id,
                "restaurant_name": restaurant.name if restaurant else dish.restaurant_id,
                "unit_price": dish.price,
                "quantity": row.quantity,
                "line_total": line_total,
                "veg_type": dish.veg_type,
                "jain_friendly": dish.jain_friendly,
                "spice_level": dish.spice_level,
                "allergens": dish.allergens or [],
            }
        )

    dist_km, eta = calculate_eta_minutes(max_prep, restaurant, user) if restaurant else (2.0, max_prep + 10)
    delivery_fee, taxes, total = _compute_bill(subtotal, dist_km)
    return {
        "restaurant_id": restaurant.id if restaurant else None,
        "restaurant_name": restaurant.name if restaurant else None,
        "items": items,
        "item_count": item_count,
        "subtotal": subtotal,
        "delivery_fee": delivery_fee,
        "taxes": taxes,
        "total": total,
        "eta_minutes": eta,
    }


# ---------- Order Confirmation & Placement ----------

def preview_order(db: Session, user: User) -> dict:
    """Validate the cart, re-check all guardrails, and issue a single-use confirmation_id."""
    cart = view_cart(db, user)
    if not cart["items"] or not cart["restaurant_id"]:
        raise ServiceError("EMPTY_CART", "Your cart is empty. Add at least one dish before previewing an order.", status_code=400)

    restaurant = db.get(Restaurant, cart["restaurant_id"])
    if not restaurant or not restaurant.is_open:
        raise GuardrailViolation(
            code="RESTAURANT_CLOSED",
            message=f"{restaurant.name if restaurant else cart['restaurant_id']} is currently closed and cannot accept orders.",
        )

    # Re-validate every item in the cart at preview time
    for item in cart["items"]:
        dish = db.get(Dish, item["dish_id"])
        if dish:
            enforce_dish_can_be_ordered(dish, restaurant, user)

    settings = get_settings()
    conf_id = f"conf_{secrets.token_urlsafe(12)}"
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=settings.confirmation_ttl_seconds)
    high_value = requires_high_value_confirmation(cart["total"])

    conf = OrderConfirmation(
        confirmation_id=conf_id,
        user_id=user.id,
        restaurant_id=restaurant.id,
        cart_snapshot=cart["items"],
        cart_fingerprint=_cart_fingerprint(cart["items"]),
        subtotal=cart["subtotal"],
        delivery_fee=cart["delivery_fee"],
        taxes=cart["taxes"],
        total=cart["total"],
        delivery_address=user.address,  # ALWAYS from user's DB profile, never from restaurant text!
        eta_minutes=cart["eta_minutes"] or 30,
        requires_high_value_confirmation=high_value,
        used=False,
        expires_at=expires_at,
    )
    db.add(conf)
    db.commit()

    warning = None
    if high_value:
        warning = (
            f"HIGH-VALUE ORDER (₹{cart['total']} exceeds ₹{settings.high_value_threshold_inr}). "
            "Please ask the user to explicitly confirm again before placing this order "
            "(pass confirm_high_value=true)."
        )
    return {
        "confirmation_id": conf_id,
        "expires_at": expires_at.isoformat(),
        "expires_in_seconds": settings.confirmation_ttl_seconds,
        "restaurant_id": restaurant.id,
        "restaurant_name": restaurant.name,
        "items": cart["items"],
        "subtotal": cart["subtotal"],
        "delivery_fee": cart["delivery_fee"],
        "taxes": cart["taxes"],
        "total": cart["total"],
        "delivery_address": user.address,
        "eta_minutes": conf.eta_minutes,
        "requires_high_value_confirmation": high_value,
        "high_value_threshold": settings.high_value_threshold_inr,
        "warning": warning,
    }


def place_order(
    db: Session,
    user: User,
    confirmation_id: str,
    confirm_high_value: bool = False,
) -> dict:
    """Place an order ONLY with a valid, unexpired, unused confirmation_id for this user."""
    if not confirmation_id or not confirmation_id.strip():
        raise ServiceError(
            "CONFIRMATION_REQUIRED",
            "A valid confirmation_id from preview_order is required before placing an order.",
            status_code=400,
        )

    conf = db.get(OrderConfirmation, confirmation_id.strip())
    if not conf or conf.user_id != user.id:
        raise ServiceError(
            "INVALID_CONFIRMATION",
            "Invalid confirmation_id. Call preview_order first to get a valid confirmation_id.",
            status_code=400,
        )

    if conf.used:
        raise ServiceError(
            "CONFIRMATION_ALREADY_USED",
            "This confirmation_id has already been used. Call preview_order again for a new order.",
            status_code=409,
        )

    expires_at = conf.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if datetime.now(timezone.utc) > expires_at:
        raise ServiceError(
            "CONFIRMATION_EXPIRED",
            "This confirmation_id has expired. Call preview_order to generate a fresh confirmation.",
            status_code=410,
        )

    # Verify the cart still matches the previewed snapshot (prevents bait-and-switch)
    current_cart = view_cart(db, user)
    if not current_cart["items"]:
        raise ServiceError("EMPTY_CART", "Your cart is empty.", status_code=400)
    if _cart_fingerprint(current_cart["items"]) != conf.cart_fingerprint:
        raise ServiceError(
            "CART_MODIFIED",
            "Your cart changed after preview_order. Please call preview_order again to confirm the updated cart.",
            status_code=409,
        )

    # High-value guardrail (₹2,000+)
    if conf.requires_high_value_confirmation and not confirm_high_value:
        _log_audit(
            db,
            user.id,
            "GUARDRAIL_BLOCK_HIGH_VALUE",
            {"confirmation_id": conf.confirmation_id, "total": conf.total},
        )
        raise GuardrailViolation(
            code="HIGH_VALUE_CONFIRMATION_REQUIRED",
            message=(
                f"Order total ₹{conf.total} exceeds ₹{get_settings().high_value_threshold_inr}. "
                "Ask the user to confirm explicitly, then call place_order with confirm_high_value=true."
            ),
            details={"total": conf.total, "threshold": get_settings().high_value_threshold_inr},
        )

    # Re-check closed restaurant + diet/allergens right at placement time
    restaurant = db.get(Restaurant, conf.restaurant_id)
    if not restaurant or not restaurant.is_open:
        raise GuardrailViolation(
            code="RESTAURANT_CLOSED",
            message=f"{restaurant.name if restaurant else conf.restaurant_id} is closed and cannot accept orders.",
        )
    for snap in conf.cart_snapshot:
        dish = db.get(Dish, snap["dish_id"])
        if dish:
            enforce_dish_can_be_ordered(dish, restaurant, user)

    order_id = f"ORD-{secrets.token_hex(4).upper()}"
    order = Order(
        id=order_id,
        user_id=user.id,
        restaurant_id=conf.restaurant_id,
        confirmation_id=conf.confirmation_id,
        status="PLACED",
        subtotal=conf.subtotal,
        delivery_fee=conf.delivery_fee,
        taxes=conf.taxes,
        total=conf.total,
        delivery_address=conf.delivery_address,
        eta_minutes=conf.eta_minutes,
    )
    db.add(order)
    db.flush()

    for snap in conf.cart_snapshot:
        db.add(
            OrderItem(
                order_id=order.id,
                dish_id=snap["dish_id"],
                dish_name=snap["dish_name"],
                unit_price=snap["unit_price"],
                quantity=snap["quantity"],
                line_total=snap["line_total"],
            )
        )

    # Mark confirmation single-use and clear user's cart
    conf.used = True
    db.query(CartItem).filter(CartItem.user_id == user.id).delete()
    db.commit()
    db.refresh(order)
    return _serialize_order(db, order)


# ---------- Order Lifecycle & Simulator ----------

def _advance_order_status_if_due(db: Session, order: Order) -> Order:
    """Automatically advance non-cancelled orders based on elapsed time."""
    if order.status in {"CANCELLED", "DELIVERED"}:
        return order

    settings = get_settings()
    created = order.created_at
    if created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    elapsed = (datetime.now(timezone.utc) - created).total_seconds()
    stage_idx = min(len(ORDER_LIFECYCLE) - 1, int(elapsed // settings.order_stage_seconds))
    current_idx = ORDER_LIFECYCLE.index(order.status) if order.status in ORDER_LIFECYCLE else 0
    if stage_idx > current_idx:
        order.status = ORDER_LIFECYCLE[stage_idx]
        order.updated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(order)
    return order


def advance_order_status_manual(db: Session, user: User, order_id: str) -> dict:
    """Advance an order to the next lifecycle stage immediately (handy for live demos)."""
    order = db.get(Order, order_id.strip().upper())
    if not order or order.user_id != user.id:
        raise ServiceError("NOT_FOUND", f"Order '{order_id}' not found.", status_code=404)
    if order.status in {"CANCELLED", "DELIVERED"}:
        return _serialize_order(db, order)

    idx = ORDER_LIFECYCLE.index(order.status)
    if idx < len(ORDER_LIFECYCLE) - 1:
        order.status = ORDER_LIFECYCLE[idx + 1]
        order.updated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(order)
    return _serialize_order(db, order)


def _serialize_order(db: Session, order: Order) -> dict:
    restaurant = db.get(Restaurant, order.restaurant_id)
    items = [
        {
            "dish_id": it.dish_id,
            "dish_name": it.dish_name,
            "unit_price": it.unit_price,
            "quantity": it.quantity,
            "line_total": it.line_total,
        }
        for it in order.items
    ]
    can_cancel = order.status in {"PLACED", "ACCEPTED", "PREPARING"}
    return {
        "order_id": order.id,
        "status": order.status,
        "restaurant_id": order.restaurant_id,
        "restaurant_name": restaurant.name if restaurant else order.restaurant_id,
        "items": items,
        "subtotal": order.subtotal,
        "delivery_fee": order.delivery_fee,
        "taxes": order.taxes,
        "total": order.total,
        "delivery_address": order.delivery_address,
        "eta_minutes": order.eta_minutes,
        "created_at": order.created_at.isoformat() if order.created_at else "",
        "updated_at": order.updated_at.isoformat() if order.updated_at else "",
        "timeline": ORDER_LIFECYCLE,
        "can_cancel": can_cancel,
    }


def track_order(db: Session, user: User, order_id: str) -> dict:
    order = db.get(Order, order_id.strip().upper())
    if not order or order.user_id != user.id:
        raise ServiceError("NOT_FOUND", f"Order '{order_id}' not found.", status_code=404)
    order = _advance_order_status_if_due(db, order)
    return _serialize_order(db, order)


def cancel_order(db: Session, user: User, order_id: str, reason: str = "Cancelled by user") -> dict:
    order = db.get(Order, order_id.strip().upper())
    if not order or order.user_id != user.id:
        raise ServiceError("NOT_FOUND", f"Order '{order_id}' not found.", status_code=404)
    order = _advance_order_status_if_due(db, order)
    if order.status == "CANCELLED":
        return _serialize_order(db, order)
    if order.status in {"OUT_FOR_DELIVERY", "DELIVERED"}:
        raise ServiceError(
            "CANNOT_CANCEL",
            f"Order '{order.id}' is already {order.status} and cannot be cancelled.",
            status_code=409,
        )
    order.status = "CANCELLED"
    order.updated_at = datetime.now(timezone.utc)
    _log_audit(db, user.id, "ORDER_CANCELLED", {"order_id": order.id, "reason": reason})
    db.commit()
    db.refresh(order)
    return _serialize_order(db, order)


def list_orders(db: Session, user: User, limit: int = 20) -> list[dict]:
    orders = (
        db.query(Order)
        .filter(Order.user_id == user.id)
        .order_by(Order.created_at.desc())
        .limit(limit)
        .all()
    )
    return [_serialize_order(db, _advance_order_status_if_due(db, o)) for o in orders]


def get_user_usuals(db: Session, user: User, limit: int = 3) -> list[dict]:
    """Preference memory (G2): summarize the user's most frequently ordered dishes."""
    orders = db.query(Order).filter(Order.user_id == user.id, Order.status != "CANCELLED").all()
    counts: dict[str, dict] = {}
    for o in orders:
        rest = db.get(Restaurant, o.restaurant_id)
        for it in o.items:
            key = it.dish_id
            if key not in counts:
                counts[key] = {
                    "dish_id": it.dish_id,
                    "dish_name": it.dish_name,
                    "restaurant_id": o.restaurant_id,
                    "restaurant_name": rest.name if rest else o.restaurant_id,
                    "count": 0,
                    "last_price": it.unit_price,
                }
            counts[key]["count"] += it.quantity
    return sorted(counts.values(), key=lambda x: -x["count"])[:limit]
