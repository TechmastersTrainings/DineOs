# DineOS — Phase 15: Reports & Analytics

**Status:** Complete & Verified  
**Schema:** Builds directly on `0014_reservations_expanded (head)` — no extra migration needed.

## 1. API Endpoints (`/api/v1/restaurants/{restaurant_id}/reports`)

Strictly restricted to `OWNER` and `SUPER_ADMIN`:
- `GET /sales?branch_id=` — returns real DB metrics: total/completed/cancelled orders, gross/net revenue, average order value (AOV), table occupancy %, total/repeat customers, best-selling & slow-moving items, peak hours, and branch comparisons.
- `GET /sales/export-csv?branch_id=` — downloadable CSV export with formula-injection neutralization (prefixes leading `=`, `+`, `-`, `@`, `\t`, `\r` with `'`).
