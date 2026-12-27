# DineOS — Phase 6: Kitchen Display System (KDS)

**Status:** Complete & Verified  
**Migration:** `0007_kitchen_display_system`  
**Portal Placement:** Inside `/owner` (**Kitchen (KDS)** tab) and `/manager` (top-level **Kitchen Display**) — strictly **no separate kitchen login portal**.

## 1. Database Changes (`0007_kitchen_display_system`)

- `orders.prep_started_at` — set on KDS accept / first item start for cooking timer & delay alerts.
- `orders.ready_at` — set automatically when all items are marked `READY` for prep-time analytics.
- `order_items.station` — preparation station (`HOT`, `COLD`, `GRILL`, `BAR`, `DESSERT`, `PACKING`).
- `order_items.prep_status` — item-level preparation state (`PENDING`, `PREPARING`, `READY`).

## 2. API Endpoints (`/api/v1/restaurants/{restaurant_id}/branches/{branch_id}/kds`)

Restricted to `OWNER`, `MANAGER`, and `SUPER_ADMIN` (`WAITER` receives `403`):
- `GET /queue?station=` — priority-sorted (`URGENT` → `HIGH` → `NORMAL`) FIFO queue with live elapsed minutes & delay flags.
- `POST /orders/{order_id}/accept` — accepts `PENDING` order, starts timer, appends `order_status_history`, broadcasts WebSocket event.
- `POST /orders/{order_id}/items/{item_id}/status` — updates station & item status; auto-advances order to `PREPARING` and `READY`.
- `GET /performance` — live queue count, delayed order count, ready/completed count, average prep minutes, and station load.

## 3. Frontend

- Bright-mode, logo-orange (`#F05400`) `KdsPanel` with live WebSocket auto-reconnection, station filter buttons, 15-second cooking timer ticks, delay alerts (15m threshold), item-level **Start** / **Ready** actions, and performance KPI cards.
