# DineOS — Phase 1: Authentication & Access Control

**Status:** Complete & Verified  
**Locked Portals:** `OWNER`, `MANAGER`, `WAITER`, `SUPER_ADMIN`  
**No extra login portals** (cashier, kitchen, accountant, and inventory are modules inside the four approved portals).

## 1. Database Schema (`0002_auth_and_access_control`)

- `restaurants` — minimal tenant anchor (expanded in Phase 2)
- `branches` — minimal branch anchor belonging to one restaurant (expanded in Phase 2)
- `users` — Argon2id password hashes, strict DB check constraint (`SUPER_ADMIN` has `restaurant_id IS NULL`; all restaurant roles require `restaurant_id IS NOT NULL`), failed login counter, lockout timestamp
- `user_branch_assignments` — branch-level access mapping within a restaurant
- `user_sessions` — SHA-256 hashed refresh tokens, `token_family_id` for rotation and replay/reuse detection
- `password_reset_tokens` — single-use SHA-256 hashed reset tokens with expiry
- `login_history` — immutable log of all sign-in attempts and failure reasons
- `audit_logs` — immutable audit trail for sensitive operations

## 2. Backend Security Controls

- **Password hashing:** Argon2id via `pwdlib[argon2]`.
- **Tokens:** Short-lived JWT access tokens (15m) + HttpOnly `SameSite=Lax` rotating refresh tokens (7d).
- **Reuse detection:** Replaying an already-rotated refresh token revokes the entire `token_family_id`.
- **Rate limiting:** Sliding-window rate limiter on login, refresh, forgot-password, and reset-password (Redis-backed with safe in-memory fallback).
- **Brute-force protection:** 5 failed attempts lock the account for 15 minutes.
- **RBAC & tenant isolation:** Every protected endpoint verifies JWT, active user, unrevoked session, role hierarchy, restaurant isolation, and branch assignments on the backend.
- **Account suspension:** Immediately revokes all active sessions for the target user.

## 3. API Endpoints (`/api/v1`)

### Authentication
- `POST /api/v1/auth/login`
- `POST /api/v1/auth/refresh`
- `POST /api/v1/auth/logout`
- `POST /api/v1/auth/forgot-password`
- `POST /api/v1/auth/reset-password`
- `GET /api/v1/auth/me`
- `GET /api/v1/auth/sessions`
- `DELETE /api/v1/auth/sessions/{session_id}`
- `GET /api/v1/auth/login-history`

### Users & Access Control
- `POST /api/v1/users`
- `GET /api/v1/users`
- `GET /api/v1/users/{user_id}`
- `PATCH /api/v1/users/{user_id}`
- `POST /api/v1/users/{user_id}/activate`
- `POST /api/v1/users/{user_id}/suspend`

## 4. Frontend Portals

- `/login` — bright-mode sign-in with portal context selector (`OWNER`, `MANAGER`, `WAITER`, `SUPER_ADMIN`)
- `/forgot-password` — non-enumerating password reset request form
- `/reset-password` — token-based password reset form with strength guidance
- `/owner`, `/manager`, `/waiter`, `/admin` — role-guarded bright-mode portal shells with session management, login history, and scoped account management (access tokens kept in memory only, never `localStorage`).
