# Phase 18 — AI Business Assistant

## Objective
Provide a permission-scoped, tenant-isolated, strictly read-only **AI Business Assistant** for restaurant owners and managers that answers natural-language questions over **real authorized database records** while clearly distinguishing actual metrics from predictions/recommendations.

## Key Features
- **Grounded, Zero-Hallucination Q&A**: Deterministic intent routing backed directly by SQLAlchemy queries over `invoices`, `customer_orders`, `customer_order_items`, `ingredients`, `expense_entries`, and `branches`.
- **Actual vs. Recommendation Classification**: Every response and metric is tagged with `data_type` (`ACTUAL`, `PREDICTION`, or `RECOMMENDATION`), with explicit disclaimers for heuristics such as tomorrow's reorder suggestions.
- **Strictly Read-Only Safety Guard**: Sensitive action requests (e.g., execute payment, issue refund, delete data, pay supplier) are refused without mutating any state.
- **Role-Based Access Control**:
  - `OWNER` & `SUPER_ADMIN`: Full business insights (revenue, expenses, branch comparison, dishes, stock, hours, reorder suggestions).
  - `MANAGER`: Operational insights only (dishes, low stock, hours, reorder suggestions). Revenue, expenses, and cross-branch revenue return `403 FORBIDDEN`.
  - `WAITER`: Blocked (`403 FORBIDDEN`).
- **Tenant & Branch Isolation**: Enforces `assert_restaurant_access` and `assert_branch_access`.
- **Audit Logging**: Every assistant query writes an `assistant.query` audit record.

## API Endpoints
- `GET /api/v1/restaurants/{restaurant_id}/assistant/prompts` — Role-scoped suggested starter questions.
- `POST /api/v1/restaurants/{restaurant_id}/assistant/ask` — Ask a natural-language business question.

## Database Changes
None required (reuses existing tables and `audit_logs`). Alembic head remains `0016_notifications`.

## Security Notes
- No external LLM API key required and no restaurant data sent to third-party services.
- Never executes payments, refunds, transfers, or deletions.
- Enforces server-side RBAC and cross-tenant isolation.
