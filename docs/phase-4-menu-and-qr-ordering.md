# DineOS — Phase 4: Digital Menu & Customer QR Ordering

**Status:** Complete & Verified  
**Migration:** `0005_menu_and_qr_ordering`

## 1. Brand Logo Integration

- Official DineOS logo optimized and saved to `apps/web/public/dineos-logo.png` (640×427 trimmed PNG).
- Shared `BrandLogo` component integrated across `/`, `/login`, `/onboard`, `/qr/[token]`, and all four authenticated portal headers, plus set as the site favicon.

## 2. Database Schema (`0005_menu_and_qr_ordering`)

- `menu_categories` — categories & subcategories (`parent_category_id`)
- `menu_items` — text-only dishes (strictly no food images), dietary tags (`VEG`, `NON_VEG`, `JAIN`, `EGG`, `VEGAN`), combo flag, scheduled availability windows
- `menu_item_variants` — portion/style variants with `price_delta`
- `menu_item_addons` — paid modifiers/add-ons
- `orders` & `order_items` — customer QR orders with unique `idempotency_key` per restaurant, immutable item/price snapshots, server-calculated CGST+SGST totals
- `service_requests` — `WAITER`, `WATER`, `BILL` (`BILL` transitions table status to `BILL_REQUESTED`)
- `customer_feedback` — 1–5 rating and comment linked to table session

## 3. API Endpoints (`/api/v1`)

### Staff Menu Management
- `POST/GET /restaurants/{restaurant_id}/menu/categories`
- `POST/GET /restaurants/{restaurant_id}/menu/items`
- `PATCH /restaurants/{restaurant_id}/menu/items/{item_id}`

### Public Customer QR Ordering (No Login Required)
- `GET /qr/{qr_token}/menu`
- `POST /qr/{qr_token}/orders` (idempotent, server-side pricing & tax)
- `GET /qr/{qr_token}/orders`
- `POST /qr/{qr_token}/service-requests`
- `POST /qr/{qr_token}/feedback`

## 4. Frontend

- **Owner Portal (`/owner`):** New **Digital Menu** tab for categories, text-only dishes, dietary tags, combos, and availability toggles.
- **Customer QR Page (`/qr/[token]`):** Mobile-first menu browsing, cart, special instructions, order placement, live order list, waiter/water/bill requests, and feedback form.
