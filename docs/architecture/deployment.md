# DineOS — Deployment & Environment Architecture

**Product:** DineOS — *The Operating System for Restaurants*  
**Company:** Techmasters Innovations Pvt Ltd

---

## 1. Environments
| Environment | Purpose | Frontend | Backend | Data Layer |
| :--- | :--- | :--- | :--- | :--- |
| **Development** | Local engineering & automated tests | `localhost:3000` (Next.js) | `localhost:8000` (Uvicorn) | Local/Managed Postgres 16 + Redis 7 |
| **Staging** | Pre-release QA, Razorpay test mode, load tests | Vercel Preview | Cloud Container (FastAPI) | Managed Staging Postgres + Redis + R2 |
| **Production** | Commercial multi-tenant live traffic | Vercel Production | Auto-scaled FastAPI + WS | Managed HA Postgres + Redis + R2 + Cloudflare WAF |

## 2. Security & Reliability Controls
- **Edge & DNS:** Cloudflare DNS, SSL/TLS Full (Strict), WAF rate limiting on `/auth/*`, `/public/qr/*`, and `/webhooks/*`.
- **Backups:** Automated daily PostgreSQL snapshots with point-in-time recovery (PITR).
- **Observability:** Structured JSON logs (with `request_id`, `restaurant_id`, `user_id` — zero PII/secrets), health checks (`/health/live`, `/health/ready`), and error tracking.
