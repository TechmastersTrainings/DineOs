# DineOS — Phase 17: Notification Engine

**Status:** Complete & Verified  
**Migration:** `0016_notifications`

## 1. Database Schema (`0016_notifications`)

- `notifications` — multi-channel (`IN_APP`, `PUSH`, `EMAIL`, `WHATSAPP`, `SMS`), priority, read/unread state, delivery status, retry count.
- `notification_preferences` — per-user channel opt-in/out preferences (`SKIPPED_OPT_OUT` enforced on dispatch).

## 2. API Endpoints (`/api/v1/notifications`)

- `POST /notifications` (Owner/Manager/Super Admin, tenant-isolated)
- `GET /notifications?unread_only=true`
- `POST /notifications/{notification_id}/read`
- `GET/PUT /notifications/preferences`
