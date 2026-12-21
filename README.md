# Orders and Bookings API

[![tests](https://github.com/moamen-altanahy/django-orders-bookings-api/actions/workflows/tests.yml/badge.svg)](https://github.com/moamen-altanahy/django-orders-bookings-api/actions/workflows/tests.yml)

A REST API for a small service business: customers place orders and bookings, staff move them
through a fixed status flow, and admins manage users. Every change writes a notification for the
customer. Built with Django and Django REST Framework, JWT authentication, Celery, PostgreSQL and
Docker.

**Live:** <https://django-orders-bookings-api.vercel.app> · the home page shows the service
description and the database status, `/api/` returns the same as JSON.

## The problem it solves

A shop that takes orders or bookings has three things to get right, and small systems often get
them wrong: who is allowed to change an order, which state an order may move to next, and whether
the customer was told. This API makes all three explicit instead of leaving them to the caller:

- a customer only sees and cancels their own orders, and only while the order is still pending;
- a status change is checked against a transition table inside a database transaction, so an
  order cannot jump from pending to completed or move backwards;
- every create and every status change writes a notification, sent through a queue after the
  transaction commits.

## Features

| Area | What it does |
| --- | --- |
| Auth | JWT access and refresh tokens (access 15 minutes, refresh 7 days); public registration creates customers only |
| Roles | customer, staff, admin, enforced per endpoint and per object |
| Status flow | `pending -> confirmed -> in_progress -> completed`, with cancellation from `pending` or `confirmed`. Any other transition is rejected with 400 |
| Notifications | Stored in the database for the customer to read, and emailed when the customer has an address. Queued through Celery after commit, run inline when no broker is configured |
| Rate limit | Per-user limit from `PER_USER_RATE_LIMIT` (default `60/min`); over the limit answers 429 with `Retry-After` |
| Pagination | 20 items per page, `?page=2` |
| Admin | Django admin for the models, and an API for managing users and roles |
| Tests | auth and tokens, per-role permissions, status transitions, notifications, throttling, plus an end-to-end suite over HTTP. The count is not typed here: `/api/status/` carries the number the last CI run measured, and so does the badge in the app. |

## Stack

Django 5.2 · Django REST Framework · djangorestframework-simplejwt · Celery + Redis · PostgreSQL
(`dj-database-url`, SQLite when `DATABASE_URL` is empty) · Docker Compose · WhiteNoise · Gunicorn ·
pytest + pytest-django. The hosted app runs on Vercel with a hosted PostgreSQL.

## Architecture

```
 client (curl / SPA)
        |  Authorization: Bearer <access token>
        v
 +--------------------------- Django REST Framework ---------------------------+
 |  accounts        register . login . refresh . me . users (admin only)       |
 |  orders          list/create/detail . PATCH/DELETE (admin) . POST /status/  |
 |  notifications   my notifications . mark as read                            |
 |                                                                             |
 |  permissions: role + object ownership    throttle: PerUserRateThrottle      |
 |  orders/services.py: ALLOWED_TRANSITIONS checked inside transaction.atomic  |
 +---------------+---------------------------------------+---------------------+
                 | ORM                                   | transaction.on_commit
                 v                                       v
        PostgreSQL / SQLite                     Celery task (Redis broker)
        accounts, orders, notifications          writes Notification row, sends email
```

`orders/services.py` holds the transition table and the actor rules. The views only call it, so the
same rules apply from any entry point, including the Django admin.

## Run it

### Docker (recommended)

```bash
cp .env.example .env      # then set SECRET_KEY to a long random value
docker compose up --build
```

That starts PostgreSQL, Redis, the API on <http://localhost:8000> and a Celery worker.

```bash
docker compose exec web python manage.py createsuperuser   # a superuser becomes an admin
```

### Locally, without Docker

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

With no `DATABASE_URL` the API uses SQLite. Without Redis, Celery runs tasks inline, which is what
happens in the tests and on the hosted app.

### Tests

```bash
pytest        # 65 passed
```

The tests use SQLite and run the queue inline, so no Redis or worker is needed.

## Try the hosted app

```bash
BASE=https://django-orders-bookings-api.vercel.app

# register a customer and keep the tokens
curl -s -X POST $BASE/api/auth/register/ -H 'Content-Type: application/json' \
  -d '{"username":"demo1","password":"a-long-password","email":"demo1@example.com"}'

# log in (returns access and refresh)
curl -s -X POST $BASE/api/auth/login/ -H 'Content-Type: application/json' \
  -d '{"username":"demo1","password":"a-long-password"}'

# create an order
curl -s -X POST $BASE/api/orders/ -H "Authorization: Bearer $ACCESS" \
  -H 'Content-Type: application/json' -d '{"title":"Book a table","scheduled_at":"2026-12-10T19:00:00Z"}'

# a customer may cancel their own pending order
curl -s -X POST $BASE/api/orders/1/status/ -H "Authorization: Bearer $ACCESS" \
  -H 'Content-Type: application/json' -d '{"status":"cancelled"}'

# any other transition is rejected with 400
curl -s -X POST $BASE/api/orders/2/status/ -H "Authorization: Bearer $ACCESS" \
  -H 'Content-Type: application/json' -d '{"status":"completed"}'
```

## API reference

Every protected endpoint needs `Authorization: Bearer <access token>`.

### Accounts

| Method | Path | Who | What |
| --- | --- | --- | --- |
| POST | `/api/auth/register/` | anyone | Register a customer |
| POST | `/api/auth/login/` | anyone | Log in, returns access and refresh tokens |
| POST | `/api/auth/refresh/` | anyone | Exchange a refresh token for a new access token |
| GET | `/api/auth/me/` | authenticated | The current user |
| GET | `/api/users/` | admin | List users |
| POST | `/api/users/` | admin | Create a user with a role |
| GET | `/api/users/{id}/` | admin | User detail |
| PATCH | `/api/users/{id}/` | admin | Change a role or deactivate an account (`is_active`) |

### Orders

| Method | Path | Who | What |
| --- | --- | --- | --- |
| GET | `/api/orders/` | any role | A customer sees their own orders, staff and admin see all. Filter with `?status=pending` |
| POST | `/api/orders/` | authenticated | Create an order, starts as `pending` |
| GET | `/api/orders/{id}/` | per role | Order detail |
| PATCH | `/api/orders/{id}/` | admin | Edit the title, notes or the booking time |
| DELETE | `/api/orders/{id}/` | admin | Delete an order |
| POST | `/api/orders/{id}/status/` | per role | Move the order: `{"status": "confirmed"}` |

### Notifications

| Method | Path | Who | What |
| --- | --- | --- | --- |
| GET | `/api/notifications/` | authenticated | My notifications |
| GET | `/api/notifications/{id}/` | authenticated | Notification detail |
| POST | `/api/notifications/{id}/read/` | authenticated | Mark as read |

### Status flow

```
pending --> confirmed --> in_progress --> completed
   |            |
   +------------+------> cancelled
```

A customer may only make the `pending -> cancelled` move on their own order. Staff and admin make
the rest. Anything not drawn above answers 400 with the reason.

## Design notes

- **One transition table, one place.** `ALLOWED_TRANSITIONS` in `orders/services.py` is the only
  source of truth. The row is locked with `select_for_update` and the change happens in a single
  transaction, so two staff members cannot move the same order into conflicting states.
- **Notifications after commit.** The Celery task is queued with `transaction.on_commit`, so a
  rolled-back order never produces a notification. The notification row is written first and the
  email is best effort: a failed email is logged and the in-app notification stays.
- **Throttling per user, not per view.** `PerUserRateThrottle` reads its rate from settings, so the
  limit changes with an environment variable and no code change.
- **Runs without infrastructure.** An empty `DATABASE_URL` means SQLite, an empty broker means
  Celery eager mode. That keeps the project runnable with two commands and the test suite fast.
- **Arabic user-facing text.** The product's users are Arabic-speaking, so status labels, API error
  messages and the notification text are in Arabic. Code identifiers, endpoints and this README are
  in English.

## Project layout

```
config/        settings, urls, celery app, the service page at /
accounts/      user model with roles, permissions, throttling, auth endpoints
orders/        order model, serializers, views, services.py (status flow)
notifications/ notification model, Celery task, endpoints
tests/         pytest suite (auth, permissions, transitions, notifications, throttling)
api/index.py   entry point for the Vercel deployment
```

## Roadmap

Ideas already planned for this codebase:

- payments against an order, with a paid amount and a balance on the order
- attachments on an order (a photo or a document), with size and type limits
- a full audit log of who changed what and when
- search, ordering and date range filters on the orders list
- an OpenAPI schema with a browsable `/docs/` page
- signed webhooks so another system can react to a status change

## Notes

- The hosted app uses hosted PostgreSQL with no Redis, so notifications run inline there
  (`CELERY_TASK_ALWAYS_EAGER`). Docker Compose runs them through the real queue.
- `SECRET_KEY` falls back to a development value when the environment does not set one, so a
  deployment must always set it.
- Arabic version of this file: [README.ar.md](README.ar.md)

## Reliability, security and scale

The API is built to fail in a way the caller can act on, and to stay quick when the tables grow.

- **Errors.** Every response carries an `X-Request-ID`. Validation problems come back as `400`
  with the field that caused them; an unhandled exception is logged with that id and returns a
  fixed `500` body (`{"error": {"code": "server_error", "request_id": ...}}`) that leaks no
  internals. List filters are validated, so a typo in `status` is a `400` instead of an empty list
  that looks like "no orders".
- **Limits.** Bodies are JSON only (`415` otherwise), capped at 1 MB. Login, register and refresh
  are rate limited per IP (10/min by default, `AUTH_RATE_LIMIT`), on top of the 60/min per-user
  limit, so password guessing is throttled before it reaches the database.
- **Headers.** `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`,
  `Referrer-Policy: same-origin` and HSTS on HTTPS.
- **Scale.** Page size is capped at 100 (`?page_size=`), and the order and notification tables
  carry composite indexes on the columns the lists actually filter and sort by
  (`customer + created_at`, `status + created_at`, `recipient + created_at`), so list queries stay
  on the index as rows grow.
- **Tests.** The suite (`pytest -q`) covers the permission matrix, the status flow, throttling, the
  new input validation, pagination limits, the security headers and the error envelope.
