# DineOS — Phase 13: Customer CRM & Loyalty

**Status:** Complete & Verified  
**Migration:** `0013_customer_crm_and_loyalty`

## 1. Database Schema (`0013_customer_crm_and_loyalty`)

- `customers` — data-minimized profiles, explicit `marketing_consent` (defaults to `False`), `consent_updated_at`, unique `referral_code`, `loyalty_points`, `membership_tier`, `visit_count`, `total_spend`.
- `loyalty_transactions` — immutable earn/redeem ledger.
- `customer_complaints` — tracked complaints with resolution notes.

## 2. API Endpoints (`/api/v1/restaurants/{restaurant_id}/crm`)

- `POST/GET /customers` (`?segment=NEW|REPEAT|VIP`)
- `PATCH /customers/{customer_id}/consent`
- `POST/GET /customers/{customer_id}/loyalty`
- `POST/GET /complaints`, `POST /complaints/{complaint_id}/resolve`
