# Deploying DineOS (Render Backend + Vercel Frontend)

## 1. Push Code to GitHub
Before deploying, ensure `.env`, `.env.local`, and `node_modules` are NOT committed (already gitignored).

```bash
git add .
git status
git commit -m "DineOS production deployment setup"
git push -u origin main
```

## 2. Deploy Backend (`apps/api`) on Render
1. Go to [Render Dashboard](https://dashboard.render.com/) → **New → Blueprint** (or **New → Web Service**).
2. Connect your GitHub repo. Render automatically reads [`render.yaml`](../render.yaml).
3. Fill in the 3 secret environment variables (`sync: false`):
   - `DATABASE_URL` — your **rotated** Neon PostgreSQL URL (`postgresql+psycopg://...`)
   - `REDIS_URL` — your **rotated** Upstash Redis TLS URL (`rediss://...`)
   - `CORS_ORIGINS` — your Vercel frontend URL, e.g. `https://dineos.vercel.app` (no trailing slash, no `*`)
4. `JWT_SECRET_KEY` is auto-generated securely by Render.
5. `startCommand` runs `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
6. Once live, verify: `https://<your-render-service>.onrender.com/api/v1/health/ready`.

## 3. Deploy Frontend (`apps/web`) on Vercel
1. Go to [Vercel Dashboard](https://vercel.com/new) → **Import Project**.
2. Select your GitHub repo.
3. Set **Root Directory** to `apps/web`. Vercel picks up [`apps/web/vercel.json`](../apps/web/vercel.json).
4. Add environment variables:
   - `NEXT_PUBLIC_API_URL` = `https://<your-render-service>.onrender.com/api/v1`
   - `NEXT_PUBLIC_SUPPORT_EMAIL` = `support@techmasters.in` (or your real support email)
5. Click **Deploy**.
6. Copy your final Vercel domain (e.g. `https://your-app.vercel.app`) back into Render's `CORS_ORIGINS` and redeploy Render if needed.

## 4. Production Checklist
- [ ] Rotate the **Neon PostgreSQL password** and **Upstash Redis token** previously shared in chat.
- [ ] Replace placeholder phone `+91 80000 00000` in `apps/web/src/components/legal/site-footer.tsx`.
- [ ] Set a strong production password for `techmastersinnovations@gmail.com` (`SUPER_ADMIN`).
- [ ] Confirm `/api/v1/health/ready` returns `database: connected` and `redis: connected`.
- [ ] Note on cross-origin cookies: if Vercel and Render are on different domains, browsers may restrict `HttpOnly` refresh cookies (`SameSite=Lax`). For seamless refresh tokens in production, map a custom subdomain (e.g., `app.yourdomain.com` on Vercel and `api.yourdomain.com` on Render).
Access to fetch at 'https://dineos-1-nd1v.onrender.com/api/v1/auth/refresh' from origin 'https://web-mu-sandy-78.vercel.app' has been blocked by CORS policy: No 'Access-Control-Allow-Origin' header is present on the requested resource.
dineos-1-nd1v.onrender.com/api/v1/auth/refresh:1  Failed to load resource: net::ERR_FAILED