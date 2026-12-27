# DineOS — Phase 2: Restaurant & Branch Management

**Status:** Complete & Verified  
**Migration:** `0003_restaurant_branch_mgmt`

## 1. Database Changes

Extended `restaurants` (profile, contact/address, GSTIN & state code, ISO 4217 currency, IANA timezone, service charge, CGST/SGST/IGST, tax-inclusive flag, QR/takeaway/delivery/auto-accept/prefix operating settings) and `branches` (contact, address, locale overrides, seating capacity). Added:
- `branch_business_hours` (Mon–Sun per branch, unique `(branch_id, day_of_week)`)
- `branch_holidays` (specific dates with closed or custom hours)
- `floors` (per branch seating zones for Phase 3 Table & QR management)

All tax and service-charge percentages use `Numeric(5, 2)`. All mutations record immutable `audit_logs`.

## 2. API Endpoints (`/api/v1/restaurants`)

- `POST /restaurants` (`SUPER_ADMIN` onboarding)
- `GET /restaurants`, `GET /restaurants/{restaurant_id}`, `PATCH /restaurants/{restaurant_id}`
- `POST /restaurants/{restaurant_id}/activate`, `/suspend` (`SUPER_ADMIN`)
- `POST /restaurants/{restaurant_id}/branches`, `GET .../branches`, `GET/PATCH .../branches/{branch_id}`
- `GET/PUT .../branches/{branch_id}/hours`
- `GET/POST .../branches/{branch_id}/holidays`, `DELETE .../holidays/{holiday_id}`
- `GET/POST .../branches/{branch_id}/floors`, `PATCH .../floors/{floor_id}`

## 3. Frontend Workspaces

- `/owner` — Tabs for **Restaurant Settings**, **Branches & Floors** (including business hours & holidays), and **Access & Security**.
- `/admin` — Tabs for **Restaurants** (onboarding, UUID reference, activate/suspend) and **Accounts & Security**.
