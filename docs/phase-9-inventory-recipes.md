# DineOS — Phase 9: Inventory & Recipe Management

**Status:** Complete & Verified  
**Migration:** `0009_inventory_and_recipes`

## 1. Database Schema (`0009_inventory_and_recipes`)

- `ingredients` — per-branch stock, unit, category, `min_stock_level`, `unit_cost`, `expiry_date`.
- `stock_movements` — immutable append-only ledger (`STOCK_IN`, `STOCK_OUT`, `ORDER_DEDUCTION`, `WASTAGE`, `ADJUSTMENT`, `PHYSICAL_COUNT`, `TRANSFER_IN`, `TRANSFER_OUT`).
- `recipe_ingredients` — maps `menu_item_id` → `ingredient_id` + `quantity_per_unit`.

## 2. API Endpoints (`/api/v1/restaurants/{restaurant_id}/branches/{branch_id}/inventory`)

- `POST/GET /ingredients` (`?low_stock_only=true`)
- `POST /ingredients/{ingredient_id}/movements`
- `GET /movements`
- `POST /recipes`
- `POST /deduct-order/{order_id}` (transactional recipe deduction)
- `POST /ingredients/{ingredient_id}/transfer` (branch-to-branch stock transfer)
- `GET /valuation`

## 3. Frontend

- `InventoryPanel` integrated inside `/owner` (**Inventory** tab) with low-stock badges, valuation KPIs, restock & wastage actions.
