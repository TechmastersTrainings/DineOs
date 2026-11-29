# DineOS — Authentication, Session & RBAC Design

**Product:** DineOS — *The Operating System for Restaurants*  
**Company:** Techmasters Innovations Pvt Ltd

---

## 1. Staff, Owner & Super Admin Authentication
- **Password Hashing:** `Argon2id` (via `passlib` / `argon2-cffi`) with per-user salt.
- **Token Strategy:**
  - **Access Token (JWT):** Short-lived (`15 minutes`), signed with `HS256`/`EdDSA`, carrying `sub` (`user_id`), `role`, `restaurant_id`, `branch_ids`, and `jti`.
  - **Refresh Token:** Long-lived (`7 days`), cryptographically random opaque token stored hashed (`SHA-256`) in Redis/PostgreSQL, delivered in an `HttpOnly`, `Secure`, `SameSite=Lax` cookie.
  - **Rotation & Reuse Detection:** Every refresh rotates the token; reuse of a rotated token revokes the entire token family immediately.

## 2. Customer QR Session Security
- Customers do not create accounts to dine in.
- Scanning a table QR hits `GET /api/v1/public/qr/{token}`:
  1. Backend hashes/verifies the signed `qr_token` against `table_qr_tokens` (`is_active = true`, `dining_table.is_active = true`).
  2. Resolves `restaurant_id`, `branch_id`, `table_id`.
  3. Joins an existing `OPEN` `table_session` or creates a new one, returning a scoped **Table Session Token** (bound to `session_id` + `restaurant_id`) for placing orders, calling waiters, and viewing session status.
- Regenerating a table's QR code immediately sets `is_active = false` on the old `table_qr_tokens` row, blocking stale QR scans.

## 3. Backend-Enforced RBAC & Super Admin Boundary
- Every protected endpoint declares required permissions (e.g., `orders:write`, `billing:refund`, `menu:manage`).
- **Tenant Ownership Check:** Non-Super-Admin requests must match `token.restaurant_id` and authorized `branch_ids`.
- **Super Admin Privacy Boundary:** Platform Super Admins have `restaurant_id = NULL` and can manage restaurant lifecycle, plans, health, and platform metrics, but **cannot** query private customer PII or restaurant payment credentials without an explicit, time-bound, audited support-access grant.
