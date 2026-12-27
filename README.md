# DineOS

**Run Smarter. Serve Better.**  
Multi-tenant Restaurant Management Operating System by **Techmasters Innovations**.

## Architecture

- **Frontend (`apps/web`):** Next.js App Router, TypeScript, Tailwind CSS (Bright Mode), Lucide Icons
- **Backend (`apps/api`):** Python, FastAPI (Modular Monolith), SQLAlchemy 2.x (`psycopg` v3), Alembic, Redis
- **Shared (`packages/shared`, `packages/config`):** Design tokens, locked role/status enums, TS config
- **Prohibited:** Supabase and Firebase are strictly excluded.

## Local Setup (Phase 0)

### 1. Environment files
Copy example env files (never commit real secrets):
```bash
cp apps/api/.env.example apps/api/.env
cp apps/web/.env.example apps/web/.env.local
```

### 2. Backend (`apps/api`)
```bash
cd apps/api
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --reload --port 8000
```

Run tests and lint:
```bash
npm run test:api
npm run lint:api
```

### 3. Frontend (`apps/web`)
```bash
npm install
npm run dev:web
```

Run verification:
```bash
npm run typecheck:web
npm run lint:web
npm run build:web
```

### 4. PostgreSQL & Redis
- Start **Postgres.app** (or run `docker compose -f infrastructure/docker-compose.yml up -d`).
- Install/start Redis (`brew install redis && brew services start redis`) when needed for caching, rate limiting, and Celery workers.
- Health checks: `GET http://localhost:8000/api/v1/health` and `GET http://localhost:8000/api/v1/health/ready`.
