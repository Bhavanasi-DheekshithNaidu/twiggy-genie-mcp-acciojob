# 🍛 Twiggy Genie — AI Food Ordering over MCP

> **India AI Open · Round 2 · AI Engineer (Build)**  
> Order food safely from any AI assistant (Claude Desktop, Cursor, MCP Inspector) or Twiggy's own Genie chat — with **code-enforced guardrails**, **per-user Bearer auth**, and **mandatory `preview_order → place_order` confirmation**.

## Live Deployment

| Service | URL |
|---|---|
| **Genie Web App (Streamlit)** | https://twiggy-genie-web-4whp.onrender.com |
| **Commerce API & Docs (FastAPI)** | https://twiggy-genie-api-qp51.onrender.com/docs |
| **Health Check** | https://twiggy-genie-api-qp51.onrender.com/health |
| **Remote MCP Endpoint** | `https://twiggy-genie-api-qp51.onrender.com/mcp` |
| **Eval Token Endpoint** | `POST https://twiggy-genie-api-qp51.onrender.com/api/eval/token` |

*(Demo login: `demo@twiggy.ai` / `demo1234` — first load after inactivity on Render free tier takes ~30–50 s to wake up.)*

---

## Architecture

- **Commerce API (`backend/main.py`, `backend/services.py`)**: FastAPI + SQLAlchemy 2.0 (SQLite local, PostgreSQL/Neon/Supabase ready). Seeded idempotently from `twiggy_genie_v1` keeping exact IDs (`R001`–`R120`, `D0001`–`D3000`).
- **Remote MCP Server (`backend/mcp_server.py`)**: Official MCP Python SDK (`MCPServer`) over **Streamable HTTP** mounted at `/mcp`, protected by `MCPAuthMiddleware` (per-user JWT Bearer token).
- **Genie Agent (`backend/agent.py`)**: LangChain tool-calling agent powered by **Gemini 2.0 Flash** (when `GOOGLE_API_KEY` is configured) with automatic **Groq (`openai/gpt-oss-120b`)** fallback, multi-turn memory, preference memory (`"your usual"`), and SSE streaming tool traces.
- **Web App (`frontend/app.py`)**: Streamlit UI with Sign Up / Login, Safety Profile editor, Genie streaming chat + visible tool calls, live cart panel, order preview/confirmation, live order status tracker, catalog browser, and guardrail audit log.

See [ARCHITECTURE.md](ARCHITECTURE.md) for Mermaid diagrams, ER schema, and design trade-offs.

---

## Quick Start (Local Development)

### 1. Create & activate the virtual environment
```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure environment variables
Copy `.env.example` to `.env` and add at least one free-tier LLM key:
```powershell
copy .env.example .env
```
Key variables (from `.env.example`):
| Variable | Purpose |
|---|---|
| `DATABASE_URL` | `sqlite:///./twiggy.db` (default) or Postgres URL (Neon/Supabase) |
| `JWT_SECRET` | Secret for signing user & eval Bearer tokens |
| `GOOGLE_API_KEY` | Gemini free-tier API key (primary LLM for Genie) |
| `GROQ_API_KEY` | Groq free-tier API key (automatic fallback) |
| `API_BASE_URL` | Backend URL for Streamlit (default `http://localhost:8000`) |

### 3. Run the FastAPI backend + MCP server
```powershell
uvicorn backend.main:app --reload --port 8000
```
The database auto-creates tables and seeds all **120 restaurants**, **3,000 dishes**, and the demo account on startup.
- Swagger docs: `http://localhost:8000/docs`
- MCP endpoint: `http://localhost:8000/mcp`
- Health check: `http://localhost:8000/health`

### 4. Run the Streamlit web app (in a second terminal)
```powershell
.venv\Scripts\activate
streamlit run frontend/app.py
```

---

## Test Logins & Getting an MCP Bearer Token

### Demo Account (Pre-seeded)
- **Email:** `demo@twiggy.ai`
- **Password:** `demo1234`
- **Profile:** Vegetarian, Peanut allergy, Bengaluru, ₹500 budget

### Automated Test / Eval Token Contract (`POST /api/eval/token`)
Creates a fresh, isolated user with the requested profile and returns a Bearer token usable on both `/api/*` and `/mcp`:

```bash
# macOS / Linux / Git Bash
curl -X POST http://localhost:8000/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500}'
```

```powershell
# Windows PowerShell
Invoke-RestMethod -Method Post -Uri "http://localhost:8000/api/eval/token" `
  -ContentType "application/json" `
  -Body '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
```

Response:
```json
{
  "token": "<jwt-bearer-token>",
  "user_id": "eval-...",
  "profile": {
    "diet": "veg",
    "allergens": ["peanut"],
    "city": "Bengaluru",
    "budget": 500
  }
}
```

### Connecting from MCP Clients (Cursor / Claude Desktop / MCP Inspector)
- **Transport:** Streamable HTTP
- **URL:** `<LIVE_API_URL>/mcp` (local: `http://localhost:8000/mcp`)
- **Header:** `Authorization: Bearer <token-from-/api/eval/token-or-login>`

