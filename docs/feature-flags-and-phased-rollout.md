# Feature Flags & Phased Rollout Plan (DineOS)

This document explains how to plan, design, and implement **controlled feature releases** in DineOS so any new feature can be rolled out in stages:

1. **Off** — hidden from everyone
2. **Internal / Testing** — enabled only for specific test restaurants or user emails
3. **Beta / Gradual Rollout** — enabled for a selected group or percentage of restaurants (e.g., 10% → 25% → 50%)
4. **Full Release (GA)** — enabled for 100% of restaurants (with an instant **kill switch** to turn it off without redeploying)

---

## 1. Core Concept

Instead of shipping a new feature to all restaurants the moment code is deployed, wrap the feature behind a **Feature Flag** managed from the **Super Admin Console (`/admin`)**.

- Code is deployed once to Vercel and Render with the flag **OFF**.
- Super Admin clicks a stage/toggle button to release it step by step.
- If a bug appears in production, Super Admin flips the toggle **OFF** immediately — no code rollback or redeploy needed.

---

## 2. Database Design (PostgreSQL / Neon)

Add two small tables via an Alembic migration:

### `feature_flags`
Stores the global definition and rollout stage for each feature.

| Column | Type | Purpose |
| --- | --- | --- |
| `id` | `UUID` (PK) | Unique flag ID |
| `key` | `VARCHAR(80)` (Unique) | Code key, e.g., `kds_sla_alerts`, `ai_menu_helper`, `auto_86_sync` |
| `name` | `VARCHAR(120)` | Human-readable name shown in `/admin` |
| `description` | `TEXT` | What the feature does |
| `stage` | `VARCHAR(24)` | `OFF` \| `INTERNAL` \| `BETA` \| `PERCENTAGE` \| `FULL` |
| `rollout_percent` | `INTEGER` | `0`–`100` (used when `stage = PERCENTAGE`) |
| `is_kill_switched` | `BOOLEAN` | Emergency override — forces feature OFF immediately |
| `owner_email` | `VARCHAR(255)` | Person responsible for the rollout |
| `updated_at` | `TIMESTAMPTZ` | Last changed timestamp |

### `feature_flag_targets`
Overrides for specific restaurants or users (used for testing & pilot groups).

| Column | Type | Purpose |
| --- | --- | --- |
| `id` | `UUID` (PK) | Unique override ID |
| `flag_id` | `UUID` (FK → `feature_flags.id`) | Flag being targeted |
| `target_type` | `VARCHAR(16)` | `RESTAURANT` \| `USER` \| `ROLE` |
| `target_value` | `VARCHAR(120)` | Restaurant UUID, User UUID/email, or role name (`OWNER`, `MANAGER`, `WAITER`) |
| `cohort` | `VARCHAR(24)` | `TESTER` \| `BETA` \| `BLOCKED` |
| `enabled` | `BOOLEAN` | Explicit allow (`true`) or deny (`false`) |
| `created_at` | `TIMESTAMPTZ` | When added |

*(Optional)* Log every flag change in the existing `audit_logs` table so you always know **who** enabled/disabled a feature and **when**.

---

## 3. Evaluation Order (How DineOS Decides ON vs. OFF)

Every check for `(flag_key, user, restaurant_id)` follows this strict priority order:

1. **Kill Switch Check:** If `is_kill_switched = true` → return `false`.
2. **Global Stage `OFF`:** If `stage = OFF` → return `false`.
3. **Explicit User Override:** If a `USER` row exists in `feature_flag_targets` → return its `enabled` value.
4. **Explicit Restaurant Override:** If a `RESTAURANT` row exists → return its `enabled` value.
5. **Role Override:** If a `ROLE` row exists → return its `enabled` value.
6. **Stage Check:**
   - `FULL` → return `true`.
   - `INTERNAL` → return `false` (only explicit `TESTER` targets matched above get access).
   - `BETA` → return `false` (only explicit `BETA` / `TESTER` targets matched above get access).
   - `PERCENTAGE` → compute a **deterministic hash** of `f"{flag_key}:{restaurant_id}" % 100`.
     - If `bucket < rollout_percent` → return `true`, else `false`.
     - Deterministic hashing guarantees a restaurant never flickers ON/OFF across refreshes.

---

## 4. Caching & Speed (Upstash Redis)

To avoid hitting PostgreSQL on every request:

- Cache flag definitions + targets in Redis under `ff:all` with a short TTL (e.g., **60 seconds**).
- Whenever Super Admin creates, toggles, or updates a flag or target, **immediately delete `ff:all`** so the change takes effect within seconds.
- On the frontend, fetch the evaluated boolean map once per session (`GET /api/v1/features/me`) and store it in React context (refresh on focus or after login).

