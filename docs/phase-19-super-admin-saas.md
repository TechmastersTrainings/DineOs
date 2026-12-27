# Phase 19 — Super Admin & SaaS Management

## Objective
Enable **Techmasters Innovations** Super Admins to manage all DineOS restaurant tenants, subscription plans, trials, renewals, payments, usage limits, feature flags, platform revenue (MRR/ARR), support tickets, global settings, audit logs, and controlled/audited support access.

## Key Features
- **Subscription Plans & Feature Flags**: Create/update plans with monthly/annual pricing, branch limits, user limits, trial days, and JSON feature flags.
- **Tenant Subscriptions & Renewals**: Assign trial/active/past-due/expired/cancelled plans, override custom limits, and renew subscription periods.
- **Duplicate-Safe Subscription Payments**: Unique `transaction_ref` prevents duplicate SaaS payment entries; automatically reactivates trial/past-due/expired subscriptions upon confirmation.
- **Account Activation & Suspension**: Reason-gated tenant suspension/activation with audit log records.
- **Live Usage & Limits**: Real-time counts of active branches, users, and tables against effective plan limits.
- **Real-Time Platform Metrics**: Computes `MRR`, `ARR`, `total_platform_revenue`, tenant status counts, and `open_support_tickets` directly from PostgreSQL (zero hardcoded figures).
- **Support Tickets**: Tenant-facing ticket submission (`POST /api/v1/support/tickets`) and Super Admin triage/resolution.
- **Controlled, Audited Support Access (No Invisible Impersonation)**: Time-limited (max 60 min), reason-gated access sessions with explicit `grant` and `revoke` audit logs.
- **Global Settings & Audit Log Viewer**: Key-value platform settings and filtered audit log inspection.

## Database Changes
Migration `0017_saas_management` (revises `0016_notifications`):
- `subscription_plans`
- `restaurant_subscriptions`
- `subscription_payments`
- `support_tickets`
- `support_access_sessions`
- `platform_settings`

## API Endpoints
- `/api/v1/admin/saas/*` (strictly `SUPER_ADMIN` only)
- `/api/v1/support/tickets` (tenant create & list own)

## Security Notes
- Every `/admin/saas/*` endpoint enforces `actor.role == UserRole.SUPER_ADMIN`.
- No invisible impersonation exists; every support access session requires a written reason, expires within 60 minutes, and is logged in `audit_logs`.
