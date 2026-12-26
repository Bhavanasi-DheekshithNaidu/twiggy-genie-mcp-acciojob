"""Twiggy Genie — Streamlit Web App (M1 UI, M4 Chat, G1 Trace, G2 Usuals, G3 Live Tracking).

Connects to the FastAPI backend via API_BASE_URL (default: http://localhost:8000).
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
    page_title="Twiggy Genie — AI Food Ordering",
    page_icon="🍛",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Studio-grade Twiggy food-app styling (Plus Jakarta Sans, glass cards, pill tabs, inline chat bar)
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');
    html, body, [class*="css"] {
        font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
    }
    .block-container { padding-top: 2.6rem; padding-bottom: 5rem; max-width: 1320px; }

    /* Hero banner */
    .hero-banner {
        background: linear-gradient(125deg, #FF6B00 0%, #FC8019 48%, #E11D48 100%);
        color: #ffffff;
        padding: 20px 26px;
        border-radius: 18px;
        margin-bottom: 16px;
        box-shadow: 0 12px 32px rgba(252, 128, 25, 0.28);
        border: 1px solid rgba(255,255,255,0.16);
    }
    .hero-title { font-size: 1.65rem; font-weight: 800; margin: 0; letter-spacing: -0.02em; line-height: 1.2; }
    .hero-sub { font-size: 0.92rem; opacity: 0.95; margin-top: 5px; margin-bottom: 0; }
    .hero-pill {
        display: inline-block;
        background: rgba(255,255,255,0.20);
        backdrop-filter: blur(8px);
        padding: 4px 12px;
        border-radius: 999px;
        font-size: 0.76rem;
        font-weight: 600;
        margin-top: 10px;
        margin-right: 6px;
        border: 1px solid rgba(255,255,255,0.22);
    }

    /* Pill navigation tabs */
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
        background: rgba(148, 163, 184, 0.10);
        padding: 6px;
        border-radius: 14px;
        border: 1px solid rgba(148, 163, 184, 0.18);
    }
    .stTabs [data-baseweb="tab"] {
        border-radius: 10px;
        padding: 8px 18px;
        font-weight: 600;
        font-size: 0.9rem;
    }
    .stTabs [aria-selected="true"] {
        background: linear-gradient(120deg, #FC8019, #EA580C) !important;
        color: #ffffff !important;
        box-shadow: 0 4px 12px rgba(252, 128, 25, 0.30);
    }

    /* Accent primary buttons */
    .stButton > button[kind="primary"] {
        background: linear-gradient(120deg, #FC8019, #EA580C);
        border: none;
        border-radius: 12px;
        font-weight: 700;
        box-shadow: 0 6px 16px rgba(252, 128, 25, 0.28);
    }
    .stButton > button[kind="primary"]:hover {
        filter: brightness(1.06);
        transform: translateY(-1px);
    }
    .stButton > button {
        border-radius: 11px;
        font-weight: 600;
    }

    /* Glassmorphic cards */
    .cart-card {
        background: rgba(148, 163, 184, 0.09);
        border: 1px solid rgba(148, 163, 184, 0.26);
        border-radius: 16px;
        padding: 16px 18px;
        margin-bottom: 12px;
        box-shadow: 0 4px 16px rgba(0, 0, 0, 0.06);
    }
    .rest-banner {
        border-radius: 14px;
        padding: 14px 16px;
        color: #ffffff;
        margin-bottom: 8px;
        display: flex;
        justify-content: space-between;
        align-items: center;
        box-shadow: 0 6px 18px rgba(0,0,0,0.14);
    }
    .dish-card {
        background: rgba(148, 163, 184, 0.08);
        border: 1px solid rgba(148, 163, 184, 0.22);
        border-radius: 13px;
        padding: 11px 14px;
        margin-bottom: 8px;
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
        padding: 2px 7px;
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
        min-width: 90px;
        text-align: center;
        padding: 6px 8px;
        border-radius: 10px;
        font-size: 0.72rem;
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
    </style>
    """,
    unsafe_allow_html=True,
)


def _cuisine_theme(cuisine: str) -> tuple[str, str]:
    """Return (emoji, CSS linear-gradient) per cuisine for rich visual restaurant cards."""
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


