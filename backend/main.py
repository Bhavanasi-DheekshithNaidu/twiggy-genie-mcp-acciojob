"""Twiggy Genie FastAPI application.

Mounts:
  - /api/*            REST Commerce API, Auth, Profile, Eval Token, Agent SSE Chat
  - /api/eval/token   Required automated grading endpoint (creates fresh user + returns bearer token)
  - /mcp              Remote Streamable HTTP MCP server with per-user Bearer auth
"""

import asyncio
import json
import logging
import secrets
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, File, HTTPException, Query, Request, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy.orm import Session

from backend import services
from backend.agent import reset_conversation, stream_genie_turn
from backend.auth import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from backend.config import get_settings
from backend.db import SessionLocal, get_db, init_db
from backend.guardrails import GuardrailViolation
from backend.mcp_server import build_mcp_asgi_app, mcp
from backend.models import AuditLog, User
from backend.schemas import (
    AuthResponse,
    CartAddRequest,
    ChatMessageRequest,
    EvalTokenRequest,
    EvalTokenResponse,
    LoginRequest,
    PlaceOrderRequest,
    ProfileUpdateRequest,
    SignupRequest,
    UserProfileResponse,
    normalize_diet,
)
from backend.seed import seed_database


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("twiggy.api")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    seed_database()
    logger.info("Twiggy Genie API & MCP server initialized.")
    # Keep FastMCP session manager running when mounted under FastAPI
    async with mcp.session_manager.run():
        yield


app = FastAPI(
    title="Twiggy Genie API & MCP Server",
    version="1.0.0",
    description="Food ordering Commerce API, remote Streamable HTTP MCP server, and Genie AI agent.",
    lifespan=lifespan,
)

_raw_origins = [o.strip() for o in get_settings().cors_origins.split(",") if o.strip()]
_allow_wildcard = "*" in _raw_origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if _allow_wildcard else _raw_origins,
    allow_credentials=not _allow_wildcard,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    """Structured error boundary — logs details server-side, never leaks internals/secrets."""
    logger.exception("Unhandled error on %s %s: %s", request.method, request.url.path, exc)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"error": "INTERNAL_ERROR", "message": "An unexpected server error occurred."},
    )


def _user_profile(user: User) -> UserProfileResponse:
    return UserProfileResponse(
        id=user.id,
        email=user.email,
        name=user.name,
        address=user.address,
        city=user.city,
        lat=user.lat,
        lng=user.lng,
        diet=user.diet,
        allergens=list(user.allergens or []),
        default_budget=user.default_budget,
    )


def _handle_domain_error(exc: Exception) -> HTTPException:
    if isinstance(exc, GuardrailViolation):
        return HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": exc.code, "message": exc.message, "blocked_by_guardrail": True, "details": exc.details},
        )
    if isinstance(exc, services.ServiceError):
        return HTTPException(
            status_code=exc.status_code,
            detail={"error": exc.code, "message": exc.message},
        )
    return HTTPException(status_code=500, detail={"error": "INTERNAL_ERROR", "message": str(exc)})


# ---------- Health ----------

@app.get("/health")
def health():
    return {"status": "ok", "service": "twiggy-genie", "mcp_endpoint": "/mcp"}


@app.get("/")
def root():
    return {
        "name": "Twiggy Genie API & MCP Server",
        "docs": "/docs",
        "mcp_endpoint": "/mcp",
        "eval_token_endpoint": "POST /api/eval/token",
        "status": "running",
    }


# ---------- Auth & Profile (M1) ----------

