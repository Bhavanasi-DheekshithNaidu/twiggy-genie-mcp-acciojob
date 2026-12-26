"""Twiggy Genie — Streamlit Web App (M1 UI, M4 Chat, G1 Trace, G2 Usuals, G3 Live Tracking).

Connects to the FastAPI backend via API_BASE_URL (default: http://localhost:8000).
"""

import json
import os

import httpx
import streamlit as st

API_BASE = os.getenv("API_BASE_URL", "http://localhost:8000").rstrip("/")

st.set_page_config(
    page_title="Twiggy Genie — AI Food Ordering",
    page_icon="🍛",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Subtle custom styling
st.markdown(
    """
    <style>
    .block-container { padding-top: 2.8rem; padding-bottom: 2rem; }
    .cart-card {
        background: #f8fafc;
        border: 1px solid #e2e8f0;
        border-radius: 12px;
        padding: 14px 16px;
        margin-bottom: 12px;
    }
    .status-pill {
        display: inline-block;
        padding: 3px 10px;
        border-radius: 999px;
        font-size: 0.78rem;
        font-weight: 600;
        background: #dcfce7;
        color: #166534;
    }
    .badge-safe { color: #166534; font-weight: 600; }
    .badge-warn { color: #b45309; font-weight: 600; }
    </style>
    """,
    unsafe_allow_html=True,
)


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
main_tab, orders_tab, catalog_tab, guardrails_tab = st.tabs(
    ["💬 Genie Chat & Cart", "📦 Live Orders", "🍽️ Browse Catalog", "🛡️ Guardrail Audit"]
)

with main_tab:
    chat_col, cart_col = st.columns([1.85, 1], gap="large")

    with chat_col:
        st.subheader("Chat with Genie")
        # G2: Preference memory shortcut
        try:
            usuals_resp = _api_get("/api/orders/usuals")
            usuals = usuals_resp.json().get("usuals", []) if usuals_resp.status_code == 200 else []
        except Exception:
            usuals = []
        if usuals:
            u = usuals[0]
            st.caption(f"✨ Your usual: **{u['dish_name']}** from {u['restaurant_name']} ({u['count']}× ordered)")

        # Quick starter prompts
        qcols = st.columns(3)
        starter_prompt = None
        if qcols[0].button("🌶️ Spicy under ₹300", use_container_width=True):
            starter_prompt = "Find something spicy under ₹300 that arrives in 30 minutes"
        if qcols[1].button("🥗 Safe veg options", use_container_width=True):
            starter_prompt = "Show me top-rated safe restaurants near me"
        if qcols[2].button("🧾 Preview my cart", use_container_width=True):
            starter_prompt = "Preview my cart so I can review the bill"

        # Render message history
        for msg in st.session_state.messages:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])
                if msg.get("tool_calls"):
                    with st.expander(f"Tool trace ({len(msg['tool_calls'])})"):
                        for tc in msg["tool_calls"]:
                            st.json(tc)

        prompt = st.chat_input("e.g., Order something spicy under ₹300, no peanuts...") or starter_prompt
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
            st.markdown(f"**{cart['restaurant_name']}** · ETA ~`{cart.get('eta_minutes', '?')} min`")
            for item in cart["items"]:
                st.markdown(
                    f"- **{item['quantity']}× {item['dish_name']}** — ₹{item['line_total']}  \n"
                    f"  <small>`{item['dish_id']}` · {item['veg_type']} · spice {item['spice_level']}/5</small>",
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
            top1.markdown(f"### {o['order_id']} · {o['restaurant_name']}")
            top2.markdown(f"<span class='status-pill'>{o['status']}</span>", unsafe_allow_html=True)
            top3.markdown(f"**₹{o['total']}** · ETA `{o['eta_minutes']}m`")

            if o["status"] != "CANCELLED":
                stages = o["timeline"]
                progress = (stages.index(o["status"]) + 1) / len(stages) if o["status"] in stages else 0
                st.progress(progress, text=" → ".join(stages))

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
    for rest in rests:
        with st.expander(
            f"{rest['id']} · {rest['name']} — {rest['cuisine']} · ⭐ {rest['rating']} · {rest['eta_minutes']} min "
            f"{'(CLOSED)' if not rest['is_open'] else ''}"
        ):
            st.caption(rest["description"])
            if rest.get("description_flagged"):
                st.warning("Prompt-injection text detected in restaurant description and sanitized automatically.")
            if st.button("Load Safe Menu", key=f"menu_{rest['id']}"):
                mr = _api_get(f"/api/restaurants/{rest['id']}/menu")
                if mr.status_code == 200:
                    dishes = mr.json().get("dishes", [])
                    for d in dishes[:12]:
                        st.write(
                            f"- `{d['id']}` **{d['name']}** — ₹{d['price']} · {d['veg_type']}"
                            f"{' · Jain' if d['jain_friendly'] else ''} · spice {d['spice_level']}/5 · "
                            f"{'✅ safe' if d['safe_for_user'] else '⚠️ ' + '; '.join(d['safety_issues'])}"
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