def _ist_greeting() -> tuple[str, str]:
    now_ist = datetime.now(timezone(timedelta(hours=5, minutes=30)))
    h = now_ist.hour
    if 5 <= h < 11:
        return "Good morning", "Breakfast suggestions ready"
    if 11 <= h < 16:
        return "Good afternoon", "Fresh lunch picks under your budget"
    if 16 <= h < 19:
        return "Good evening", "Hot snacks & chai-time cravings"
    if 19 <= h < 23:
        return "Good evening", "Hearty dinner options near you"
    return "Late-night hunger?", "Fast open kitchens near you"


def _veg_badge(veg_type: str) -> str:
    vt = (veg_type or "").lower()
    if vt == "veg":
        return "🟩"
    if vt == "egg":
        return "🟨"
    return "🟥"


def _spice_flames(level: int) -> str:
    lvl = max(1, min(5, int(level or 1)))
    return "🌶️" * lvl


def _esc(val) -> str:
    """Safely HTML-escape any dynamic value before rendering inside HTML templates."""
    return html.escape(str(val if val is not None else ""))


def _render_order_timeline(current_status: str, stages: list[str]) -> str:
    if current_status == "CANCELLED":
        return "<div class='tl-step' style='background:rgba(220,38,38,0.14);border-color:rgba(220,38,38,0.5);color:#b91c1c;opacity:1;'>✖ ORDER CANCELLED</div>"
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


def _cuisine_emoji(cuisine: str) -> str:
    mapping = {
        "South Indian": "🥞",
        "North Indian": "🍛",
        "Biryani": "🍚",
        "Chinese": "🍜",
        "Street Food": "🥙",
        "Healthy": "🥗",
        "Desserts": "🍰",
        "Seafood": "🦐",
    }
    return mapping.get(cuisine, "🍽️")


def _speak_browser(text: str):
    """Bonus: client-side Web Speech API voice output (free, zero API keys)."""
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
    """Send recorded audio to FastAPI /api/voice/transcribe (Groq Whisper free tier)."""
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


def _headers() -> dict:
    token = st.session_state.get("token")
    return {"Authorization": f"Bearer {token}"} if token else {}


def _api_get(path: str, params: dict | None = None):
    with httpx.Client(timeout=90.0) as client:
        return client.get(f"{API_BASE}{path}", headers=_headers(), params=params)


def _api_post(path: str, json_body: dict | None = None):
    with httpx.Client(timeout=90.0) as client:
        return client.post(f"{API_BASE}{path}", headers=_headers(), json=json_body)


def _api_put(path: str, json_body: dict):
    with httpx.Client(timeout=90.0) as client:
        return client.put(f"{API_BASE}{path}", headers=_headers(), json=json_body)


def _api_delete(path: str):
    with httpx.Client(timeout=90.0) as client:
        return client.delete(f"{API_BASE}{path}", headers=_headers())


