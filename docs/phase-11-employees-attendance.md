# DineOS — Phase 11: Employee & Attendance Management

**Status:** Complete & Verified  
**Migration:** `0011_employees_and_attendance`  
**Portal Policy:** Uses strictly the four approved roles (`OWNER`, `MANAGER`, `WAITER`, `SUPER_ADMIN`).

## 1. Database Schema (`0011_employees_and_attendance`)

- `shift_schedules` — branch shifts (`shift_date`, `start_time`, `end_time`, `role_label`)
- `attendance_records` — check-in/out timestamps and calculated `hours_worked`
- `leave_requests` — employee leave requests with Manager/Owner `APPROVED`/`REJECTED` workflow

## 2. API Endpoints (`/api/v1/restaurants/{restaurant_id}/branches/{branch_id}/employees`)

- `POST/GET /shifts`
- `POST /check-in`, `POST /check-out`, `GET /attendance`
- `POST/GET /leaves`, `POST /leaves/{leave_id}/review`
- `GET /performance` (Owner/Manager only)
