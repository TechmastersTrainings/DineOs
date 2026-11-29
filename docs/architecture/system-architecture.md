# DineOS — System Architecture & Multi-Tenant Isolation

**Product:** DineOS — *The Operating System for Restaurants*  
**Company:** Techmasters Innovations Pvt Ltd  
**Phase:** Phase 2 — Architecture & Infrastructure

---

## 1. High-Level Architecture

DineOS uses a **Modular Monolith** backend (FastAPI) paired with a unified **Next.js App Router** frontend, backed by **PostgreSQL**, **Redis**, **Cloudflare R2**, and **Razorpay**.

```mermaid
flowchart LR
    C["Customer QR / Public Web"] --> CF["Cloudflare DNS & WAF"]
    S["Staff / Waiter / KDS / POS / Owner / Admin"] --> CF
    CF --> WEB["Next.js App Router (Vercel)"]
    WEB -->|REST + JWT| API["FastAPI Modular Monolith"]
    WEB <-->|WebSockets| API
    API --> PG[("PostgreSQL + RLS")]
    API <--> RD[("Redis Pub/Sub & Cache")]
    API --> R2["Cloudflare R2 Storage"]
    API <--> RZP["Razorpay API & Webhooks"]
```

---

## 2. Backend Modular Monolith (`apps/api`)

Each domain module owns its routers, schemas (Pydantic v2), services, and SQLAlchemy 2.x models, communicating through explicit service interfaces:

```text
apps/api/
├── alembic/                 # Database migrations
├── app/
│   ├── core/                # Config, DB session, RLS context, Redis, Security/JWT, R2 client, Exceptions
│   ├── modules/
│   │   ├── auth/            # Login, refresh rotation, sessions, RBAC
│   │   ├── platform/        # Super Admin: restaurants, plans, subscriptions, health, audit
│   │   ├── restaurants/     # Restaurant profile, branches, settings, onboarding
│   │   ├── staff/           # Staff accounts, roles, permissions, waiter assignments
│   │   ├── tables/          # Dining tables, QR tokens, table sessions
│   │   ├── menu/            # Categories, items, variants, modifiers
│   │   ├── orders/          # Orders, order items, status history, idempotency
│   │   ├── kitchen/         # Kitchen stations, KDS tickets, prep timers
│   │   ├── service/         # Waiter calls, service requests, bill requests
│   │   ├── billing/         # Invoices, Razorpay, cash/counter, refunds, reconciliation
│   │   ├── analytics/       # Owner KPIs, sales/product/staff reports, exports
│   │   ├── reviews/         # Customer feedback & ratings
│   │   └── realtime/        # WebSocket manager + Redis Pub/Sub bridge
│   └── main.py              # FastAPI app factory, middleware, router registration
└── tests/
```

---

## 3. Frontend Architecture (`apps/web`)

Next.js App Router with route groups isolating each portal's layout while sharing the DineOS warm-neutral design system:

```text
apps/web/src/
├── app/
│   ├── (public)/            # Home, Features, Solutions, Pricing, About, Contact, Login, Get Started, Legal
│   ├── (customer)/t/[token]/# Mobile-first QR Menu, Cart, Order Tracker, Pay, Feedback
│   ├── (staff)/waiter/      # Touch-friendly Waiter Portal
│   ├── (staff)/kds/         # High-contrast Kitchen Display System
│   ├── (staff)/pos/         # Cashier & POS Billing
│   ├── (owner)/dashboard/   # Owner & Manager Dashboard + Table/QR/Menu/Staff/Analytics
│   └── (admin)/admin/       # Platform Super Admin Portal
├── components/              # Shared Design System primitives (Button, Card, Badge, Table, States)
├── lib/                     # API client (fetch + refresh), WS client, Zod schemas, formatters
└── stores/                  # Zustand stores (auth, cart, active KDS/POS state)
```

---

## 4. Multi-Tenant Isolation Strategy

DineOS enforces **defense-in-depth** tenant isolation across four layers:

1. **JWT & Session Binding:** Authenticated tokens carry `user_id`, `role`, `restaurant_id` (nullable only for Super Admin), and `branch_ids`. Client-supplied `restaurant_id` headers/body fields are **ignored or rejected** if they mismatch token authorization.
2. **FastAPI Dependency Guards (`TenantContext`):** Every tenant-scoped route injects `TenantContext`, which verifies active restaurant status, branch membership, and RBAC permission before executing any query.
3. **PostgreSQL Row-Level Security (RLS):** At the start of each DB transaction, the session sets `SET LOCAL app.current_restaurant_id = '<uuid>'`. RLS policies on tenant tables enforce `restaurant_id = current_setting('app.current_restaurant_id', true)::uuid`.
4. **Channel & Storage Isolation:**
   - **WebSockets / Redis:** Channels are strictly namespaced `tenant:{restaurant_id}:branch:{branch_id}:kds|waiter|table:{session_id}`.
   - **Cloudflare R2:** Object keys are strictly prefixed `restaurants/{restaurant_id}/...` and validated server-side before issuing signed URLs.

---

## 5. Real-Time WebSocket & Reconnection Architecture

- **Publish:** Any state change (new order, KDS status change, waiter call, bill request, payment settled) commits to PostgreSQL first, then publishes a typed JSON event to Redis Pub/Sub.
- **Broadcast:** FastAPI WebSocket workers subscribe to Redis channels and push to connected KDS, Waiter, POS, and Customer clients.
- **Zero-Loss Reconnection:** Every client tracks `last_event_timestamp` / `order_updated_at`. On reconnect or browser refresh, the client immediately calls the REST catch-up endpoint (`GET /kds/tickets?since=...`) to synchronize full state from PostgreSQL.
