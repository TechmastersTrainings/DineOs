# DineOS — Phase 7: Waiter Operations (Mobile-First)

**Status:** Complete & Verified  
**Schema:** Builds directly on `0007_kitchen_display_system (head)` — no extra migration required.

## 1. Backend API (`/api/v1/restaurants/{restaurant_id}/branches/{branch_id}/waiter`)

- `GET /summary` — live daily activity counts (assigned tables, available tables, active orders, ready to serve, open service requests, served count, average service minutes).
- `GET /my-tables` — tables explicitly assigned to the signed-in waiter.
- `POST /orders/{order_id}/add-items` — adds items to an open order, recalculates server-side subtotal/tax/total, logs audit record, broadcasts WebSocket `order.updated`.
- `POST /tables/{table_id}/request-bill` — updates table status to `BILL_REQUESTED`, creates an open `BILL` service request, broadcasts WebSocket `service_request.created`.

## 2. Frontend (`/waiter`)

- Mobile-first logo-orange (`#F05400`) `WaiterWorkspace` with touch-friendly `44px` tabs (**Live Orders**, **Tables**, **Activity**), KPI strip, assigned-tables quick **Bill** button, and restricted access (no financial reports, salaries, or owner settings).