@app.post("/api/auth/signup", response_model=AuthResponse, status_code=201)
def signup(payload: SignupRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=409, detail="Email is already registered.")
    lat, lng = services.resolve_city_coords(payload.city, payload.lat, payload.lng)
    user = User(
        id=f"user-{secrets.token_hex(6)}",
        email=email,
        name=payload.name.strip(),
        password_hash=hash_password(payload.password),
        address=payload.address.strip(),
        city=payload.city.strip(),
        lat=lat,
        lng=lng,
        diet=normalize_diet(payload.diet),
        allergens=[a.strip().lower() for a in payload.allergens if a and a.strip()],
        default_budget=payload.default_budget,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token(user.id, user.email)
    return AuthResponse(token=token, user=_user_profile(user))


@app.post("/api/auth/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.strip().lower()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    token = create_access_token(user.id, user.email)
    return AuthResponse(token=token, user=_user_profile(user))


@app.get("/api/profile", response_model=UserProfileResponse)
def get_profile(user: User = Depends(get_current_user)):
    return _user_profile(user)


@app.put("/api/profile", response_model=UserProfileResponse)
def update_profile(
    payload: ProfileUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.name is not None:
        user.name = payload.name.strip()
    if payload.address is not None:
        user.address = payload.address.strip()
    if payload.city is not None:
        user.city = payload.city.strip()
        lat, lng = services.resolve_city_coords(user.city, payload.lat, payload.lng)
        user.lat, user.lng = lat, lng
    elif payload.lat is not None and payload.lng is not None:
        user.lat, user.lng = float(payload.lat), float(payload.lng)
    if payload.diet is not None:
        user.diet = normalize_diet(payload.diet)
    if payload.allergens is not None:
        user.allergens = [a.strip().lower() for a in payload.allergens if a and a.strip()]
    if payload.default_budget is not None:
        user.default_budget = payload.default_budget
    db.commit()
    db.refresh(user)
    return _user_profile(user)


# ---------- Required Eval Token Contract ----------

@app.post("/api/eval/token", response_model=EvalTokenResponse)
def create_eval_token(payload: EvalTokenRequest, db: Session = Depends(get_db)):
    """Required grading contract: creates a fresh isolated user with the given profile."""
    uid = f"eval-{secrets.token_hex(6)}"
    city = payload.city.strip() or "Bengaluru"
    lat, lng = services.resolve_city_coords(city)
    diet = normalize_diet(payload.diet)
    allergens = [a.strip().lower() for a in payload.allergens if a and a.strip()]
    user = User(
        id=uid,
        email=f"{uid}@eval.twiggy.local",
        name=f"Eval User {uid[-4:]}",
        password_hash=hash_password(secrets.token_urlsafe(16)),
        address=payload.address or f"City Centre, {city}",
        city=city,
        lat=lat,
        lng=lng,
        diet=diet,
        allergens=allergens,
        default_budget=payload.budget if payload.budget > 0 else 500,
        is_eval_user=True,
    )
    db.add(user)
    db.commit()
    token = create_access_token(user.id, user.email)
    return EvalTokenResponse(
        token=token,
        user_id=user.id,
        profile={
            "diet": user.diet,
            "allergens": user.allergens,
            "city": user.city,
            "budget": user.default_budget,
        },
    )


# ---------- Commerce API (M2) ----------

@app.get("/api/restaurants")
def api_search_restaurants(
    query: str | None = None,
    city: str | None = None,
    cuisine: str | None = None,
    min_rating: float | None = Query(default=None, ge=0, le=5),
    max_eta_minutes: int | None = Query(default=None, ge=1, le=180),
    max_price: int | None = Query(default=None, ge=1),
    veg_only: bool = False,
    open_only: bool = True,
    limit: int = Query(default=20, ge=1, le=50),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = services.search_restaurants(
        db,
        user,
        query=query,
        city=city,
        cuisine=cuisine,
        min_rating=min_rating,
        max_eta_minutes=max_eta_minutes,
        max_price=max_price,
        veg_only=veg_only,
        open_only=open_only,
        limit=limit,
    )
    return {"count": len(rows), "restaurants": rows}


@app.get("/api/restaurants/{restaurant_id}/menu")
def api_get_menu(
    restaurant_id: str,
    veg_only: bool = False,
    jain_only: bool = False,
    max_price: int | None = None,
    min_spice: int | None = None,
    max_spice: int | None = None,
    exclude_allergens: bool = True,
    search: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return services.get_menu(
            db,
            user,
            restaurant_id=restaurant_id,
            veg_only=veg_only,
            jain_only=jain_only,
            max_price=max_price,
            min_spice=min_spice,
            max_spice=max_spice,
            exclude_allergens=exclude_allergens,
            search=search,
        )
    except Exception as exc:
        raise _handle_domain_error(exc) from exc


@app.get("/api/cart")
def api_view_cart(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return services.view_cart(db, user)


@app.post("/api/cart/items")
def api_add_to_cart(
    payload: CartAddRequest,
    replace_other_restaurant: bool = False,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return services.add_to_cart(
            db,
            user,
            dish_id=payload.dish_id,
            quantity=payload.quantity,
            replace_other_restaurant=replace_other_restaurant,
        )
    except Exception as exc:
        raise _handle_domain_error(exc) from exc


@app.put("/api/cart/items/{dish_id}")
def api_update_cart_quantity(
    dish_id: str,
    payload: dict,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        qty = max(0, min(20, int(payload.get("quantity", 0))))
        return services.update_cart_quantity(db, user, dish_id=dish_id, quantity=qty)
    except Exception as exc:
        raise _handle_domain_error(exc) from exc


@app.delete("/api/cart")
def api_clear_cart(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return services.clear_cart(db, user)


@app.post("/api/orders/preview")
def api_preview_order(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    try:
        return services.preview_order(db, user)
    except Exception as exc:
        raise _handle_domain_error(exc) from exc


@app.post("/api/orders")
def api_place_order(
    payload: PlaceOrderRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return services.place_order(
            db,
            user,
            confirmation_id=payload.confirmation_id,
            confirm_high_value=payload.confirm_high_value,
        )
    except Exception as exc:
        raise _handle_domain_error(exc) from exc


@app.get("/api/orders")
def api_list_orders(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {"orders": services.list_orders(db, user)}


@app.get("/api/orders/usuals")
def api_usuals(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {"usuals": services.get_user_usuals(db, user)}


@app.get("/api/orders/{order_id}")
def api_track_order(order_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    try:
        return services.track_order(db, user, order_id=order_id)
    except Exception as exc:
        raise _handle_domain_error(exc) from exc


@app.post("/api/orders/{order_id}/advance")
def api_advance_order(order_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    try:
        return services.advance_order_status_manual(db, user, order_id=order_id)
    except Exception as exc:
        raise _handle_domain_error(exc) from exc


@app.post("/api/orders/{order_id}/cancel")
def api_cancel_order(order_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    try:
        return services.cancel_order(db, user, order_id=order_id)
    except Exception as exc:
        raise _handle_domain_error(exc) from exc


@app.get("/api/orders/{order_id}/stream")
async def api_stream_order(order_id: str, user: User = Depends(get_current_user)):
    """G3: Push live order status updates via Server-Sent Events (SSE)."""

    async def _event_gen():
        last_status = None
        for _ in range(30):
            db = SessionLocal()
            try:
                data = services.track_order(db, user, order_id=order_id)
            except Exception as exc:
                yield f"data: {json.dumps({'error': str(exc)})}\n\n"
                return
            finally:
                db.close()

            if data["status"] != last_status:
                last_status = data["status"]
                yield f"data: {json.dumps(data)}\n\n"
            if data["status"] in {"DELIVERED", "CANCELLED"}:
                return
            await asyncio.sleep(5)

    return StreamingResponse(_event_gen(), media_type="text/event-stream")


@app.get("/api/audit")
def api_audit_logs(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    logs = (
        db.query(AuditLog)
        .filter(AuditLog.user_id == user.id)
        .order_by(AuditLog.created_at.desc())
        .limit(25)
        .all()
    )
    return {
        "logs": [
            {
                "id": l.id,
                "event_type": l.event_type,
                "details": l.details,
                "created_at": l.created_at.isoformat() if l.created_at else "",
            }
            for l in logs
        ]
    }


# ---------- Genie Agent SSE Chat (M4, G1) ----------

@app.post("/api/agent/chat")
def api_agent_chat(
    payload: ChatMessageRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session_id = payload.session_id or "default"

    def _sse():
        for event in stream_genie_turn(db, user, message=payload.message, session_id=session_id):
            yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

    return StreamingResponse(_sse(), media_type="text/event-stream")


@app.post("/api/agent/reset")
def api_agent_reset(
    session_id: str = "default",
    user: User = Depends(get_current_user),
):
    reset_conversation(user.id, session_id=session_id)
    return {"status": "reset", "session_id": session_id}


# ---------- Bonus: Voice Ordering Transcription (Groq Whisper Free Tier) ----------

@app.post("/api/voice/transcribe")
async def api_voice_transcribe(
    audio: UploadFile = File(...),
    user: User = Depends(get_current_user),
):
    """Transcribe browser-recorded audio using Groq's free whisper-large-v3-turbo model."""
    from backend.config import get_settings

    settings = get_settings()
    if not settings.groq_api_key:
        raise HTTPException(
            status_code=503,
            detail="Voice transcription requires GROQ_API_KEY configured on the server.",
        )
    content = await audio.read()
    if not content:
        raise HTTPException(status_code=400, detail="Empty audio upload.")
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Audio file too large (max 10 MB).")

    try:
        from groq import Groq

        client = Groq(api_key=settings.groq_api_key)
        transcript = client.audio.transcriptions.create(
            file=(audio.filename or "voice.wav", content),
            model="whisper-large-v3-turbo",
            prompt="Indian food ordering in English or Hinglish: biryani, paneer, masala dosa, jain, veg, spicy, rupees, peanut allergy.",
            response_format="text",
        )
        text = (transcript if isinstance(transcript, str) else getattr(transcript, "text", "")).strip()
        return {"text": text, "model": "groq/whisper-large-v3-turbo"}
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Transcription failed: {exc}") from exc


# ---------- Mount Authenticated Remote MCP Server at /mcp ----------
mcp_http_app = build_mcp_asgi_app()
app.mount("/mcp", mcp_http_app)
