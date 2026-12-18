# Architecture

## What this service is

An orders API for a small business: customers register, place orders, and the business moves each order
through a fixed set of statuses. Every status change is checked against the transitions the business
allows, and the customer is notified when it happens.

## The shape of the code

```
config/            settings, urls, the health route, the status page and its numbers
accounts/          users, roles, JWT auth, per-user and per-IP throttles
orders/            Order model, the viewset, and services.py which owns the state machine
notifications/     Notification model and the Celery task that writes a row and sends mail
api/index.py       the entrypoint Vercel runs
tests/             the suite, including the hardening tests and the status-writer tests
```

Each app owns its models, serializers, views and urls. Nothing reaches across: `orders` asks
`accounts` for the role, and `notifications` is called through a task, never imported into a request.

## The order lifecycle

`orders/services.py` holds one table, `ALLOWED_TRANSITIONS`, and a function that reads it. A status
change that is not in the table is refused with a 400 before anything is written, so the rule lives in
one place rather than in a view. `OrderStatus` is the same list the database stores, so a bad status
cannot arrive from the API without failing validation first.

## Authentication and limits

JWT through `djangorestframework-simplejwt`: access tokens last 15 minutes, refresh tokens 7 days, and
the signing key is `SECRET_KEY` so there is one secret to rotate, not two. Two throttles run on top:
`PerUserRateThrottle` for ordinary reads and writes, and `AuthRateThrottle` for login and register, which
counts per IP because an unauthenticated attacker has no user to count against.

## Where the numbers on the status page come from

`config/views.py` serves `/api/status/` and `/status`. The test count, coverage, load figures and drill
result are read from `status.json`, which CI writes from the runners' own output and commits back. The
view never computes a number; if the file is missing the page says so. The build commit is read from
`VERCEL_GIT_COMMIT_SHA` at runtime, so the page can show when the numbers lag the build.

## Data and deployment

PostgreSQL through `dj_database_url` when `DATABASE_URL` is set, SQLite otherwise, which is what makes a
local run and the test suite work with no service. On Vercel the app is a Python function; static files
are collected by `whitenoise`. Celery and Redis are wired for the notification task; without a worker the
row is still written and only the email is deferred.
