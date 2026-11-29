# DineOS Backend (`apps/api`)

FastAPI Modular Monolith (Python 3.12+, SQLAlchemy 2.x, Alembic, PostgreSQL + RLS, Redis, WebSockets, Cloudflare R2, Razorpay).

Modules to be initialized in Phase 3+:
- `app/core/` — Config, DB, RLS context, Redis, JWT/Security, R2, Exceptions
- `app/modules/` — `auth`, `platform`, `restaurants`, `staff`, `tables`, `menu`, `orders`, `kitchen`, `service`, `billing`, `analytics`, `reviews`, `realtime`
