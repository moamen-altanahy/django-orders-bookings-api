# API reference

Every route this service answers, written by hand from `config/urls.py` and the views behind it.
`tests/test_api_reference.py` walks the live URL resolver and fails when a route exists that this page
does not list, or when this page lists a route the resolver no longer answers. Django's own `/admin/`
routes are excluded: they belong to Django, not to this service.

Base URL: the deployment host. Local: `python manage.py runserver` on `http://127.0.0.1:8000`.

## Conventions

- **Auth**: `Authorization: Bearer <access>` on everything except the public routes below. Get a token
  from `POST /api/auth/login/`; refresh it with `POST /api/auth/refresh/`.
- **Roles**: `customer`, `staff`, `admin`. A customer sees only their own orders and notifications.
- **Rate limit**: per user (per address when anonymous). Over the limit the answer is `429` with a
  `Retry-After` header. The write routes carry a tighter budget than the read routes.
- **Errors**: `{"detail": "..."}` from Django REST Framework, or `{"field": "message"}` for validation.
  Every response carries `X-Request-Id`; quote it when reporting a problem.
- **Trailing slashes**: routes are defined with them. `/api/health` is also answered without one, on
  purpose, because uptime checks usually ask for it that way.

## A worked example, against the deployed URL

Every request and every response below was copied from the running deployment on 22 December 2026.
Nothing here is illustrative: if it stops matching, the service changed and this page is wrong.

**1. Create an account.** `POST https://django-orders-bookings-api.vercel.app/api/auth/register/`

```json
{"username": "customer.doc", "email": "doc@example.com", "password": "at-least-8-characters",
 "first_name": "Doc", "last_name": "Example"}
```

`201`, and the answer carries the account and a token pair (the tokens are cut short here):

```json
{"user": {"id": 16, "username": "customer.doc", "email": "doc@example.com", "role": "customer",
          "is_active": true, "date_joined": "2026-12-22T12:04:49.129534+02:00"},
 "access": "eyJhbGciOiJIUzI1NiIs...", "refresh": "eyJhbGciOiJIUzI1NiIs..."}
```

A public registration is always a `customer`: the role field is read-only, so nobody can register
themselves an admin.

**2. Create an order.** `POST /api/orders/` with `Authorization: Bearer <access>`

```json
{"title": "Boiler service, flat 3", "notes": "morning visit", "scheduled_at": null}
```

`201`, `X-Request-Id: 51c05e11ec094641b302c1c99ab02b5b`:

```json
{"id": 27, "customer": 16, "customer_username": "customer.doc2", "title": "Boiler service, flat 3",
 "notes": "morning visit", "scheduled_at": null, "status": "pending",
 "created_at": "2026-12-22T12:04:50.593509+02:00", "updated_at": "2026-12-22T12:04:50.593526+02:00"}
```

`customer` and `status` are set by the service, not by the body: the customer is the caller, and a new
order starts as `pending`.

**3. Read it back.** `GET /api/orders/27/` answers `200` with that same body, so the row a client just
wrote is the row it reads.

**4. List with a filter.** `GET /api/orders/?status=pending&search=boiler` answers `200`:

```json
{"count": 1, "next": null, "previous": null,
 "results": [{"id": 27, "title": "Boiler service, flat 3", "status": "pending", "...": "..."}]}
```

## What a refusal looks like

The same deployment, the same day. Every answer carries `X-Request-Id`, and where the body has a
`request_id` it is the same id, so a client can quote one value and the log line can be found.

| Case | Request | Answer |
| --- | --- | --- |
| No token | `GET /api/orders/` | `401` `{"detail":"لم يتم تزويد بيانات الدخول."}` |
| Wrong role | `GET /api/demo/refuse/` | `403` `{"status":403,"error":"forbidden","message":"the user list needs an admin role; an anonymous visitor is refused here exactly as in the real app","request_id":"ac9ccb76…"}` |
| Unknown filter value | `GET /api/orders/?status=typo` | `400` `{"status":"Unknown status. Allowed: pending, confirmed, in_progress, completed, cancelled."}` |
| Invalid body | `POST /api/demo/write/` with `{}` | `422` `{"status":422,"error":"validation_error","fields":{"note":"required when no amount is given"},"request_id":"05b5ff50…"}` |
| Over the limit | `POST /api/demo/limited/` four times in a minute | `429` `{"status":429,"error":"rate_limited","limit":3,"window_seconds":60,"retry_after_seconds":60}` with `Retry-After: 60` |

## How this page stays true

`tests/test_api_reference.py` walks the live URL resolver in both directions: a route the service
answers but this page does not list fails the suite, and a route this page lists that the resolver no
longer answers fails it too. The worked example above is not machine-checked, so it carries the date
it was copied; the route tables are checked on every run.

## Public

