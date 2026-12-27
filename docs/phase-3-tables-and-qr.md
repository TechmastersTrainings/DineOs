# DineOS — Phase 3: Table & QR Management + Self-Service Onboarding

**Status:** Complete & Verified  
**Migration:** `0004_tables_and_qr`

## 1. Self-Service Restaurant Onboarding

- `POST /api/v1/auth/onboard-restaurant` atomically creates:
  1. `Restaurant`
  2. Default `MAIN` branch
  3. Argon2id-hashed `OWNER` account
  4. `UserBranchAssignment`
  5. Initial rotating session (HttpOnly cookie + JWT) & immutable `audit_logs` record
- Frontend route: `/onboard` (linked from `/` and `/login`).

## 2. Database Schema (`0004_tables_and_qr`)

- `dining_tables` — unique `(branch_id, table_number)`, 256-bit random `qr_token`, `qr_rotated_at`, waiter assignment, merge parent link, locked statuses (`AVAILABLE`, `OCCUPIED`, `RESERVED`, `BILL_REQUESTED`, `PAYMENT_PENDING`, `CLEANING`).
- `table_sessions` — active/closed customer dining sessions with unguessable `session_token`.
- `table_reservations` — reservation anchor (expanded with public booking calendar & deposits in Phase 14).

## 3. API Endpoints (`/api/v1`)

- Staff (`OWNER` / `MANAGER` / scoped `WAITER`):
  - `POST/GET /restaurants/{restaurant_id}/branches/{branch_id}/tables`
  - `PATCH .../tables/{table_id}`
  - `POST .../tables/{table_id}/status`
  - `POST .../tables/{table_id}/assign-waiter`
  - `POST .../tables/{table_id}/rotate-qr`
  - `GET .../tables/{table_id}/qr-pdf` (printable A5 card PDF via `qrcode` + `reportlab`)
  - `POST .../tables/{table_id}/session`, `POST .../tables/{table_id}/close-session`
  - `POST .../tables/{table_id}/merge`, `POST .../tables/{table_id}/split`, `POST .../tables/{table_id}/transfer`
  - `GET/POST .../tables/reservations`
- Public QR (no login required, zero internal database IDs exposed):
  - `GET /api/v1/qr/{qr_token}`
  - `POST /api/v1/qr/{qr_token}/session`

## 4. Frontend

- `/onboard` — self-service restaurant onboarding form
- `/owner`, `/manager` — `Tables & QR` management panel (create, status, copy QR link, PDF download, rotate token)
- `/waiter` — mobile-first table status & QR link panel (restricted from creating/rotating)
- `/qr/[token]` — public table QR session page ready for Phase 4 Digital Menu
