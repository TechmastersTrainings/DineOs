# DineOS — Normalized PostgreSQL Schema & ER Diagram

**Product:** DineOS — *The Operating System for Restaurants*  
**Company:** Techmasters Innovations Pvt Ltd

---

## 1. Schema Standards & Conventions
- **Primary Keys:** `UUID` (`gen_random_uuid()` / UUIDv4/v7) on every table.
- **Tenant Isolation:** `restaurant_id UUID NOT NULL REFERENCES restaurants(id)` on all tenant-owned tables + PostgreSQL Row-Level Security (RLS).
- **Financial Precision:** `NUMERIC(12, 2)` for all monetary amounts, `NUMERIC(5, 2)` for tax/discount percentages. Never `FLOAT`.
- **Timestamps:** `TIMESTAMPTZ` stored strictly in UTC (`created_at`, `updated_at`, `deleted_at` for soft deletion).
- **Immutability:** `payments`, `refunds`, `invoices`, `order_status_history`, and `audit_logs` are append-only; corrections create new compensating records.

---

## 2. Core Entity-Relationship Diagram

```mermaid
erDiagram
    restaurants ||--o{ branches : has
    restaurants ||--o{ subscriptions : subscribes
    subscription_plans ||--o{ subscriptions : defines
    restaurants ||--o{ staff : employs
    users ||--o{ staff : maps_to
    roles ||--o{ staff : assigned
    roles ||--o{ permissions : grants

    branches ||--o{ dining_tables : contains
    dining_tables ||--o{ table_qr_tokens : secures
    dining_tables ||--o{ table_sessions : hosts
    dining_tables ||--o{ waiter_assignments : assigned_to
    staff ||--o{ waiter_assignments : serves

    restaurants ||--o{ menu_categories : organizes
    menu_categories ||--o{ menu_items : contains
    menu_items ||--o{ item_variants : has
    menu_items ||--o{ modifiers : allows

    table_sessions ||--o{ orders : groups
    orders ||--o{ order_items : includes
    orders ||--o{ order_status_history : tracks
    restaurants ||--o{ kitchen_stations : configures
    orders ||--o{ kitchen_tickets : routes
    kitchen_stations ||--o{ kitchen_tickets : receives

    table_sessions ||--o{ service_requests : raises
    table_sessions ||--o{ invoices : bills
    invoices ||--o{ payments : settles
    payments ||--o{ refunds : reverses
    table_sessions ||--o{ reviews : collects

    restaurants ||--o{ inventory : tracks
    inventory ||--o{ stock_movements : logs
    restaurants ||--o{ audit_logs : records
```

---

## 3. Complete Entity Catalog (29 Entities)

| Domain | Tables | Key Constraints & Indexes |
| :--- | :--- | :--- |
| **Platform & SaaS** | `subscription_plans`, `subscriptions`, `restaurants`, `branches`, `audit_logs` | Unique `restaurants.slug`; index `(restaurant_id, created_at DESC)` on `audit_logs` |
| **Identity & RBAC** | `users`, `roles`, `permissions`, `staff`, `waiter_assignments` | Unique `users.email`; unique `(restaurant_id, user_id)` on `staff`; `deleted_at` soft delete |
| **Tables & QR** | `dining_tables`, `table_qr_tokens`, `table_sessions` | Unique `(branch_id, table_number)`; unique `table_qr_tokens.token_hash`; partial unique active `table_sessions` per table |
| **Menu** | `menu_categories`, `menu_items`, `item_variants`, `modifiers` | Indexes on `(restaurant_id, category_id, is_available)`; R2 `image_key` stored as `TEXT` |
| **Orders & Kitchen** | `orders`, `order_items`, `order_status_history`, `kitchen_stations`, `kitchen_tickets` | Unique `(restaurant_id, idempotency_key)` on `orders`; index `(branch_id, status, created_at)` |
| **Service & Feedback** | `service_requests`, `reviews` | Index `(branch_id, status)` on `service_requests`; rating `1..5` check constraint on `reviews` |
| **Billing & Payments** | `invoices`, `payments`, `refunds` | Unique `invoices.invoice_number` per restaurant/FY; unique `payments.razorpay_payment_id` & `idempotency_key` |
| **Future (Phase 8)** | `inventory`, `stock_movements` | Check `quantity >= 0` or movement delta audit |