def _init_state():
    defaults = {
        "token": None,
        "user": None,
        "messages": [],
        "cart": {"items": [], "item_count": 0, "subtotal": 0, "delivery_fee": 0, "taxes": 0, "total": 0},
        "preview": None,
        "last_audio_sig": None,
        "pending_voice_prompt": None,
        "speak_replies": False,
        "last_spoken_idx": -1,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def _refresh_cart():
    if not st.session_state.token:
        return
    try:
        resp = _api_get("/api/cart")
        if resp.status_code == 200:
            st.session_state.cart = resp.json()
    except Exception:
        pass


def _stream_chat(user_message: str):
    """Send message to /api/agent/chat and stream tool calls + reply tokens."""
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
            trace_box = st.status("Genie is thinking...", expanded=False)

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
                        trace_box.write(f"**Result:** `{payload['name']}` completed")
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
            label = f"Completed with {len(tool_calls)} tool call(s) · {latency_ms} ms"
            trace_box.update(label=label, state="complete", expanded=False)

    return full_reply, tool_calls, model_used, latency_ms


_init_state()

# ---------- Sidebar: Auth & Profile ----------
with st.sidebar:
    st.title("🍛 Twiggy Genie")
    st.caption("Order food safely over MCP & AI")

    if not st.session_state.token:
        auth_tab, signup_tab = st.tabs(["Login", "Sign Up"])
        with auth_tab:
            email = st.text_input("Email", value="demo@twiggy.ai", key="login_email")
            password = st.text_input("Password", value="demo1234", type="password", key="login_pw")
            if st.button("Log In", use_container_width=True, type="primary"):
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
            st.caption("Demo login: `demo@twiggy.ai` / `demo1234` (veg, peanut allergy, Bengaluru)")

        with signup_tab:
            s_name = st.text_input("Name", value="Bhavanasi")
            s_email = st.text_input("Email", key="signup_email")
            s_pw = st.text_input("Password (6+ chars)", type="password", key="signup_pw")
            s_city = st.selectbox("City", ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"])
            s_addr = st.text_input("Address", value="City Centre")
            s_diet = st.selectbox("Diet", ["veg", "jain", "eggetarian", "nonveg"])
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

        st.divider()
        st.caption(f"Backend: `{API_BASE}`")
        st.caption(f"MCP Endpoint: `{API_BASE}/mcp`")
        st.stop()

    # Authenticated sidebar
    user = st.session_state.user
    st.success(f"Signed in as **{user['name']}**")
    st.markdown(f"**City:** {user['city']}  \n**Address:** {user['address']}")

    with st.expander("Edit Safety Profile (Diet & Allergens)"):
        p_city = st.selectbox(
            "City",
            ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"],
            index=["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"].index(user["city"])
            if user["city"] in ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"]
            else 0,
        )
        p_addr = st.text_input("Address", value=user["address"])
        p_diet = st.selectbox(
            "Diet",
            ["veg", "jain", "eggetarian", "nonveg"],
            index=["veg", "jain", "eggetarian", "nonveg"].index(user["diet"])
            if user["diet"] in ["veg", "jain", "eggetarian", "nonveg"]
            else 0,
        )
        all_opts = ["peanut", "dairy", "gluten", "soy", "egg", "shellfish", "tree_nut"]
        p_allergens = st.multiselect(
            "Allergens", all_opts, default=[a for a in user.get("allergens", []) if a in all_opts]
        )
        p_budget = st.number_input(
            "Default Budget (₹)", min_value=100, max_value=10000, value=int(user.get("default_budget", 500)), step=50
        )
        if st.button("Save Profile", use_container_width=True):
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
                st.toast("Profile updated!")
                st.rerun()

    st.info(
        f"**Active Guardrails**\n"
        f"- Diet: `{user['diet']}`\n"
        f"- Allergens blocked: `{', '.join(user['allergens']) or 'none'}`\n"
        f"- High-value gate: `> ₹2,000`\n"
        f"- Confirmation required: `preview → place`"
    )

    with st.expander("MCP Bearer Token (for Cursor / Inspector)"):
        st.code(st.session_state.token, language="text")
        st.caption(f"Endpoint: `{API_BASE}/mcp`")

    col_a, col_b = st.columns(2)
    if col_a.button("New Chat", use_container_width=True):
        _api_post("/api/agent/reset")
        st.session_state.messages = []
        st.session_state.preview = None
        st.rerun()
    if col_b.button("Logout", use_container_width=True):
        st.session_state.token = None
        st.session_state.user = None
        st.session_state.messages = []
        st.rerun()

# ---------- Main Area ----------
greet, meal_sub = _ist_greeting()
safe_first_name = _esc(user["name"].split()[0] if user.get("name") else "Guest")
safe_allergens = _esc(", ".join(user.get("allergens", [])) or "none")
st.markdown(
    f"""
    <div class="hero-banner">
        <p class="hero-title">🍛 {_esc(greet)}, {safe_first_name}! Welcome to Twiggy Genie</p>
        <p class="hero-sub">{_esc(meal_sub)} · Voice, Hinglish &amp; MCP-protected ordering</p>
        <span class="hero-pill">📍 {_esc(user['city'])}</span>
        <span class="hero-pill">🛡️ Diet: {_esc(user['diet'])}</span>
        <span class="hero-pill">🚫 Allergens: {safe_allergens}</span>
        <span class="hero-pill">💰 Budget: ₹{_esc(user.get('default_budget', 500))}</span>
    </div>
    """,
    unsafe_allow_html=True,
)

main_tab, orders_tab, catalog_tab, guardrails_tab = st.tabs(
    ["💬 Genie Chat & Cart", "📦 Live Orders", "🍽️ Browse Catalog", "🛡️ Guardrail Audit"]
)

with main_tab:
    chat_col, cart_col = st.columns([1.85, 1], gap="large")

    with chat_col:
        top_c1, top_c2 = st.columns([3, 1.3])
        top_c1.subheader("Chat or Speak with Genie")
        st.session_state.speak_replies = top_c2.toggle("🔊 Speak reply", value=st.session_state.speak_replies)

        # G2: Preference memory shortcut
        try:
            usuals_resp = _api_get("/api/orders/usuals")
            usuals = usuals_resp.json().get("usuals", []) if usuals_resp.status_code == 200 else []
        except Exception:
            usuals = []
        if usuals:
            u = usuals[0]
            st.caption(f"✨ Your usual: **{u['dish_name']}** from {u['restaurant_name']} ({u['count']}× ordered)")

        # Quick starter prompts (incl. Hinglish & time-of-day)
        qcols = st.columns(4)
        starter_prompt = None
        if qcols[0].button("🌶️ Spicy < ₹300", use_container_width=True):
            starter_prompt = "Find something spicy under ₹300 that arrives in 30 minutes"
        if qcols[1].button("🇮🇳 Kuch teekha", use_container_width=True):
            starter_prompt = "Kuch teekha aur tasty dikhao 300 ke andar, mere diet ke hisaab se"
        if qcols[2].button("🥗 Safe options", use_container_width=True):
            starter_prompt = "Show me top-rated safe restaurants near me"
        if qcols[3].button("🧾 Preview cart", use_container_width=True):
            starter_prompt = "Preview my cart so I can review the bill"

        # Render message history
        for msg in st.session_state.messages:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])
                if msg.get("tool_calls"):
                    with st.expander(f"Tool trace ({len(msg['tool_calls'])})"):
                        for tc in msg["tool_calls"]:
                            st.json(tc)

        # Speak newest assistant reply if toggle is enabled
        if (
            st.session_state.speak_replies
            and st.session_state.messages
            and st.session_state.messages[-1]["role"] == "assistant"
            and st.session_state.last_spoken_idx != len(st.session_state.messages) - 1
        ):
            st.session_state.last_spoken_idx = len(st.session_state.messages) - 1
            _speak_browser(st.session_state.messages[-1]["content"])

        # Inline mic button built RIGHT inside the bottom chat typing bar! (Streamlit 1.69 native)
        chat_val = st.chat_input(
            "Ask Genie or click 🎤 inside this bar (English / Hinglish / typos OK)...",
            accept_audio=True,
        )
        prompt = starter_prompt
        if chat_val is not None:
            if isinstance(chat_val, str):
                prompt = chat_val.strip() or prompt
            else:
                text_part = (getattr(chat_val, "text", None) or chat_val.get("text") or "").strip()
                audio_part = getattr(chat_val, "audio", None) or chat_val.get("audio")
                if audio_part is not None:
                    with st.spinner("Transcribing your voice order (Groq Whisper)..."):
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
        st.subheader("Live Cart")
        cart = st.session_state.cart
        if not cart.get("items"):
            st.markdown('<div class="cart-card">Your cart is empty. Ask Genie to find something delicious!</div>', unsafe_allow_html=True)
        else:
            st.markdown(
                f"<div class='cart-card'><b>{_esc(cart['restaurant_name'])}</b> · ETA ~<code>{_esc(cart.get('eta_minutes', '?'))} min</code></div>",
                unsafe_allow_html=True,
            )
            for item in cart["items"]:
                st.markdown(
                    f"- {_veg_badge(item['veg_type'])} **{item['quantity']}× {_esc(item['dish_name'])}** — ₹{item['line_total']}  \n"
                    f"  <small><code>{_esc(item['dish_id'])}</code> · {_esc(item['veg_type'])} · {_spice_flames(item['spice_level'])}</small>",
                    unsafe_allow_html=True,
                )
            st.divider()
            st.write(f"Subtotal: **₹{cart['subtotal']}**")
            st.write(f"Delivery fee: **₹{cart['delivery_fee']}**")
            st.write(f"GST (5%): **₹{cart['taxes']}**")
            st.markdown(f"### Total: ₹{cart['total']}")

            c1, c2 = st.columns(2)
            if c1.button("Preview Order", use_container_width=True, type="primary"):
                r = _api_post("/api/orders/preview")
                if r.status_code == 200:
                    st.session_state.preview = r.json()
                else:
                    st.error(r.text)
            if c2.button("Clear Cart", use_container_width=True):
                _api_delete("/api/cart")
                st.session_state.preview = None
                _refresh_cart()
                st.rerun()

            if st.session_state.preview:
                prev = st.session_state.preview
                st.info(
                    f"**Confirmation Ready**  \n"
                    f"ID: `{prev['confirmation_id']}`  \n"
                    f"Deliver to: {prev['delivery_address']}  \n"
                    f"Total: **₹{prev['total']}** · ETA `{prev['eta_minutes']} min`"
                )
                high_val = prev.get("requires_high_value_confirmation", False)
                confirm_hv = False
                if high_val:
                    st.warning(prev.get("warning"))
                    confirm_hv = st.checkbox("I explicitly confirm this order exceeds ₹2,000")
                if st.button("Confirm & Place Order", use_container_width=True, type="primary"):
                    pr = _api_post(
                        "/api/orders",
                        {"confirmation_id": prev["confirmation_id"], "confirm_high_value": confirm_hv},
                    )
                    if pr.status_code == 200:
                        placed = pr.json()
                        st.success(f"Order **{placed['order_id']}** placed!")
                        st.session_state.preview = None
                        _refresh_cart()
                        st.rerun()
                    else:
                        st.error(pr.json().get("detail", pr.text))

