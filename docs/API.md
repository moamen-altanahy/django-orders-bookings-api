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
