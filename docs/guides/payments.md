# DineOS — Razorpay & POS Payment Architecture

**Product:** DineOS — *The Operating System for Restaurants*  
**Company:** Techmasters Innovations Pvt Ltd

---

## 1. Core Financial Principles
- **Separation of Concerns:** `order_status` (`PENDING`, `ACCEPTED`, `PREPARING`, `READY`, `SERVED`, `CANCELLED`) is strictly independent of `payment_status` (`UNPAID`, `PARTIALLY_PAID`, `PAID`, `REFUNDED`).
- **Server-Side Authority:** Frontend Razorpay checkout callbacks are treated strictly as a *hint* to trigger backend verification—never as proof of payment.
- **Idempotency:** Every payment creation and webhook event uses unique idempotency keys (`razorpay_event_id`, `razorpay_payment_id`) to guarantee zero duplicate charges or double-recorded settlements.

## 2. Razorpay Online Payment Flow
1. **Create Order (`POST /api/v1/billing/invoices/{id}/razorpay-order`):** Backend computes remaining balance from PostgreSQL `invoices` + `payments`, calls Razorpay Orders API (`amount` in paise), and stores a `PENDING` payment attempt.
2. **Verify Callback (`POST /api/v1/billing/razorpay/verify`):** Backend verifies `HMAC-SHA256(razorpay_order_id + "|" + razorpay_payment_id, RAZORPAY_KEY_SECRET)` using constant-time comparison (`hmac.compare_digest`).
3. **Webhook Reconciliation (`POST /api/v1/webhooks/razorpay`):**
   - Verifies `X-Razorpay-Signature` against `RAZORPAY_WEBHOOK_SECRET`.
   - Processes `payment.captured`, `payment.failed`, and `refund.processed` idempotently.
   - Updates `invoices.status` (`PAID` / `PARTIALLY_PAID`) inside a serializable/locked DB transaction and broadcasts `payment.updated` over WebSocket.

## 3. Cash, Counter & Split Payments
- Cashiers can record `CASH` or `CARD_TERMINAL` (counter) payments against an invoice, supporting partial payments and split bills (by item or custom amount).
- Refunds require `billing:refund` permission (`Manager`/`Owner`), trigger Razorpay Refunds API (for online payments) or record a cash refund entry, and write an immutable `refunds` + `audit_logs` record.
