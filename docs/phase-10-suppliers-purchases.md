# DineOS — Phase 10: Suppliers & Purchase Management

**Status:** Complete & Verified  
**Migration:** `0010_suppliers_and_purchases`

## 1. Database Schema (`0010_suppliers_and_purchases`)

- `suppliers` — contact details, GSTIN, address, active state.
- `purchase_orders` & `purchase_order_items` — `PENDING_APPROVAL` → `APPROVED` → `RECEIVED`, `payment_status` (`UNPAID`/`PARTIAL`/`PAID`), GRN invoice reference.

## 2. API Endpoints (`/api/v1`)

- `POST/GET /restaurants/{restaurant_id}/suppliers`
- `POST/GET /restaurants/{restaurant_id}/branches/{branch_id}/purchases`
- `POST .../purchases/{po_id}/approve`
- `POST .../purchases/{po_id}/receive` (GRN: transactionally updates `Ingredient.current_stock`, `unit_cost`, and writes immutable `STOCK_IN` movement)
- `POST .../purchases/{po_id}/pay`
- `GET .../purchases/suggestions` (auto-calculated reorder quantities for low-stock ingredients)