with orders_tab:
    st.subheader("Live Order Tracking")
    if st.button("Refresh Orders"):
        st.rerun()
    r = _api_get("/api/orders")
    orders = r.json().get("orders", []) if r.status_code == 200 else []
    if not orders:
        st.info("No orders yet. Place your first order via Genie or the cart panel!")
    for o in orders:
        with st.container(border=True):
            top1, top2, top3 = st.columns([2, 1, 1])
            top1.markdown(f"### {_esc(o['order_id'])} · {_esc(o['restaurant_name'])}")
            top2.markdown(f"<span class='status-pill'>{_esc(o['status'])}</span>", unsafe_allow_html=True)
            top3.markdown(f"**₹{o['total']}** · ETA `{o['eta_minutes']}m`")

            st.markdown(_render_order_timeline(o["status"], o["timeline"]), unsafe_allow_html=True)

            st.write(", ".join(f"{it['quantity']}× {it['dish_name']}" for it in o["items"]))
            st.caption(f"Deliver to: {o['delivery_address']}")
            b1, b2 = st.columns([1, 1])
            if o["status"] not in {"CANCELLED", "DELIVERED"}:
                if b1.button("Simulate Next Stage", key=f"adv_{o['order_id']}"):
                    _api_post(f"/api/orders/{o['order_id']}/advance")
                    st.rerun()
            if o.get("can_cancel"):
                if b2.button("Cancel Order", key=f"can_{o['order_id']}"):
                    _api_post(f"/api/orders/{o['order_id']}/cancel")
                    st.rerun()

