# NearBite n8n Chatbot Setup & Sync Guide

Follow-up reference for Issue [#15](https://github.com/Yashvin12/NearBite/issues/15) (related to #9, #11, #12, and #14).

## Architecture Overview

- **Production webhook path (canonical):** `POST /webhook/nearbite-chat` (replaces the stale `/webhook-test/nearbite-chat` test path referenced in `#11`).
- **Offline / local dev fallback:** When `N8N_CHATBOT_WEBHOOK_URL` is empty in `backend/.env`, `ChatbotService` automatically selects `LocalFallbackChatbotAdapter`, which queries the live database directly via `ChatbotToolService` (`is_mock_data: false`, `source: "local_fallback"`).
- **Customer personal activity security rule:** Queries about `"my orders / subscriptions / verified visits / complaints"` are handled **in-process** by `ChatbotService` via `ChatbotToolService.get_customer_activity(current_user)` using the verified `CUSTOMER` JWT. Personal activity queries and Customer Bearer tokens are never forwarded to n8n, and unverified `customer_id` values are never trusted.
- **Mess Owner commands:** Handled in-process by `OwnerAIAssistant` so mutations always create a `PendingChangeProposal` (never mutating live tables directly).

## Option A: Local Development (No n8n Tunnel Needed)

Leave `N8N_CHATBOT_WEBHOOK_URL` empty in `backend/.env`:

```env
N8N_CHATBOT_WEBHOOK_URL=
```

Restart FastAPI (`uvicorn app.main:app --reload`). Every `POST /api/chatbot/message` request runs against the real seeded DB (`backend/nearbite_dev.db`) and returns live **Effective Price**, **Original Price**, **Coupon** badges, `slug`, and `is_mock_data: false`.

## Option B: Connect Live n8n Cloud Workflow

### 1. Generate & Configure Secrets (Never Commit to Git)

Generate two independent random secrets (e.g. `python -c "import secrets; print(secrets.token_urlsafe(32))"`):

1. Set both in `backend/.env` (and your production deployment environment):
   ```env
   N8N_SERVICE_API_KEY=<random-service-key>
   N8N_CHATBOT_AUTH_TOKEN=<random-webhook-bearer-token>
   N8N_CHATBOT_WEBHOOK_URL=https://yashvin-test.app.n8n.cloud/webhook/nearbite-chat
   ```
2. Note: Outside `dev`/`test` environments, FastAPI refuses to boot if `N8N_SERVICE_API_KEY` is blank. Without it in dev, `/api/chatbot/tools/*` fails closed with `HTTP 503`.

### 2. Expose the FastAPI Tool API to n8n Cloud

n8n Cloud cannot reach `http://localhost:8000` or your local SQLite file directly. Either:
- Deploy the FastAPI backend + database to a public HTTPS host, **or**
- For local demos, run an HTTPS tunnel (e.g., `cloudflared tunnel --url http://localhost:8000` or `ngrok http 8000`).

Save that public base URL (no trailing slash) as the n8n variable `NEARBITE_BACKEND_URL` (e.g., `https://api.nearbite.example`).

### 3. Import the Live Workflow JSON

1. Open your n8n Cloud workflow (`HFerLM7VkQRqxRoi`) or create a clean replacement.
2. Import [`docs/n8n/nearbite-chatbot-workflow.json`](./n8n/nearbite-chatbot-workflow.json).
3. Configure two **Header Auth** credentials in n8n:
   - **Webhook trigger (`Webhook (nearbite-chat)`):**
     - Name: `Authorization`
     - Value: `Bearer <N8N_CHATBOT_AUTH_TOKEN>`
   - **HTTP Request nodes (`GET /api/chatbot/tools/discover` and `/messes/{id}`):**
     - Name: `X-Service-API-Key`
     - Value: `<N8N_SERVICE_API_KEY>`
4. Verify the n8n variable `NEARBITE_BACKEND_URL` is set (the workflow automatically omits empty query parameters so FastAPI validation passes cleanly).
5. Activate (publish) the workflow so `/webhook/nearbite-chat` serves live responses.

### 4. Tool API Contract Notes

- **`GET /api/chatbot/tools/discover` default:** `open_only` defaults to `true` on the HTTP endpoint (preserved from `#9`). The n8n workflow explicitly passes `open_only=false` by default and switches to `open_only=true` only when the Customer asks for currently open Messes.
- **Required response fields for `ChatbotMessCard`:**
  - `session_id` (echo incoming `sessionid`)
  - `reply` (concise answer citing **Effective Price**, **Original Price**, and **Coupon** code)
  - `suggested_messes[]` containing `mess_id`, `slug`, `name`, `locality`, `dietary`, `effective_price`, `original_price`, `applied_coupon`, `distance_km`, `is_open`, `rating`, `signature_thali_name`, `verified_item_count`
  - `quick_replies[]`
  - `is_mock_data: false`
- **Strict typing in `N8nWebhookChatbotAdapter`:** `is_mock_data` must be a boolean (`false`, not `"false"`), and `suggested_messes` items must include a non-empty `name` (prices and IDs should be numeric; numeric price strings such as `"₹80"` are also coerced cleanly).
- **Trailing slashes:** The workflow strips trailing slashes from `NEARBITE_BACKEND_URL` automatically.
- **East Pune localities:** Tracked in `#14` (`backend/scripts/seed_dev.py` and `SUPPORTED_LOCALITIES` in `backend/app/domain/discovery.py`). The workflow template already recognizes all 12 Pune localities.

### 5. Verification Checklist

- [ ] `GET <NEARBITE_BACKEND_URL>/api/chatbot/tools/discover` without `X-Service-API-Key` returns `401`.
- [ ] `POST https://yashvin-test.app.n8n.cloud/webhook/nearbite-chat` without Bearer token returns `401`/`403`.
- [ ] `POST /api/chatbot/message` with `{"message": "Veg thali under ₹90"}` returns real seeded Messes (e.g., **Shivneri Mess**, **Aai Mess** with `NEAR20` → ₹80, **Sahyadri Tiffin**) with `source: "n8n"` and `is_mock_data: false`.
- [ ] No `"Sample assistant data"` badge appears in `ChatbotDrawer`.
- [ ] Clicking a card navigates to the real `/messes/[slug]` page.
- [ ] Multi-turn follow-ups preserve `sessionid` → `session_id`.
- [ ] Authenticated Customer `"show my orders"` returns real orders via in-process `ChatbotToolService` without sending the Customer JWT to n8n.
