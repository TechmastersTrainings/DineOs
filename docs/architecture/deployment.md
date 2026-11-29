# DineOS — Deployment & Environment Architecture

**Product:** DineOS — *The Operating System for Restaurants*  
**Company:** Techmasters Innovations Pvt Ltd

---

## 1. Environments
| Environment | Purpose | Frontend | Backend | Data Layer |
| :--- | :--- | :--- | :--- | :--- |
| **Development** | Local engineering & automated tests | `localhost:3000` (Next.js) | `localhost:8000` (Uvicorn) | SQLite Dev / Postgres 16 |
| **Production** | Commercial multi-tenant live traffic | Vercel (`apps/web`) | Render (`apps/api`) | Render Managed PostgreSQL |

---

## 2. Deploy Backend on Render (`render.yaml`)
1. Log in to **Render** -> **New** -> **Blueprint** -> Connect `TechmastersTrainings/DineOs`.
2. Render automatically provisions `dineos-db` (PostgreSQL) and `dineos-api` (FastAPI) using [render.yaml](../../render.yaml).
3. After **Vercel** deploys, update `CORS_ORIGINS` on `dineos-api` to your live Vercel URL (e.g., `https://dineos.vercel.app`).
4. Verify health at `https://your-render-service.onrender.com/health/live`.

## 3. Deploy Frontend on Vercel (`apps/web`)
1. Log in to **Vercel** -> **Add New Project** -> Import `TechmastersTrainings/DineOs`.
2. Set **Root Directory** to `apps/web` (Framework: Next.js).
3. Add Environment Variables:
   - `NEXT_PUBLIC_API_URL` = `https://your-render-service.onrender.com/api/v1`
   - `NEXT_PUBLIC_WS_URL` = `wss://your-render-service.onrender.com/ws`
4. Click **Deploy**.
