# DineOS — Phase 8: POS, Billing & Payments

**Status:** Complete & Verified  
**Migration:** `0008_pos_billing_and_payments`

## 1. Database Schema (`0008_pos_billing_and_payments`)

- `invoices` — unique per order, immutable-safe tax/discount/service-charge breakdown (`Decimal` `Numeric(12, 2)`), `UNPAID`/`PARTIALLY_PAID`/`PAID`/`REFUNDED`.
- `payments` — unique `transaction_ref` prevents duplicate payments; supports split payments across `CASH`, `UPI`, `CARD` (`MANUAL` / `RAZORPAY` provider field ready for server-side Razorpay verification).
- `refunds` — immutable authorized refund ledger with mandatory reason.
- `cash_closings` — daily cash drawer reconciliation (`expected_cash`, `actual_cash`, `discrepancy`).

## 2. API Endpoints (`/api/v1/restaurants/{restaurant_id}/branches/{branch_id}/billing`)

Strictly restricted to `OWNER`, `MANAGER`, and `SUPER_ADMIN` (`WAITER` receives `403`):
- `POST /invoices`, `GET /invoices`
- `POST /invoices/{invoice_id}/payments` (marks order `COMPLETED` & table `CLEANING` when paid in full)
- `POST /invoices/{invoice_id}/refunds`
- `GET /invoices/{invoice_id}/receipt-pdf` (DineOS logo-orange PDF receipt via `reportlab`)
- `GET /reconciliation`
- `POST /cash-closing`

## 3. Frontend

- `BillingPanel` integrated into `/owner` (**POS & Billing** tab) and `/manager` — strictly hidden from `/waiter`.
