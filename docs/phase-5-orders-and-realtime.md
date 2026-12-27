# DineOS — Phase 5: Order Management & Real-Time Engine

**Status:** Complete & Verified  
**Migration:** `0006_orders_and_realtime`

## 1. Database Changes (`0006_orders_and_realtime`)

- Extended `orders` with `source`, `priority` (`NORMAL`/`HIGH`/`URGENT`), `assigned_waiter_id`, `cancellation_reason`.
- Extended `order_items` with `served_quantity` (partial serving support).
- Added `order_status_history` (immutable append-only trail of every order state change).

## 2. Real-Time WebSocket Engine

- `app/core/ws_manager.py` manages live channels strictly partitioned by `(restaurant_id, branch_id)`.
- Authenticated endpoint: `WS /api/v1/ws/restaurants/{restaurant_id}/branches/{branch_id}?token=...` verifying JWT, active session, tenant scope, and branch assignment.
- Broadcasts `order.created`, `order.status_changed`, `order.updated`, `order.transferred`, and `service_request.created` (including from public QR ordering and service requests).

## 3. API Endpoints (`/api/v1/restaurants/{restaurant_id}/branches/{branch_id}`)

- `POST /orders`, `GET /orders`, `GET /orders/{order_id}`
- `POST /orders/{order_id}/status` (enforces valid lifecycle transitions + mandatory cancellation reason for `CANCELLED`)
- `POST /orders/{order_id}/assign-waiter`
- `POST /orders/{order_id}/transfer`
- `POST /orders/{order_id}/items/{item_id}/serve` (auto-advances to `SERVED` when all items served)
- `GET /service-requests`, `POST /service-requests/{request_id}/resolve`

## 4. Frontend

- `OrdersBoardPanel` with live WebSocket auto-reconnection (exponential backoff), connection indicator, open customer service requests, status action buttons, and cancellation prompt (Owners/Managers only).
- Integrated into `/owner` (**Live Orders** tab), `/manager`, and `/waiter`.