| Method | Path | What it does |
| --- | --- | --- |
| GET | `/` | The landing page, with the database status. |
| GET | `/api/` | Service description and the route list, as JSON. |
| GET | `/api/health` | Health check. `200` with `{"status":"ok","database":true,"database_engine":"postgresql","database_host":"...","commit":"..."}`, or `503` with `"status":"degraded"` when the database cannot be reached. |
| GET | `/api/health/` | The same health check, with the trailing slash. |
| GET | `/api/status/` | The status numbers CI measured, as JSON. |
| GET | `/api/status` | The same numbers without the trailing slash, so nothing has to follow a redirect to read them. |
| GET | `/status.json` | The same numbers, flat, for a client that wants no envelope. |
| GET | `/status` | The in-app status page: nine sections, each with its evidence link. |
| GET | `/status/` | The same page with the trailing slash. |
| GET | `/demo` | The guided demo: no login, every button calls a real endpoint of this deployment. |
| GET | `/demo/video` | The walkthrough recording, served by this deployment as `video/mp4`. |
| GET | `/dashboard` | The dashboard built from the star export: one self-contained HTML page, no CDN. |

## Reference documents, served live

| Method | Path | What it does |
| --- | --- | --- |
| GET | `/docs` | The list of reference documents, each one a live URL on this deployment. |
| GET | `/docs/` | The same list with the trailing slash. |
| GET | `/docs/{name}` | One document rendered from `docs/` in the repository: `api`, `architecture`, `decisions`, `runbook`, `standard`, `case-study`, `known-gaps`. |

## Authentication

| Method | Path | Who | What it does |
| --- | --- | --- | --- |
| POST | `/api/auth/register/` | anyone | Create an account. A new account is a `customer`. |
| POST | `/api/auth/login/` | anyone | Username and password in, access and refresh tokens out. |
| POST | `/api/auth/refresh/` | anyone with a refresh token | A new access token. |
| GET | `/api/auth/me/` | signed in | The caller's own profile. |

## Orders

| Method | Path | Who | What it does |
| --- | --- | --- | --- |
| GET | `/api/orders/` | signed in | The order list. Customers see their own. Filters: `status`, `search` (title, case-insensitive, max 100 characters), `created_after`, `created_before`, `customer_id` (staff and admin only). An unknown `status` is a `400`, not an empty list. |
| POST | `/api/orders/` | signed in | Create an order. Rate limited harder than the reads. |
| GET | `/api/orders/{pk}/` | owner, staff, admin | One order. |
| PUT | `/api/orders/{pk}/` | owner, staff, admin | Replace it. |
| PATCH | `/api/orders/{pk}/` | owner, staff, admin | Update part of it. |
| DELETE | `/api/orders/{pk}/` | owner, staff, admin | Delete it. The audit log keeps the record of the change. |
| POST | `/api/orders/{pk}/status/` | staff, admin | Move the order along: `pending`, `confirmed`, `in_progress`, `completed`, `cancelled`. An unknown status is a `400`. |

## Users (admin only)

| Method | Path | What it does |
| --- | --- | --- |
| GET | `/api/users/` | The user list. |
| POST | `/api/users/` | Create a user with a role. |
| GET | `/api/users/{pk}/` | One user. |
| PUT | `/api/users/{pk}/` | Replace a user's details. |
| PATCH | `/api/users/{pk}/` | Update part of a user. There is no delete: an account is closed with `is_active=false`. |

## Notifications

| Method | Path | Who | What it does |
| --- | --- | --- | --- |
| GET | `/api/notifications/` | signed in | The caller's own notifications. |
| GET | `/api/notifications/{pk}/` | owner | One notification. |
| POST | `/api/notifications/{pk}/read/` | owner | Mark it read. |

## Errors and monitoring

| Method | Path | What it does |
| --- | --- | --- |
| POST | `/api/errors/` | A browser reports an error it hit: `{"message": "...", "stack": "...", "path": "..."}`. Answers `202` whether or not the row was stored. |
| GET | `/api/errors/summary/` | `{"count": n}`: server errors recorded in the last 24 hours. The count only, never a message, so the scheduled monitor can read it without a token. |

## Audit

| Method | Path | Who | What it does |
| --- | --- | --- | --- |
| GET | `/api/audit/` | admin | The audit log, newest first. `?limit=` up to the view's cap. There is no route that edits or deletes a row. |

## Demo endpoints

These exist so a visitor can see a refusal, a validation error, a rate limit, an empty state and a
rolled-back write without an account. They write nothing that survives, except the tagged audit rows.

| Method | Path | What it does |
| --- | --- | --- |
| GET | `/api/demo/refuse/` | Always `403`: the same refusal the user list gives an anonymous caller. |
| POST | `/api/demo/write/` | Writes one audit row tagged `demo`. Nothing else is written. |
| GET | `/api/demo/audit/` | The newest audit rows, including the one the previous button wrote. |
| POST | `/api/demo/limited/` | Enough requests to cross the rate limit, so the `429` and its `Retry-After` are visible. |
| GET | `/api/demo/limits/` | The limits this deployment is actually running with. |
| GET | `/api/demo/empty/` | A valid query that matches nothing: an empty list, not an error. |
| GET | `/api/demo/sample/` | `{"total": n, "rows": [5]}`: the count and the newest orders of the seeded demo customers. No token, no writes, and never a real customer's row. |
| POST | `/api/demo/rollback/` | Opens a transaction, writes, rolls back, then reads back to prove the row is gone. |