---

## 5. Backend API Endpoints (FastAPI)

Create a new module `apps/api/app/modules/feature_flags/`:

### Public / Authenticated Runtime Endpoint
- `GET /api/v1/features/me`
  - Returns `{ "kds_sla_alerts": true, "ai_menu_helper": false, ... }` evaluated for the logged-in user and their `restaurant_id`.
- `GET /api/v1/features/qr/{qr_token}`
  - Returns public QR-relevant flags for that restaurant's diners (e.g., `ai_menu_helper`).

### Super Admin Management Endpoints (`SUPER_ADMIN` only)
- `GET /api/v1/admin/feature-flags` — list all flags, stages, and target counts
- `POST /api/v1/admin/feature-flags` — create a new flag (defaults to `OFF`)
- `PATCH /api/v1/admin/feature-flags/{flag_id}` — update `stage`, `rollout_percent`, or `is_kill_switched`
- `POST /api/v1/admin/feature-flags/{flag_id}/targets` — add a test restaurant, beta group, or user email
- `DELETE /api/v1/admin/feature-flags/{flag_id}/targets/{target_id}` — remove an override

### Backend Enforcement (Security Rule)
Always guard **both** frontend UI and backend API endpoints for sensitive/new features:

```python
if not is_feature_enabled(db, "auto_86_sync", restaurant_id=restaurant_id, user=current):
    raise AppError(
        message="This feature is not enabled for your restaurant yet.",
        status_code=403,
        code="FEATURE_NOT_ENABLED",
    )
```

---

## 6. Frontend Integration (Next.js)

### Feature Flag Context & Helper
- Add a lightweight `FeatureFlagsProvider` wrapping the app (or inside `AuthProvider`).
- Expose a simple hook:
  ```tsx
  const { isEnabled } = useFeatureFlags();
  if (!isEnabled("eod_summary")) return null;
  ```

### Super Admin Console UI (`/admin`)
Follow the existing **sharp-edge small square card + modal** design system:

- Add a **Feature Rollouts** square card inside `/admin`.
- Inside the modal, each feature flag displays as a small square card with:
  - Feature name & key
  - Current stage badge (`OFF` / `INTERNAL` / `BETA` / `PERCENTAGE` / `FULL`)
  - Percentage badge (e.g., `25%`) when in gradual rollout
- Clicking a flag card opens its control modal with:
  - **One-tap Stage Buttons:** `Off` → `Testing` → `Beta` → `10%` → `50%` → `Full Release`
  - **Emergency Kill Switch** button
  - **Target Testers List:** add/remove restaurant IDs, user emails, or roles tagged as `TESTER`, `BETA`, or `BLOCKED`
  - **Recent Audit Log** showing who changed the stage and when

---

## 7. Recommended Rollout Workflow

Use this exact checklist every time you ship a major feature:

| Step | Stage | Audience | Exit Criteria |
| --- | --- | --- | --- |
| 1 | `OFF` | Nobody | Code deployed safely to Vercel & Render |
| 2 | `INTERNAL` | Your own test restaurant & team emails | Core flow verified with zero errors |
| 3 | `BETA` | 2–5 trusted partner restaurants | 48–72 hours of real usage + positive feedback |
| 4 | `PERCENTAGE` (25% → 50%) | Subset of all restaurants | Error rates & API latency stay normal |
| 5 | `FULL` | 100% of restaurants | Stable across all tenants |
| 6 | Cleanup | Remove flag check after 2–4 weeks | Keeps codebase clean and simple |

---

## 8. Suggested First Flags for DineOS

Once implemented, these existing/upcoming features are great candidates to manage via flags:

- `ai_menu_helper` — AI dish suggestions inside the QR diner portal
- `menu_photo_scanner` — Gemini photo-to-menu extraction
- `auto_86_sync` — Automatic disabling of sold-out dishes from recipe stock
- `kds_sla_alerts` — Kitchen delay escalation alerts
- `eod_whatsapp_summary` — End-of-day owner WhatsApp digest
- `whatsapp_auto_delivery` — Upcoming WhatsApp Business API zero-tap receipts
- `razorpay_live_billing` — Upcoming online payment checkout

---

## 9. Best Practices & Guardrails

- **Default to `OFF`** for every new flag so deployments never accidentally expose unfinished work.
- **Never delete data** when turning a flag `OFF` — only hide UI and block new calls to the endpoint.
- **Keep flags temporary** — after a feature stays at `FULL` for a few weeks, remove the flag check during cleanup.
- **Audit every toggle** — record `actor_user_id`, old stage, new stage, and timestamp in `audit_logs`.
- **Keep fallback UI clean** — if a flag is `OFF`, hide the card/button cleanly rather than showing broken placeholders.