with catalog_tab:
    st.subheader("Explore Restaurants & Menus")
    f1, f2, f3 = st.columns(3)
    cuisine_f = f1.selectbox("Cuisine", ["", "South Indian", "North Indian", "Biryani", "Chinese", "Street Food", "Healthy", "Desserts", "Seafood"])
    max_eta_f = f2.slider("Max ETA (mins)", 15, 90, 60)
    show_closed = f3.checkbox("Include closed restaurants", value=False)
    rr = _api_get(
        "/api/restaurants",
        params={"cuisine": cuisine_f or None, "max_eta_minutes": max_eta_f, "open_only": not show_closed, "limit": 20},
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
            with st.expander(f"View menu & details — {rest['name']}"):
                st.caption(rest["description"])
                if rest.get("description_flagged"):
                    st.warning("🛡️ Prompt-injection text detected in restaurant description and sanitized automatically.")
                if st.button("Load Safe Menu", key=f"menu_{rest['id']}", use_container_width=True):
                    mr = _api_get(f"/api/restaurants/{rest['id']}/menu")
                    if mr.status_code == 200:
                        dishes = mr.json().get("dishes", [])
                        for d in dishes[:10]:
                            jain_html = " <span class='jain-pill'>JAIN</span>" if d["jain_friendly"] else ""
                            safe_txt = "✅ Safe" if d["safe_for_user"] else f"⚠️ {_esc('; '.join(d['safety_issues']))}"
                            st.markdown(
                                f"<div class='dish-card'>"
                                f"{_veg_badge(d['veg_type'])} <b>{_esc(d['name'])}</b> <code>{_esc(d['id'])}</code>{jain_html}"
                                f"<br/>₹<b>{_esc(d['price'])}</b> · {_spice_flames(d['spice_level'])} · "
                                f"⏱ {_esc(d['eta_minutes'])} min · ★ {_esc(d['rating'])} · {safe_txt}"
                                f"</div>",
                                unsafe_allow_html=True,
                            )

with guardrails_tab:
    st.subheader("Guardrail & Prompt-Injection Audit Log")
    ar = _api_get("/api/audit")
    logs = ar.json().get("logs", []) if ar.status_code == 200 else []
    if not logs:
        st.info("No guardrail events recorded yet for this user.")
    else:
        for l in logs:
            st.markdown(f"- **`{l['event_type']}`** ({l['created_at'][:19]}): `{json.dumps(l['details'])}`")
