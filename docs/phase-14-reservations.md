# DineOS — Phase 14: Reservation Management

**Status:** Complete & Verified  
**Migration:** `0014_reservations_expanded`

## 1. Database Changes (`0014_reservations_expanded`)

Extended `table_reservations` with `confirmation_code` (`RES-XXXXXX`), `deposit_amount` (`Numeric(12, 2)`), and `is_waitlist`.

## 2. API Endpoints (`/api/v1`)

- Staff (`OWNER`/`MANAGER`):
  - `POST/GET /restaurants/{restaurant_id}/branches/{branch_id}/reservations`
  - `POST .../reservations/{reservation_id}/status` (`PENDING`, `CONFIRMED`, `SEATED`, `CANCELLED`, `NO_SHOW`, `WAITLIST` — updates table status automatically)
- Public (rate-limited, consent required):
  - `POST /public/restaurants/{restaurant_slug}/reservations` (auto-confirms available table or places guest on `WAITLIST`)
