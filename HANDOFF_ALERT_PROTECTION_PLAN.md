# Production Plan: Hand-off Alert Anti-Spam & Plan Quotas

This plan hardens the hand-off email alert pipeline so a visitor spamming *"Talk to a person"* (including across incognito tabs) cannot spam the merchant's inbox, waste the merchant's daily alert allowance, or exhaust the platform's Resend quota.

All four layers work together in strict order, reusing existing helpers (`rate_limit.client_ip`, `plan_slug_for`, `ShortTermMemory` / `_get_redis`, `after_commit`, and `arq` `job_id` deduplication) with no duplicate code and no breaking changes to existing widget, API, or test behavior.

---

## Execution Order (Why Order Matters)

```text
Escalation created / updated
  │
  ├─► 1. Already-open conversation check (already_open=True) ──► skip (no duplicate email)
  │
  ├─► 2. Offline empty-click gate (support_available=False, no message & no email)
  │        └─► create ticket with notify=False; send alert when visitor submits email/note
  │
  ├─► 3. Worker: per-IP cooldown check (Redis: max 2 alerts / hour / IP / agent)
  │        └─► if exceeded: skip WITHOUT incrementing merchant's daily counter
  │
  ├─► 4. Worker: per-account daily cap check (Redis: 10 / 25 / 50 / 100 by plan)
  │        └─► if exceeded: skip (ticket remains in Activity Inbox)
  │
  └─► 5. Send via Resend ──► on 2xx success ONLY, increment account's daily counter
```

---

## 1. Per-Conversation Deduplication (Already Implemented)

No changes needed to the core guard:
- `apps/api/app/tools/escalation.py` (`EscalationHandler.create`) and `apps/api/app/api/routes/live_actions.py` (`request_a_person`) both return `"already_open": True` when a `pending` or `assigned` `Escalation` already exists on the conversation.
- `apps/api/app/workers/jobs.py` (`enqueue_escalation_alert`) uses `job_id=f"notify_escalation:{ticket_id}"`, and `email_alerts.py` sends `Idempotency-Key: notify_escalation:{ticket_id}` to Resend.

---

## 2. Offline Empty-Click Gate (`support_available = False`)

**Files:**
- `apps/api/app/tools/escalation.py`
- `apps/api/app/api/routes/live_actions.py`

**Changes:**
1. Add an optional `notify: bool = True` parameter to `EscalationHandler.create(...)` in `apps/api/app/tools/escalation.py`:
   - Only register `after_commit(self.db, ...)` when `notify=True`.
   - Default `True` keeps `EscalateToHumanTool` and all existing callers/tests unchanged.
2. In `request_a_person` (`POST /conversations/{conversation_id}/handoff` in `apps/api/app/api/routes/live_actions.py`):
   - When `existing is None`:
     - Compute `has_content = bool(contact or detail or last)`.
     - Set `should_notify = available or has_content` (when offline with zero prior user message, zero note, and zero email, create the ticket with `notify=False` so an empty button click does not fire an alert).
   - When `existing is not None` and `contact` is provided on the follow-up submit:
     - After `with_contact(...)` updates `existing.context` and `existing.reason`, register `after_commit(db, ...)` to enqueue `enqueue_escalation_alert(existing.ticket_id, client_ip_hash=...)`.
     - If the first request already sent an email (`notify=True`), `arq`'s `job_id=f"notify_escalation:{ticket_id}"` automatically deduplicates it; if the first request had `notify=False`, this follow-up sends the single alert with the visitor's contact info.

---

## 3. Per-IP Hand-off Alert Cooldown (Stops Incognito / Multi-Tab Spam)

**Files:**
- `apps/api/app/settings/platform.py` & `apps/api/.env.example`
- `apps/api/app/api/routes/live_actions.py`
- `apps/api/app/api/routes/chat_public.py` & `apps/api/app/core/chat/service.py` (optional pass-through of `client_ip` into `EscalateToHumanTool` / `EscalationHandler`)
- `apps/api/app/workers/jobs.py` & `apps/api/app/workers/notification_jobs.py`
- `apps/api/app/core/inbox/email_alerts.py`

