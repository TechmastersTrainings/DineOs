# DineOS — Phase 0 Architecture Documentation

**Product:** DineOS (*Run Smarter. Serve Better.*)  
**Company:** Techmasters Innovations  
**Architecture:** Modular Monolith  
**Phase Status:** Phase 0 — Foundation & Architecture

## 1. Monorepo Layout

- `apps/web`: Next.js App Router, TypeScript, Tailwind CSS (Premium Luxury Bright Mode)
- `apps/api`: Python FastAPI modular monolith, SQLAlchemy 2.x (`psycopg` v3), Alembic, Redis
- `packages/shared`: Shared design tokens, role constants, order/table status enums
- `packages/config`: Shared TypeScript base configuration
- `infrastructure`: Optional Docker Compose definition for PostgreSQL 16 and Redis 7
- `docs`: Living phase architecture and verification records
- `scripts`: Local environment sanity scripts

## 2. Locked Technology Rules

- **Strictly prohibited:** Supabase, Firebase, Supabase Auth/DB, Firebase Auth/DB.
- **Strictly locked portals:** `OWNER`, `MANAGER`, `WAITER`, `SUPER_ADMIN` (+ public session-based QR ordering).
- **Design rules:** Bright mode only, no dark mode, no gradients, no pill buttons, no emojis, no images/uploads in current phases, no fake metrics or placeholder content.

## 3. Database & Migration Strategy

- PostgreSQL managed via SQLAlchemy 2.x (`psycopg` v3) with `pool_pre_ping=True`.
- `app/models/base.py` provides:
  - Deterministic `MetaData` constraint naming conventions
  - `UUIDPrimaryKeyMixin` (UUIDv4 keys to avoid sequential ID exposure)
  - `TimestampMixin` (timezone-aware UTC `created_at` / `updated_at`)
- Alembic reads `DATABASE_URL` dynamically from `app.core.config.settings`.
- Initial revision `0001_initial_baseline` establishes the migration pipeline cleanly before Phase 1 introduces auth/tenant tables.

## 4. API & Security Baseline

- REST APIs mounted under `/api/v1/`.
- Health endpoints:
  - `GET /api/v1/health` — fast process liveness probe.
  - `GET /api/v1/health/ready` — verifies PostgreSQL and Redis reachability without exposing credentials (`200` when ready, `503` when degraded).
- Security controls active from Phase 0:
  - Strict env validation (`DEBUG=false` enforced in production; SQLite disallowed in production).
  - Explicit CORS origin allowlist (wildcard `*` rejected on startup).
  - HTTP security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, `Cache-Control: no-store`, `Strict-Transport-Security` over HTTPS) and `X-Request-ID`.
  - Centralized exception handling returning structured JSON errors with no stack trace leaks.
  - OpenAPI/Swagger/ReDoc disabled when `APP_ENV=production`.
