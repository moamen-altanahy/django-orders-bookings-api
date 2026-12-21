# Architecture — Orders and Bookings API

**What it is.** A REST API for a small service business: customers place orders and bookings, staff move
them through a fixed status flow, admins manage users, and every change writes a notification for the
customer. The three things it makes explicit are who may change an order, which state it may move to
next, and whether the customer was told.

**Live.** https://django-orders-bookings-api.vercel.app · **Health.** https://django-orders-bookings-api.vercel.app/api/health/ ·
**Status.** https://django-orders-bookings-api.vercel.app/status · **Audit (admin).** `GET /api/audit/` ·
**Code.** https://github.com/moamen-altanahy/django-orders-bookings-api

## Components

| Layer | Technology | Why |
| --- | --- | --- |
| API | Django 5.2 + Django REST Framework | the object-level permission system and the transaction support are what the domain needs |
| Auth | `djangorestframework-simplejwt`: access 15 minutes, refresh 7 days | short-lived access tokens with a refresh path, no session store |
| Data | PostgreSQL through `dj-database-url`, SQLite when `DATABASE_URL` is empty | one ORM for both; the hosted copy is Postgres |
| Queue | Celery + Redis broker; runs inline when no broker is configured | the notification is sent after the transaction commits, not inside it |
| Hardening | `config/middleware.py`, `config/logging_filters.py`, `accounts/throttling.py`, `config/audit.py` | request id, JSON logs, per-user throttle, audit table — once, for every route |
| Serving | Gunicorn + WhiteNoise, Docker Compose locally, Vercel for the hosted copy | the same app both ways |

## Request path

1. The request id middleware labels the request and every log line it produces.
2. JWT authentication reads the bearer token; DRF permissions then check the role and, for an order, the
   object's owner.
3. The throttle (`PerUserRateThrottle`, `PER_USER_RATE_LIMIT`, default `60/min`) answers `429` with
   `Retry-After` when the budget is spent.
4. The view calls `orders/services.py`, which checks the requested status against `ALLOWED_TRANSITIONS`
   inside `transaction.atomic()`.
5. On commit, a Celery task writes and sends the notification; with no broker it runs inline.
6. Every create, status change and delete writes an `audit_log` row with actor, record, request id and ip.

## Status flow

```
pending -> confirmed -> in_progress -> completed
pending, confirmed -> cancelled
anything else -> 400
```

The transition table is checked inside the transaction, so an order cannot jump from `pending` to
`completed`, cannot move backwards, and two concurrent requests cannot both succeed.

## Data model

| Table | Carries |
| --- | --- |
| `accounts_user` | the account and its role (customer, staff, admin) |
| `orders_order` | customer, title, notes, `scheduled_at`, `status`, timestamps, with indexes on `(customer, -created_at)` and `(status, -created_at)` |
| `notifications_notification` | the customer's notification for a create or a status change, read flag |
| `audit_log` | every write: actor, action, record, request id, ip |
| `error_events` | browser and server errors with the request id |
| token, session and migration tables | Django's own, 12 tables compared by the restore drill |

Invariants: a customer sees and cancels only their own orders, and only while the order is `pending`; a
transition outside the table is refused; every create and status change produces a notification.

## Routes

- `POST /api/auth/register/` (creates customers only), `POST /api/auth/login/`, `POST /api/auth/refresh/`,
  `GET /api/auth/me/`
- `GET|POST /api/orders/`, `GET|PATCH|DELETE /api/orders/{id}/` (write and delete are admin-only),
  `POST /api/orders/{id}/status/`
- `GET /api/notifications/`, `POST /api/notifications/{id}/read/`
- `GET /api/audit/` (admin), `GET /api/health/`, `GET /api/status/`, `GET /status`, `GET /api/`
- guided demo: `GET /demo`, `GET /api/demo/refuse/`, `POST /api/demo/write/`, `GET /api/demo/audit/`,
  `GET /api/demo/limited/`

## Where the numbers on the status page come from

`.github/workflows/tests.yml` installs the requirements, runs `coverage run -m pytest` with a JUnit
report, migrates and seeds the edge cases, starts the app, runs the load test (300 requests, concurrency
15, p95 budget 2000 ms) and the backup/restore drill, then `scripts/status_report.py` writes
`status.json`. The status page renders it; CI commits the file back to `main`.

## Known limits

- No staging deployment with its own database.
- No page or document states a test count of its own: `/api/status/` carries the number the last CI run measured, and the badge reads it from there. The CI number is the one
  the status page shows, and the difference is in the docs rather than the suite.
- Demo admin and staff logins are disabled on the live deployment.
- Celery needs a broker; on the hosted copy the notification runs inline after commit, which is stated in
  the README rather than hidden.