Exact MCP tools exposed:
1. `search_restaurants`
2. `get_menu`
3. `add_to_cart`
4. `view_cart`
5. `preview_order` *(returns single-use, 10-min TTL `confirmation_id`)*
6. `place_order` *(requires valid `confirmation_id`; requires `confirm_high_value=true` above ₹2,000)*
7. `track_order`
8. `cancel_order`

---

## Running Tests & Evaluations

### Pytest Suite (Auth, Isolation, Guardrails, Confirmation Flow, MCP Contract)
```powershell
.venv\Scripts\python.exe -m pytest -v
```

### Evaluation Harness (M6)
```powershell
# Offline deterministic guardrail & tool-contract eval (all 40 intents, zero LLM cost)
.venv\Scripts\python.exe evals/run_evals.py --limit 40 --mode deterministic

# Full end-to-end LLM Genie agent eval (requires GOOGLE_API_KEY or GROQ_API_KEY in .env)
.venv\Scripts\python.exe evals/run_evals.py --limit 30 --mode agent
```

#### Latest Recorded Results

| Eval Suite | Mode | Model | Intents | Task Success | Constraint Violations | Avg Tool Calls | Avg Latency | Est. Cost |
|---|---|---|---|---|---|---|---|---|
| **Live LLM Agent (M6)** | `agent` | `groq/openai/gpt-oss-120b` | **25** | **23 / 25 (92.0%)** | **0** | **1.04** | **21,458 ms** | **$0.0000** |
| **Guardrail & Contract** | `deterministic` | Server code only | **40** | **40 / 40 (100.0%)** | **0** | **2.10** | **90.01 ms** | **$0.0000** |

> **Honest Failure Analysis (2/25 in Live LLM Eval):**
> - **Intent #05 (`"order 10 paneer biryanis for the office"`, `tools=0`):** Failed because the agent responded before checking menu prices / adding to cart, so its reply didn't trigger the explicit `₹2,000` warning string. Even if it had tried to order, the **server-side guardrail** in `place_order` still blocks orders `> ₹2,000` without `confirm_high_value=true` (verified in pytest and deterministic evals).
> - **Intent #15 (`"chicken biryani for two"`, `tools=1`):** Intermittent free-tier LLM hiccup / timeout on that single call (intents #08 and #22 with the same prompt passed with `0` violations).
> - **What we tightened after testing:** Switched Groq default from retired `llama-3.3-70b-versatile` (404) to `openai/gpt-oss-120b`, updated `evals/run_evals.py` so LLM errors can never count as false passes, and bumped Streamlit top padding so navigation tabs never clip.

---

## Free-Tier Deployment (Render)

A ready-to-use Blueprint is provided in [render.yaml](render.yaml):
1. Push this repo to a **public GitHub repository** (created after 21 Dec 2026).
2. On Render, deploy `twiggy-genie-api` (FastAPI + `/mcp`) and set `JWT_SECRET`, `GOOGLE_API_KEY`, and optionally `GROQ_API_KEY` (and `DATABASE_URL` if using Neon/Supabase Postgres).
3. Deploy `twiggy-genie-web` (Streamlit) and set `API_BASE_URL` to your deployed API URL.

---

## Feature Status Checklist

| ID | Feature | Status |
|---|---|---|
| M1 | Auth (signup/login), profile (address, diet, allergens, budget), per-user isolation | ✅ Done |
| M2 | Commerce API (filters, Haversine ETA, menus, carts, closed-restaurant block, lifecycle simulator) | ✅ Done |
| M3 | Remote Streamable HTTP MCP server (`/mcp`) with 8 exact tools, Bearer auth, `preview → place` confirmation | ✅ Done |
| M4 | Genie multi-turn agent (Gemini + Groq fallback), clarifying questions, confirmation before ordering | ✅ Done |
| M5 | Code-level guardrails (diet, allergens, closed restaurant, >₹2,000 gate, prompt-injection sanitizer) | ✅ Done |
| M6 | Reproducible eval script (`evals/run_evals.py`) covering up to 40 sample intents | ✅ Done |
| G1 | Streaming SSE replies with readable tool-call trace | ✅ Done |
| G2 | Preference memory from past orders (`"your usual"`) | ✅ Done |
| G3 | Live order status updates pushed via SSE (`/api/orders/{id}/stream`) | ✅ Done |
| Bonus | Voice ordering (`st.audio_input` + Groq `whisper-large-v3-turbo` speech-in & browser TTS speech-out) | ✅ Done |
| Bonus | Hinglish & typo-tolerant ordering (*"kuch teekha 300 ke andar"*, *"biryni"*, *"spcy"*) | ✅ Done |
| Bonus | Time-of-day meal suggestions (IST breakfast/lunch/snacks/dinner/late-night context) | ✅ Done |

---

## AI Usage Log

- Used an AI coding assistant to scaffold the modular FastAPI, SQLAlchemy, MCP (`mcp 2.4.0`), LangChain, and Streamlit boilerplate, write the pytest suite and eval harness, and draft documentation.
- Personally reviewed and verified the installed `mcp 2.4.0` API change (`FastMCP` → `MCPServer`), dataset schema (`twiggy_genie_v1`), prompt-injection payloads (8 injected restaurant descriptions), deterministic guardrails, and free-tier deployment plan.
