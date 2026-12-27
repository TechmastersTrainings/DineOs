# DineOS — Phase 16: Automation Engine

**Status:** Complete & Verified  
**Migration:** `0015_automation_engine`

## 1. Database Schema (`0015_automation_engine`)

- `automation_rules` — trigger event, conditions, action type/config, retry policy, `requires_approval`, active toggle.
- `automation_executions` — immutable log with unique `(rule_id, idempotency_key)` for duplicate prevention.

## 2. Safety Rule

Sensitive financial actions (`ISSUE_REFUND`, `APPROVE_DISCOUNT`, `EXECUTE_PAYMENT`, `ADJUST_SALARY`) always force `requires_approval=True` and pause in `AWAITING_APPROVAL`.

## 3. API Endpoints (`/api/v1/restaurants/{restaurant_id}/automations`)

- `POST/GET /rules`, `PATCH /rules/{rule_id}/toggle`
- `POST /evaluate` (idempotent trigger evaluator)
- `GET /executions`
