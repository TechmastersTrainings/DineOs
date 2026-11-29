# DineOS

**The Operating System for Restaurants.**  
*Every Table. Every Order. One Platform.*

A Product of **Techmasters Innovations Pvt Ltd**.

---

## Overview

DineOS is a multi-tenant, enterprise-ready Restaurant Management SaaS platform connecting customers, waiters, kitchen staff, cashiers, restaurant managers, restaurant owners, and platform administrators in one real-time ecosystem.

## Technology Stack

- **Frontend:** Next.js (App Router), TypeScript, Tailwind CSS, Lucide Icons, TanStack Query, Zustand, React Hook Form, Zod
- **Backend:** Python, FastAPI (Modular Monolith), REST APIs, WebSockets
- **Database:** PostgreSQL, SQLAlchemy 2.x, Alembic
- **Cache & Real-Time:** Redis
- **Object Storage:** Cloudflare R2
- **Payments:** Razorpay (Server-side order creation, signature & idempotent webhook verification, refunds) + Cash/Counter

## Repository Structure

```text
DineOs/
├── apps/
│   ├── web/                 # Next.js App Router frontend (Public, QR, Waiter, KDS, POS, Owner, Super Admin)
│   └── api/                 # FastAPI modular monolith backend + Alembic migrations
├── docs/
│   ├── architecture/        # System architecture, ER diagram, tenant isolation, deployment
│   ├── guides/              # Auth, Cloudflare R2, Razorpay payment guides
│   └── phases/              # Phase completion reports
├── .env.example             # Environment variable reference (never commit real secrets)
├── .gitignore
└── README.md
```

## Documentation

- [System Architecture](docs/architecture/system-architecture.md)
- [Database ER Diagram & Schema](docs/architecture/database-er-diagram.md)
- [Authentication & RBAC Design](docs/guides/authentication.md)
- [Cloudflare R2 Integration Guide](docs/guides/r2-storage.md)
- [Razorpay Payment Architecture](docs/guides/payments.md)
- [Deployment & Environments Guide](docs/architecture/deployment.md)
