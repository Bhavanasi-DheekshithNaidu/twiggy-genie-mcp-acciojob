"""Twiggy Genie — Modern Food-Delivery Web App (Streamlit).

Preserves the existing FastAPI + /mcp + Neon Postgres contracts while providing:
  - Compact horizontal navigation (Explore, Genie, Orders, Safety, Profile)
  - Premium orange/coral hero landing page with AI food search & discovery cards
  - Conversational Genie chat with inline voice mic (Groq Whisper), TTS & tool traces
  - Live checkout cart with real +/- quantity controls & budget indicator
  - Polished order confirmation card & 5-stage visual delivery timeline
"""

import html
import json
import os
from datetime import datetime, timedelta, timezone

import httpx
import streamlit as st
import streamlit.components.v1 as components

API_BASE = os.getenv("API_BASE_URL", "http://localhost:8000").rstrip("/")

st.set_page_config(
    page_title="Twiggy Genie — AI Food Delivery",
    page_icon="🍛",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ---------- Design System (Warm Orange/Coral Brand + Adaptive Light/Dark Surfaces) ----------
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');
    html, body, [class*="css"] {
        font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
    }
    .block-container {
        padding-top: 3.8rem;
        padding-bottom: 5rem;
        max-width: 1340px;
    }
    [data-testid="stHeader"] {
        background: transparent;
    }

    /* Compact brand bar */
    .brand-bar {
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 10px;
        padding: 12px 18px;
        border-radius: 16px;
        background: rgba(148, 163, 184, 0.08);
        border: 1px solid rgba(148, 163, 184, 0.22);
        margin-bottom: 14px;
    }
    .brand-logo {
        font-size: 1.25rem;
        font-weight: 800;
        letter-spacing: -0.02em;
        background: linear-gradient(120deg, #FC8019, #E11D48);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
    }
    .brand-chip {
        display: inline-block;
        padding: 4px 11px;
        border-radius: 999px;
        font-size: 0.78rem;
        font-weight: 600;
        background: rgba(252, 128, 25, 0.14);
        border: 1px solid rgba(252, 128, 25, 0.30);
        margin-left: 6px;
    }

    /* Hero Banner */
    .hero-banner {
        background: linear-gradient(125deg, #FF6B00 0%, #FC8019 52%, #E11D48 100%);
        color: #ffffff;
        padding: 26px 30px;
        border-radius: 20px;
        margin-bottom: 18px;
        box-shadow: 0 14px 36px rgba(252, 128, 25, 0.26);
        border: 1px solid rgba(255,255,255,0.18);
    }
    .hero-title { font-size: 1.85rem; font-weight: 800; margin: 0; letter-spacing: -0.025em; line-height: 1.18; }
    .hero-sub { font-size: 0.96rem; opacity: 0.95; margin: 8px 0 0 0; }
    .hero-pill {
        display: inline-block;
        background: rgba(255,255,255,0.20);
        backdrop-filter: blur(8px);
        padding: 4px 12px;
        border-radius: 999px;
        font-size: 0.76rem;
        font-weight: 600;
        margin-top: 12px;
        margin-right: 6px;
        border: 1px solid rgba(255,255,255,0.22);
    }

    /* Primary & secondary buttons */
    .stButton > button[kind="primary"] {
        background: linear-gradient(120deg, #FC8019, #EA580C);
        border: none;
        border-radius: 12px;
        font-weight: 700;
        color: #ffffff;
        box-shadow: 0 6px 16px rgba(252, 128, 25, 0.26);
    }
    .stButton > button[kind="primary"]:hover { filter: brightness(1.06); transform: translateY(-1px); }
    .stButton > button { border-radius: 11px; font-weight: 600; }

    /* Cards */
    .panel-card {
        background: rgba(148, 163, 184, 0.08);
        border: 1px solid rgba(148, 163, 184, 0.24);
        border-radius: 16px;
        padding: 16px 18px;
        margin-bottom: 12px;
        box-shadow: 0 4px 16px rgba(0,0,0,0.05);
    }
    .rest-banner {
        border-radius: 14px;
        padding: 16px 18px;
        color: #ffffff;
        margin-bottom: 8px;
        display: flex;
        justify-content: space-between;
        align-items: center;
        box-shadow: 0 8px 20px rgba(0,0,0,0.12);
    }
    .dish-card {
        background: rgba(148, 163, 184, 0.07);
        border: 1px solid rgba(148, 163, 184, 0.20);
        border-radius: 12px;
        padding: 10px 14px;
        margin-bottom: 6px;
    }
    .confirm-card {
        background: rgba(22, 163, 74, 0.09);
        border: 1.5px solid rgba(22, 163, 74, 0.45);
        border-radius: 14px;
        padding: 14px 16px;
        margin: 10px 0;
    }

    /* Chat bubbles */
    [data-testid="stChatMessage"] {
        border-radius: 16px;
        padding: 12px 16px;
        margin-bottom: 8px;
        border: 1px solid rgba(148, 163, 184, 0.16);
    }

    /* Badges */
    .status-pill {
        display: inline-block;
        padding: 4px 12px;
        border-radius: 999px;
        font-size: 0.76rem;
        font-weight: 700;
        background: #dcfce7;
        color: #166534;
    }
    .rating-pill {
        display: inline-block;
        padding: 2px 8px;
        border-radius: 7px;
        font-size: 0.76rem;
        font-weight: 700;
        background: #16a34a;
        color: #ffffff;
    }
    .jain-pill {
        display: inline-block;
        padding: 1px 7px;
        border-radius: 6px;
        font-size: 0.72rem;
        font-weight: 700;
        background: #fef3c7;
        color: #92400e;
    }
    .eta-pill {
        display: inline-block;
        padding: 2px 9px;
        border-radius: 999px;
        font-size: 0.74rem;
        font-weight: 700;
        background: rgba(255,255,255,0.22);
        color: #ffffff;
    }

    /* 5-stage visual delivery timeline */
    .timeline-row {
        display: flex;
        justify-content: space-between;
        align-items: center;
        gap: 6px;
        margin: 12px 0 10px 0;
        flex-wrap: wrap;
    }
    .tl-step {
        flex: 1;
        min-width: 92px;
        text-align: center;
        padding: 7px 8px;
        border-radius: 10px;
        font-size: 0.74rem;
        font-weight: 700;
        border: 1px solid rgba(148, 163, 184, 0.25);
        background: rgba(148, 163, 184, 0.08);
        opacity: 0.65;
    }
    .tl-done {
        background: rgba(22, 163, 74, 0.16);
        border-color: rgba(22, 163, 74, 0.50);
        color: #15803d;
        opacity: 1;
    }
    .tl-active {
        background: linear-gradient(120deg, #FC8019, #EA580C);
        border-color: #EA580C;
        color: #ffffff;
        opacity: 1;
        box-shadow: 0 4px 12px rgba(252, 128, 25, 0.30);
    }

    /* Radio styled as compact horizontal pill navigation */
    div[role="radiogroup"] {
        display: flex;
        gap: 8px;
        flex-wrap: wrap;
        background: rgba(148, 163, 184, 0.09);
        padding: 6px;
        border-radius: 14px;
        border: 1px solid rgba(148, 163, 184, 0.20);
        margin-bottom: 14px;
    }
    div[role="radiogroup"] label {
        border-radius: 10px;
        padding: 6px 14px !important;
        margin: 0 !important;
        font-weight: 600 !important;
        cursor: pointer;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------- Safe Helpers & API Client ----------

def _esc(val) -> str:
    """Safely HTML-escape any dynamic value before rendering inside HTML templates."""
    return html.escape(str(val if val is not None else ""))


def _headers() -> dict:
    token = st.session_state.get("token")
    return {"Authorization": f"Bearer {token}"} if token else {}


def _api_get(path: str, params: dict | None = None):
    with httpx.Client(timeout=90.0) as client:
        return client.get(f"{API_BASE}{path}", headers=_headers(), params=params)


def _api_post(path: str, json_body: dict | None = None, params: dict | None = None):
    with httpx.Client(timeout=90.0) as client:
        return client.post(f"{API_BASE}{path}", headers=_headers(), json=json_body, params=params)


def _api_put(path: str, json_body: dict):
    with httpx.Client(timeout=90.0) as client:
        return client.put(f"{API_BASE}{path}", headers=_headers(), json=json_body)


def _api_delete(path: str):
    with httpx.Client(timeout=90.0) as client:
        return client.delete(f"{API_BASE}{path}", headers=_headers())


def _ist_greeting() -> tuple[str, str]:
    h = datetime.now(timezone(timedelta(hours=5, minutes=30))).hour
    if 5 <= h < 11:
        return "Good morning", "Fresh breakfast picks ready near you"
    if 11 <= h < 16:
        return "Good afternoon", "Fast lunch combos under your budget"
    if 16 <= h < 19:
        return "Good evening", "Hot snacks & chai-time cravings"
    if 19 <= h < 23:
        return "Good evening", "Hearty dinner kitchens open right now"
    return "Late-night hunger", "Fast open kitchens near you"


def _veg_badge(veg_type: str) -> str:
    vt = (veg_type or "").lower()
    return "🟩" if vt == "veg" else ("🟨" if vt == "egg" else "🟥")


def _spice_flames(level: int) -> str:
    return "🌶️" * max(1, min(5, int(level or 1)))


def _cuisine_theme(cuisine: str) -> tuple[str, str]:
    themes = {
        "South Indian": ("🥞", "linear-gradient(125deg, #059669, #0D9488)"),
        "North Indian": ("🍛", "linear-gradient(125deg, #EA580C, #D97706)"),
        "Biryani": ("🍚", "linear-gradient(125deg, #B45309, #DC2626)"),
        "Chinese": ("🍜", "linear-gradient(125deg, #DC2626, #9F1239)"),
        "Street Food": ("🥙", "linear-gradient(125deg, #F59E0B, #EA580C)"),
        "Healthy": ("🥗", "linear-gradient(125deg, #16A34A, #0284C7)"),
        "Desserts": ("🍰", "linear-gradient(125deg, #DB2777, #9333EA)"),
        "Seafood": ("🦐", "linear-gradient(125deg, #0284C7, #1D4ED8)"),
    }
    return themes.get(cuisine, ("🍽️", "linear-gradient(125deg, #475569, #1E293B)"))


def _render_order_timeline(current_status: str, stages: list[str]) -> str:
    if current_status == "CANCELLED":
        return (
            "<div class='tl-step' style='background:rgba(220,38,38,0.14);"
            "border-color:rgba(220,38,38,0.5);color:#b91c1c;opacity:1;'>✖ ORDER CANCELLED</div>"
        )
    idx = stages.index(current_status) if current_status in stages else 0
    labels = {
        "PLACED": "Placed",
        "ACCEPTED": "Accepted",
        "PREPARING": "Preparing",
        "OUT_FOR_DELIVERY": "On the way",
        "DELIVERED": "Delivered",
    }
    parts = ["<div class='timeline-row'>"]
    for i, stg in enumerate(stages):
        label = labels.get(stg, stg.replace("_", " ").title())
        if i < idx or current_status == "DELIVERED":
            cls, icon = "tl-step tl-done", "✓"
        elif i == idx:
            cls, icon = "tl-step tl-active", "●"
        else:
            cls, icon = "tl-step", "○"
        parts.append(f"<div class='{cls}'>{icon} {_esc(label)}</div>")
    parts.append("</div>")
    return "".join(parts)


def _speak_browser(text: str):
    clean = (text or "").replace("*", "").replace("`", "").replace("#", "")[:350]
    safe_json = json.dumps(clean)
    components.html(
        f"""<script>
        if ('speechSynthesis' in window) {{
            window.speechSynthesis.cancel();
            const u = new SpeechSynthesisUtterance({safe_json});
            u.lang = 'en-IN';
            u.rate = 1.03;
            window.speechSynthesis.speak(u);
        }}
        </script>""",
        height=0,
    )


def _transcribe_voice(audio_file) -> str | None:
    try:
        with httpx.Client(timeout=60.0) as client:
            files = {"audio": (audio_file.name or "voice.wav", audio_file.getvalue(), audio_file.type or "audio/wav")}
            resp = client.post(f"{API_BASE}/api/voice/transcribe", headers=_headers(), files=files)
            if resp.status_code == 200:
                return resp.json().get("text", "").strip()
            st.error(f"Voice error: {resp.text}")
    except Exception as exc:
        st.error(f"Could not transcribe audio: {exc}")
    return None


def _init_state():
    defaults = {
        "token": None,
        "user": None,
        "nav": "Explore",
        "messages": [],
        "cart": {"items": [], "item_count": 0, "subtotal": 0, "delivery_fee": 0, "taxes": 0, "total": 0},
        "preview": None,
        "pending_prompt": None,
        "speak_replies": False,
        "last_spoken_idx": -1,
        "loaded_menus": {},
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def _refresh_cart():
    if not st.session_state.token:
        return
    try:
        r = _api_get("/api/cart")
        if r.status_code == 200:
            st.session_state.cart = r.json()
    except Exception:
        pass


def _stream_chat(user_message: str):
    url = f"{API_BASE}/api/agent/chat"
    tool_calls = []
    full_reply = ""
    model_used = ""
    latency_ms = 0

    with httpx.Client(timeout=90.0) as client:
        with client.stream(
            "POST",
            url,
            headers=_headers(),
            json={"message": user_message, "session_id": "streamlit-main"},
        ) as resp:
            if resp.status_code != 200:
                return f"Error ({resp.status_code}): {resp.read().decode('utf-8', 'ignore')}", [], "", 0

            reply_placeholder = st.empty()
            trace_box = st.status("Genie is working...", expanded=False)

            for line in resp.iter_lines():
                if not line or not line.startswith("data: "):
                    continue
                payload = json.loads(line[6:])
                etype = payload.get("type")
                if etype == "meta":
                    model_used = payload.get("model", "")
                    trace_box.update(label=f"Using {model_used}...", state="running")
                elif etype == "tool_call":
                    trace_box.write(f"**Tool call:** `{payload['name']}({json.dumps(payload['args'])})`")
                elif etype == "tool_result":
                    tool_calls.append({"name": payload["name"], "result": payload["result"]})
                    res = payload["result"]
                    if isinstance(res, dict) and res.get("blocked_by_guardrail"):
                        trace_box.warning(f"Guardrail blocked `{payload['name']}`: {res.get('message')}")
                    else:
                        trace_box.write(f"**Completed:** `{payload['name']}`")
                elif etype == "token":
                    full_reply += payload.get("text", "")
                    reply_placeholder.markdown(full_reply)
                elif etype == "cart":
                    st.session_state.cart = payload.get("cart", st.session_state.cart)
                elif etype == "done":
                    full_reply = payload.get("reply", full_reply)
                    tool_calls = payload.get("tool_calls", tool_calls)
                    latency_ms = payload.get("latency_ms", 0)
                    model_used = payload.get("model", model_used)

            reply_placeholder.markdown(full_reply)
            trace_box.update(
                label=f"{len(tool_calls)} tool call(s) · {latency_ms} ms · {model_used}",
                state="complete",
                expanded=False,
            )
    return full_reply, tool_calls, model_used, latency_ms


def _render_cart_panel(budget: int, key_prefix: str = "cart"):
    """Modern checkout cart panel with real +/- controls, budget meter & confirmation card."""
    cart = st.session_state.cart
    st.markdown("### 🛒 Live Cart")

    if not cart.get("items"):
        st.markdown(
            "<div class='panel-card' style='text-align:center;padding:24px 16px;'>"
            "<div style='font-size:2rem;'>🍽️</div>"
            "<b>Your cart is empty</b><br/>"
            "<small style='opacity:0.78;'>Ask Genie or browse Explore to add safe dishes.</small>"
            "</div>",
            unsafe_allow_html=True,
        )
        if st.button("Explore Restaurants →", key=f"{key_prefix}_empty_go", use_container_width=True):
            st.session_state.nav = "Explore"
            st.rerun()
        return

    st.markdown(
        f"<div class='panel-card'><b>{_esc(cart['restaurant_name'])}</b> · "
        f"ETA ~<code>{_esc(cart.get('eta_minutes', '?'))} min</code></div>",
        unsafe_allow_html=True,
    )

    for item in cart["items"]:
        c_info, c_qty = st.columns([2.2, 1.3])
        with c_info:
            st.markdown(
                f"{_veg_badge(item['veg_type'])} **{_esc(item['dish_name'])}**  \n"
                f"<small>₹{item['unit_price']} × {item['quantity']} = **₹{item['line_total']}** · "
                f"{_spice_flames(item['spice_level'])}</small>",
                unsafe_allow_html=True,
            )
        with c_qty:
            q1, q2, q3 = st.columns([1, 1, 1])
            if q1.button("−", key=f"{key_prefix}_dec_{item['dish_id']}", use_container_width=True):
                r = _api_put(f"/api/cart/items/{item['dish_id']}", {"quantity": item["quantity"] - 1})
                if r.status_code == 200:
                    st.session_state.cart = r.json()
                    st.session_state.preview = None
                    st.rerun()
            q2.markdown(
                f"<div style='text-align:center;padding-top:6px;font-weight:700;'>{item['quantity']}</div>",
                unsafe_allow_html=True,
            )
            if q3.button("+", key=f"{key_prefix}_inc_{item['dish_id']}", use_container_width=True):
                r = _api_put(f"/api/cart/items/{item['dish_id']}", {"quantity": item["quantity"] + 1})
                if r.status_code == 200:
                    st.session_state.cart = r.json()
                    st.session_state.preview = None
                    st.rerun()

    st.divider()
    b1, b2 = st.columns(2)
    b1.write("Subtotal")
    b2.markdown(f"<div style='text-align:right;font-weight:600;'>₹{cart['subtotal']}</div>", unsafe_allow_html=True)
    b1.write("Delivery fee")
    b2.markdown(f"<div style='text-align:right;font-weight:600;'>₹{cart['delivery_fee']}</div>", unsafe_allow_html=True)
    b1.write("GST (5%)")
    b2.markdown(f"<div style='text-align:right;font-weight:600;'>₹{cart['taxes']}</div>", unsafe_allow_html=True)
    st.markdown(f"### Total: ₹{cart['total']}")

    # Live Budget Indicator
    total = int(cart["total"])
    if total > 2000:
        st.error(f"⚠️ Exceeds **₹2,000** high-value gate (₹{total}) — second confirmation required.")
    elif budget > 0:
        ratio = min(1.0, total / budget)
        st.progress(ratio, text=f"Budget: ₹{total} / ₹{budget}")
        if total > budget:
            st.warning(f"₹{total - budget} above your default ₹{budget} budget.")

    c1, c2 = st.columns(2)
    if c1.button("Review Order", key=f"{key_prefix}_preview", use_container_width=True, type="primary"):
        r = _api_post("/api/orders/preview")
        if r.status_code == 200:
            st.session_state.preview = r.json()
        else:
            st.error(r.text)
    if c2.button("Clear Cart", key=f"{key_prefix}_clear", use_container_width=True):
        _api_delete("/api/cart")
        st.session_state.preview = None
        _refresh_cart()
        st.rerun()

    if st.session_state.preview:
        prev = st.session_state.preview
        st.markdown(
            f"<div class='confirm-card'>"
            f"<b>✅ Order Preview Ready</b><br/>"
            f"<small>Confirmation ID: <code>{_esc(prev['confirmation_id'])}</code></small><br/>"
            f"Deliver to: <b>{_esc(prev['delivery_address'])}</b><br/>"
            f"Total: <b>₹{_esc(prev['total'])}</b> · ETA <b>{_esc(prev['eta_minutes'])} min</b>"
            f"</div>",
            unsafe_allow_html=True,
        )
        confirm_hv = False
        if prev.get("requires_high_value_confirmation"):
            st.warning(prev.get("warning"))
            confirm_hv = st.checkbox("I explicitly confirm this order exceeds ₹2,000", key=f"{key_prefix}_hv")
        if st.button("Confirm & Place Order", key=f"{key_prefix}_place", use_container_width=True, type="primary"):
            pr = _api_post(
                "/api/orders",
                {"confirmation_id": prev["confirmation_id"], "confirm_high_value": confirm_hv},
            )
            if pr.status_code == 200:
                placed = pr.json()
                st.success(f"🎉 Order **{placed['order_id']}** placed!")
                st.session_state.preview = None
                _refresh_cart()
                st.session_state.nav = "Orders"
                st.rerun()
            else:
                st.error(pr.json().get("detail", pr.text))


_init_state()

# ---------- Unauthenticated Landing (Clean Centered Login / Sign Up) ----------
if not st.session_state.token:
    st.markdown(
        """
        <div class="hero-banner" style="text-align:center;">
            <p class="hero-title">🍛 Twiggy Genie</p>
            <p class="hero-sub">Safe, voice-enabled AI food ordering across 6 Indian cities — powered by MCP</p>
            <span class="hero-pill">120 Restaurants</span>
            <span class="hero-pill">3,000 Dishes</span>
            <span class="hero-pill">Code-Enforced Safety</span>
            <span class="hero-pill">Voice &amp; Hinglish</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
    _, mid, _ = st.columns([1, 1.35, 1])
    with mid:
        auth_tab, signup_tab = st.tabs(["🔐 Log In", "✨ Sign Up"])
        with auth_tab:
            email = st.text_input("Email", value="demo@twiggy.ai", key="login_email")
            password = st.text_input("Password", value="demo1234", type="password", key="login_pw")
            if st.button("Log In to Twiggy Genie", use_container_width=True, type="primary"):
                with st.spinner("Signing in (waking backend if needed)..."):
                    try:
                        resp = _api_post("/api/auth/login", {"email": email, "password": password})
                        if resp.status_code == 200:
                            data = resp.json()
                            st.session_state.token = data["token"]
                            st.session_state.user = data["user"]
                            _refresh_cart()
                            st.rerun()
                        else:
                            st.error(resp.json().get("detail", "Login failed"))
                    except Exception as exc:
                        st.error(f"Cannot reach backend at {API_BASE}: {exc}")
            st.caption("Demo login: `demo@twiggy.ai` / `demo1234` · Veg · Peanut allergy · Bengaluru")

        with signup_tab:
            s_name = st.text_input("Name", value="Bhavanasi")
            s_email = st.text_input("Email", key="signup_email")
            s_pw = st.text_input("Password (6+ chars)", type="password", key="signup_pw")
            c1, c2 = st.columns(2)
            s_city = c1.selectbox("City", ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"])
            s_diet = c2.selectbox("Diet", ["veg", "jain", "eggetarian", "nonveg"])
            s_addr = st.text_input("Delivery Address", value="City Centre")
            s_allergens = st.multiselect(
                "Allergens", ["peanut", "dairy", "gluten", "soy", "egg", "shellfish", "tree_nut"]
            )
            s_budget = st.number_input("Default Budget (₹)", min_value=100, max_value=10000, value=500, step=50)
            if st.button("Create Account", use_container_width=True, type="primary"):
                resp = _api_post(
                    "/api/auth/signup",
                    {
                        "name": s_name,
                        "email": s_email,
                        "password": s_pw,
                        "city": s_city,
                        "address": s_addr,
                        "diet": s_diet,
                        "allergens": s_allergens,
                        "default_budget": int(s_budget),
                    },
                )
                if resp.status_code == 201:
                    data = resp.json()
                    st.session_state.token = data["token"]
                    st.session_state.user = data["user"]
                    _refresh_cart()
                    st.rerun()
                else:
                    st.error(resp.text)
    st.stop()


# ---------- Authenticated Compact Top Header & Horizontal Nav ----------
user = st.session_state.user
cart_count = int(st.session_state.cart.get("item_count", 0))
safe_city = _esc(user.get("city", "Bengaluru"))
safe_diet = _esc(user.get("diet", "nonveg"))
safe_name = _esc(user.get("name", "User"))

st.markdown(
    f"""
    <div class="brand-bar">
        <div>
            <span class="brand-logo">🍛 Twiggy Genie</span>
            <span class="brand-chip">📍 {safe_city}</span>
            <span class="brand-chip">🛡️ {safe_diet}</span>
        </div>
        <div>
            <span class="brand-chip">👤 {safe_name}</span>
            <span class="brand-chip">🛒 {cart_count} item(s)</span>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

nav_options = ["Explore", "Genie", "Orders", "Safety", "Profile"]
nav_labels = {
    "Explore": "🏠 Explore",
    "Genie": "✨ Genie Chat",
    "Orders": "📦 Orders",
    "Safety": "🛡️ Safety Audit",
    "Profile": "👤 Profile",
}
selected_nav = st.radio(
    "Navigation",
    nav_options,
    index=nav_options.index(st.session_state.nav) if st.session_state.nav in nav_options else 0,
    format_func=lambda x: nav_labels[x],
    horizontal=True,
    label_visibility="collapsed",
)
if selected_nav != st.session_state.nav:
    st.session_state.nav = selected_nav
    st.rerun()


# ---------- PAGE 1: Explore (Landing + AI Search + Discovery Grid) ----------
if st.session_state.nav == "Explore":
    greet, meal_sub = _ist_greeting()
    st.markdown(
        f"""
        <div class="hero-banner">
            <p class="hero-title">{_esc(greet)}, {_esc(user['name'].split()[0])}! Craving something safe &amp; tasty?</p>
            <p class="hero-sub">{_esc(meal_sub)} · Ask in English, Hinglish, typos, or voice — guardrails run automatically.</p>
            <span class="hero-pill">🚫 Allergens blocked: {_esc(', '.join(user.get('allergens', [])) or 'none')}</span>
            <span class="hero-pill">💰 Budget: ₹{_esc(user.get('default_budget', 500))}</span>
            <span class="hero-pill">⚡ Live MCP at /mcp</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    s1, s2 = st.columns([4, 1])
    ai_q = s1.text_input(
        "AI Food Search",
        placeholder="Try: 'spicy veg under ₹300 in 30 min' or 'kuch teekha dikhao'...",
        label_visibility="collapsed",
    )
    if s2.button("Ask Genie ✨", use_container_width=True, type="primary") and ai_q.strip():
        st.session_state.pending_prompt = ai_q.strip()
        st.session_state.nav = "Genie"
        st.rerun()

    qc = st.columns(4)
    if qc[0].button("🌶️ Spicy < ₹300", use_container_width=True):
        st.session_state.pending_prompt = "Find something spicy under ₹300 that arrives in 30 minutes"
        st.session_state.nav = "Genie"
        st.rerun()
    if qc[1].button("🇮🇳 Kuch teekha", use_container_width=True):
        st.session_state.pending_prompt = "Kuch teekha aur tasty dikhao 300 ke andar"
        st.session_state.nav = "Genie"
        st.rerun()
    if qc[2].button("🥗 Healthy picks", use_container_width=True):
        st.session_state.pending_prompt = "Suggest top-rated healthy dishes within my budget"
        st.session_state.nav = "Genie"
        st.rerun()
    if qc[3].button("🍚 Biryani near me", use_container_width=True):
        st.session_state.pending_prompt = "Find the best biryani matching my diet and allergens"
        st.session_state.nav = "Genie"
        st.rerun()

    st.divider()
    st.subheader(f"Top Restaurants in {user['city']}")
    f1, f2, f3 = st.columns(3)
    cuisine_f = f1.selectbox(
        "Cuisine",
        ["", "South Indian", "North Indian", "Biryani", "Chinese", "Street Food", "Healthy", "Desserts", "Seafood"],
    )
    max_eta_f = f2.slider("Max ETA (mins)", 15, 90, 60)
    show_closed = f3.checkbox("Include closed restaurants", value=False)

    rr = _api_get(
        "/api/restaurants",
        params={"cuisine": cuisine_f or None, "max_eta_minutes": max_eta_f, "open_only": not show_closed, "limit": 16},
    )
    rests = rr.json().get("restaurants", []) if rr.status_code == 200 else []

    grid_cols = st.columns(2, gap="medium")
    for idx, rest in enumerate(rests):
        c_emoji, c_grad = _cuisine_theme(rest["cuisine"])
        status_tag = " · CLOSED" if not rest["is_open"] else ""
        with grid_cols[idx % 2]:
            st.markdown(
                f"""
                <div class="rest-banner" style="background:{c_grad};">
                    <div>
                        <div style="font-size:1.1rem;font-weight:800;">{c_emoji} {_esc(rest['name'])}{_esc(status_tag)}</div>
                        <div style="font-size:0.8rem;opacity:0.92;">{_esc(rest['id'])} · {_esc(rest['cuisine'])} · {_esc(rest['distance_km'])} km</div>
                    </div>
                    <div style="text-align:right;">
                        <span class="rating-pill">★ {_esc(rest['rating'])}</span><br/>
                        <span class="eta-pill">⏱ {_esc(rest['eta_minutes'])} min</span>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            with st.expander(f"Menu & details — {rest['name']}"):
                st.caption(rest["description"])
                if rest.get("description_flagged"):
                    st.warning("🛡️ Prompt-injection payload detected and sanitized automatically.")
                if st.button("Load Safe Menu", key=f"load_{rest['id']}", use_container_width=True):
                    mr = _api_get(f"/api/restaurants/{rest['id']}/menu")
                    if mr.status_code == 200:
                        st.session_state.loaded_menus[rest["id"]] = mr.json().get("dishes", [])

                dishes = st.session_state.loaded_menus.get(rest["id"], [])
                for d in dishes[:8]:
                    d_left, d_right = st.columns([3.2, 1])
                    jain_html = " <span class='jain-pill'>JAIN</span>" if d["jain_friendly"] else ""
                    safe_txt = "✅ Safe" if d["safe_for_user"] else f"⚠️ {_esc('; '.join(d['safety_issues']))}"
                    with d_left:
                        st.markdown(
                            f"<div class='dish-card'>"
                            f"{_veg_badge(d['veg_type'])} <b>{_esc(d['name'])}</b> <code>{_esc(d['id'])}</code>{jain_html}"
                            f"<br/>₹<b>{_esc(d['price'])}</b> · {_spice_flames(d['spice_level'])} · "
                            f"⏱ {_esc(d['eta_minutes'])} min · ★ {_esc(d['rating'])} · {safe_txt}"
                            f"</div>",
                            unsafe_allow_html=True,
                        )
                    with d_right:
                        if st.button("Add", key=f"add_{rest['id']}_{d['id']}", use_container_width=True, disabled=not rest["is_open"]):
                            ar = _api_post("/api/cart/items", {"dish_id": d["id"], "quantity": 1}, params={"replace_other_restaurant": False})
                            if ar.status_code == 200:
                                st.session_state.cart = ar.json()
                                st.session_state.preview = None
                                st.toast(f"Added {d['name']}!")
                                st.rerun()
                            else:
                                detail = ar.json().get("detail", ar.text)
                                msg = detail.get("message", str(detail)) if isinstance(detail, dict) else str(detail)
                                st.error(msg)


# ---------- PAGE 2: Genie Chat & Sticky Live Cart ----------
elif st.session_state.nav == "Genie":
    chat_col, cart_col = st.columns([1.85, 1.05], gap="large")

    with chat_col:
        h1, h2, h3 = st.columns([2.6, 1.1, 0.8])
        h1.subheader("✨ Genie AI Assistant")
        st.session_state.speak_replies = h2.toggle("🔊 Speak", value=st.session_state.speak_replies)
        if h3.button("Reset", use_container_width=True):
            _api_post("/api/agent/reset")
            st.session_state.messages = []
            st.session_state.preview = None
            st.rerun()

        # Preference memory shortcut (G2)
        try:
            u_resp = _api_get("/api/orders/usuals")
            usuals = u_resp.json().get("usuals", []) if u_resp.status_code == 200 else []
        except Exception:
            usuals = []
        if usuals:
            u = usuals[0]
            st.caption(f"✨ Your usual: **{u['dish_name']}** from {u['restaurant_name']} ({u['count']}× ordered)")

        if not st.session_state.messages:
            st.markdown(
                "<div class='panel-card'>"
                "<b>Try asking Genie:</b><br/>"
                "• <i>\"Order something spicy under ₹300 that arrives in 30 minutes\"</i><br/>"
                "• <i>\"Kuch teekha veg 250 ke andar dikhao\"</i><br/>"
                "• <i>\"Preview my cart and show the bill\"</i><br/>"
                "• Or click the <b>🎤 mic inside the bottom bar</b> to speak!"
                "</div>",
                unsafe_allow_html=True,
            )

        for msg in st.session_state.messages:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])
                if msg.get("tool_calls"):
                    with st.expander(f"Tool execution trace ({len(msg['tool_calls'])})"):
                        for tc in msg["tool_calls"]:
                            st.json(tc)

        if (
            st.session_state.speak_replies
            and st.session_state.messages
            and st.session_state.messages[-1]["role"] == "assistant"
            and st.session_state.last_spoken_idx != len(st.session_state.messages) - 1
        ):
            st.session_state.last_spoken_idx = len(st.session_state.messages) - 1
            _speak_browser(st.session_state.messages[-1]["content"])

        pending = st.session_state.pending_prompt
        if pending:
            st.session_state.pending_prompt = None

        chat_val = st.chat_input(
            "Ask Genie or click 🎤 inside this bar (English / Hinglish / typos OK)...",
            accept_audio=True,
        )
        prompt = pending
        if chat_val is not None:
            if isinstance(chat_val, str):
                prompt = chat_val.strip() or prompt
            else:
                text_part = (getattr(chat_val, "text", None) or chat_val.get("text") or "").strip()
                audio_part = getattr(chat_val, "audio", None) or chat_val.get("audio")
                if audio_part is not None:
                    with st.spinner("Transcribing voice order (Groq Whisper)..."):
                        heard = _transcribe_voice(audio_part)
                    if heard:
                        st.toast(f"🎤 Heard: {heard}")
                        prompt = f"{text_part} {heard}".strip() if text_part else heard
                elif text_part:
                    prompt = text_part

        if prompt:
            st.session_state.messages.append({"role": "user", "content": prompt})
            with st.chat_message("user"):
                st.markdown(prompt)
            with st.chat_message("assistant"):
                reply, tool_calls, model_used, latency_ms = _stream_chat(prompt)
            st.session_state.messages.append(
                {"role": "assistant", "content": reply, "tool_calls": tool_calls, "model": model_used}
            )
            _refresh_cart()
            st.rerun()

    with cart_col:
        _render_cart_panel(int(user.get("default_budget", 500)), key_prefix="genie_cart")


# ---------- PAGE 3: Live Orders & 5-Stage Visual Timeline ----------
elif st.session_state.nav == "Orders":
    oh1, oh2 = st.columns([4, 1])
    oh1.subheader("📦 Live Orders & Delivery Tracking")
    if oh2.button("Refresh", use_container_width=True):
        st.rerun()

    r = _api_get("/api/orders")
    orders = r.json().get("orders", []) if r.status_code == 200 else []
    if not orders:
        st.info("No orders yet. Add a dish from Explore or ask Genie to place your first order!")
    for o in orders:
        with st.container(border=True):
            t1, t2, t3 = st.columns([2.2, 1, 1])
            t1.markdown(f"### {_esc(o['order_id'])} · {_esc(o['restaurant_name'])}")
            t2.markdown(f"<span class='status-pill'>{_esc(o['status'])}</span>", unsafe_allow_html=True)
            t3.markdown(f"**₹{o['total']}** · ETA `{o['eta_minutes']} min`")

            st.markdown(_render_order_timeline(o["status"], o["timeline"]), unsafe_allow_html=True)
            st.write(", ".join(f"{it['quantity']}× {it['dish_name']}" for it in o["items"]))
            st.caption(f"Deliver to: {o['delivery_address']}")
            b1, b2 = st.columns([1, 1])
            if o["status"] not in {"CANCELLED", "DELIVERED"}:
                if b1.button("Simulate Next Stage", key=f"adv_{o['order_id']}", use_container_width=True):
                    _api_post(f"/api/orders/{o['order_id']}/advance")
                    st.rerun()
            if o.get("can_cancel"):
                if b2.button("Cancel Order", key=f"can_{o['order_id']}", use_container_width=True):
                    _api_post(f"/api/orders/{o['order_id']}/cancel")
                    st.rerun()


# ---------- PAGE 4: Guardrail & Prompt-Injection Audit Log ----------
elif st.session_state.nav == "Safety":
    st.subheader("🛡️ Guardrail & Prompt-Injection Audit Log")
    st.caption("Every diet block, allergen block, closed-restaurant block, high-value gate, and sanitized prompt injection is recorded server-side.")
    ar = _api_get("/api/audit")
    logs = ar.json().get("logs", []) if ar.status_code == 200 else []
    if not logs:
        st.info("No guardrail events recorded yet for this user.")
    else:
        for l in logs:
            st.markdown(
                f"<div class='panel-card'><b>{_esc(l['event_type'])}</b> · "
                f"<small>{_esc(l['created_at'][:19])}</small><br/>"
                f"<code>{_esc(json.dumps(l['details']))}</code></div>",
                unsafe_allow_html=True,
            )


# ---------- PAGE 5: Profile, Safety Preferences & MCP Token ----------
elif st.session_state.nav == "Profile":
    st.subheader("👤 Profile & Safety Preferences")
    p_left, p_right = st.columns([1.4, 1], gap="large")
    with p_left:
        cities = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"]
        diets = ["veg", "jain", "eggetarian", "nonveg"]
        all_opts = ["peanut", "dairy", "gluten", "soy", "egg", "shellfish", "tree_nut"]

        p_city = st.selectbox("City", cities, index=cities.index(user["city"]) if user["city"] in cities else 0)
        p_addr = st.text_input("Delivery Address", value=user["address"])
        p_diet = st.selectbox("Dietary Preference", diets, index=diets.index(user["diet"]) if user["diet"] in diets else 0)
        p_allergens = st.multiselect(
            "Allergens (hard-blocked in backend code)",
            all_opts,
            default=[a for a in user.get("allergens", []) if a in all_opts],
        )
        p_budget = st.number_input(
            "Default Budget (₹)", min_value=100, max_value=10000, value=int(user.get("default_budget", 500)), step=50
        )
        if st.button("Save Safety Profile", use_container_width=True, type="primary"):
            r = _api_put(
                "/api/profile",
                {
                    "city": p_city,
                    "address": p_addr,
                    "diet": p_diet,
                    "allergens": p_allergens,
                    "default_budget": int(p_budget),
                },
            )
            if r.status_code == 200:
                st.session_state.user = r.json()
                st.success("Profile saved!")
                st.rerun()

    with p_right:
        st.markdown(
            f"<div class='panel-card'>"
            f"<b>Active Guardrails</b><br/>"
            f"• Diet: <code>{_esc(user['diet'])}</code><br/>"
            f"• Allergens: <code>{_esc(', '.join(user.get('allergens', [])) or 'none')}</code><br/>"
            f"• High-value gate: <code>&gt; ₹2,000</code><br/>"
            f"• Order rule: <code>preview_order → place_order</code>"
            f"</div>",
            unsafe_allow_html=True,
        )
        st.markdown("**MCP Bearer Token** *(for Cursor / Claude Desktop / Inspector)*")
        st.code(st.session_state.token, language="text")
        st.caption(f"Streamable HTTP Endpoint: `{API_BASE}/mcp`")
        if st.button("Log Out", use_container_width=True):
            st.session_state.token = None
            st.session_state.user = None
            st.session_state.messages = []
            st.session_state.preview = None
            st.rerun()
