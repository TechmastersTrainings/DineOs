# DineOS — Phase 12: Finance & Expense Management

**Status:** Complete & Verified  
**Migration:** `0012_finance_and_expenses`

## 1. Database Schema (`0012_finance_and_expenses`)

- `expenses` — branch-scoped operating expense records (`RENT`, `ELECTRICITY`, `SALARIES`, `PURCHASES`, `MAINTENANCE`, `MARKETING`, `OTHER`). Never silently deleted.

## 2. API Endpoints (`/api/v1/restaurants/{restaurant_id}/branches/{branch_id}/finance`)

- `POST/GET /expenses` — Owner/Manager (`WAITER` receives `403`).
- `GET /summary` — Owner/Super Admin only (`WAITER` and `MANAGER` receive `403`); separates `gross_revenue`, `discounts_total`, `refunds_total`, `net_revenue`, `tax_cgst`, `tax_sgst`, `tax_total`, `purchase_spend`, `operating_expenses`, `expenses_by_category`, `estimated_gross_profit`, `estimated_net_profit`, and `payment_breakdown`.