**Changes:**
1. **Settings** (`platform.py` + `.env.example`, keeping `test_config_drift.py` green):
   - `ESCALATION_ALERTS_IP_LIMIT: int = 2`
   - `ESCALATION_ALERTS_IP_WINDOW_SECONDS: int = 3600` (1 hour)
2. **Privacy-safe IP hashing:**
   - Reuse `rate_limit.client_ip(http_request)` (never duplicate header parsing).
   - Hash the IP with SHA-256 (`hashlib.sha256(f"{agent_id}:{ip}".encode()).hexdigest()[:16]`) so raw visitor IPs are never stored in Redis or job arguments.
   - Pass `client_ip_hash: str | None = None` through `enqueue_escalation_alert(ticket_id, client_ip_hash=...)` → `notify_escalation_job` → `send_escalation_email`.
   - When `client_ip_hash` is `None` (e.g. dashboard Playground / unit tests), skip the IP check cleanly.
3. **Redis cooldown check** (in `email_alerts.py` using `_get_redis()`):
   - Key: `f"{CACHE_VERSION}:alert_ip:{agent_id}:{client_ip_hash}"`
   - Atomic `INCR` + `EXPIRE(..., ESCALATION_ALERTS_IP_WINDOW_SECONDS, nx=True)`.
   - If count `> settings.ESCALATION_ALERTS_IP_LIMIT`, log and return `False` **before** touching the account's daily counter.
   - Fail open (log warning and continue) if Redis is temporarily unreachable, matching `ShortTermMemory` / `rate_limit.py`.

---

## 4. Per-Account Daily Cap by Plan (Protects Resend & Merchant Inbox)

**Files:**
- `apps/api/app/settings/platform.py` & `apps/api/.env.example`
- `apps/api/app/core/inbox/email_alerts.py`

**Changes:**
1. **Settings** (`platform.py` + `.env.example`):
   - `ESCALATION_ALERTS_DAILY_LIMITS: str = "free:10,starter:25,growth:50,pro:100"`
   - Parse using the existing `_parse_plan_multipliers`-style pattern (or a tiny integer parser helper). Unknown/missing plan slugs fall back to the `free` limit (`10`); `internal` (or `BILLING_ENABLED=False`) has no cap (`None`).
2. **Plan lookup:**
   - Reuse `plan_slug_for(db, user.id)` from `app.core.billing.limits`.
3. **Read-before-send, increment-after-send:**
   - Redis key: `f"{CACHE_VERSION}:alert_daily:{user.id}:{utc_now().date().isoformat()}"` (TTL `90000` seconds = 25h).
   - **Before** calling Resend: `GET` the key; if `int(val) >= daily_limit`, log and return `False` (ticket remains in Activity Inbox).
   - **After** Resend returns `2xx`: `INCR` + `EXPIRE(..., 90000, nx=True)`.
   - Failed Resend calls (`4xx`/`5xx`) and IP-blocked spam never consume the merchant's daily allowance.

---

## 5. Verification Plan

1. **Unit tests** (`apps/api/tests/unit/test_escalation_email_alerts.py`):
   - `config_drift`: `test_config_drift.py` passes with all new settings documented in `apps/api/.env.example`.
   - Per-IP cooldown: 1st and 2nd alerts from the same `client_ip_hash` send; 3rd is skipped without incrementing the account's daily counter.
   - Different `client_ip_hash` values are tracked independently.
   - Per-plan daily cap: `free` stops at 10, `starter` at 25, `growth` at 50, `pro` at 100; failed Resend `500` does not increment the daily counter.
   - Offline empty-click gate: `request_a_person` with `support_available=False`, empty `email`, empty `note`, and no prior user message creates the ticket with `notify=False`; submitting contact email afterward enqueues the alert once.
2. **Full checks:**
   - `cd apps/api && uv run pytest tests/unit -q`
   - `cd apps/api && uv run pytest tests/integration tests/contract -q` (if Postgres/Redis are running)

