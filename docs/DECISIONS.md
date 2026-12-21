# Technical decisions — Orders and Bookings API

Format: what was chosen, what was rejected, why, and what it costs. The file that carries each decision
is named so the reader can check it.

## D-001 — The status flow is a table checked inside the transaction

**Chosen.** `ALLOWED_TRANSITIONS` in `orders/services.py` is consulted inside `transaction.atomic()`, and
anything outside it answers 400.
**Rejected.** Letting the client PATCH `status` directly, or validating the flow in the serializer.
**Why.** A status field a client can write is a status field that will be written wrong: backwards, or
straight from pending to completed. A table checked in the transaction also survives two requests
arriving at once.
**Cost.** Every new state means editing the table and the tests, and a bulk correction has to go through
the same path.

## D-002 — Object-level permissions, not just role checks

**Chosen.** Role permissions per endpoint plus an ownership check on the object: a customer sees and
cancels only their own order, and only while it is `pending`.
**Rejected.** A single "authenticated" permission with filtering in the queryset only.
**Why.** A filter hides a record from a list; it does not stop `GET /api/orders/<someone-else's-id>/`.
The test suite reads another customer's order and expects a refusal.
**Cost.** Each new endpoint needs its own object check, and the tests have to cover the cross-customer
case for each one.

## D-003 — Notifications are sent after the commit, through a queue

**Chosen.** `transaction.on_commit` hands the notification to a Celery task; with no broker configured it
runs inline.
**Rejected.** Sending the email inside the request, before the transaction commits.
**Why.** A mail sent before the commit can announce a status change that then rolls back. Running inline
without a broker keeps local development and the hosted copy working with no Redis.
**Cost.** Delivery is at-most-once: a crash between commit and send loses the email, and the row stays
unread in the database, which is the visible record.

## D-004 — Audit rows for every write

**Chosen.** `config/audit.py` writes `audit_log` rows with actor, action, record, request id and ip; the
log is readable by an admin only.
**Rejected.** Relying on Django admin history, which covers only changes made through the admin.
**Why.** "Who moved this order and from where" has to be answerable for API writes, which is where all
the traffic is.
**Cost.** One insert per write, and the table grows with traffic.

## D-005 — JWT with a short access token, no session table

**Chosen.** SimpleJWT: access 15 minutes (`ACCESS_TOKEN_MINUTES`), refresh 7 days.
**Rejected.** Session cookies with a server-side store.
**Why.** The API is consumed by scripts and a client that may not share a cookie jar; a short access
token limits the damage of a leaked one.
**Cost.** No server-side revocation before expiry: logout on the client drops the token, and the refresh
token has to expire.

## D-006 — SQLite for local runs, Postgres for the deployment

**Chosen.** `dj-database-url` reads `DATABASE_URL`; empty means SQLite.
**Rejected.** Requiring a database container to run the tests.
**Why.** The suite is the thing that has to run everywhere, and the ORM keeps the queries portable.
**Cost.** Some Postgres-specific behaviour (locking, index use) is only exercised in CI, where Postgres
runs as a service.

## D-007 — The rate limit is per user and configurable

**Chosen.** `PerUserRateThrottle` with `PER_USER_RATE_LIMIT` (default `60/min`), 429 with `Retry-After`.
**Rejected.** A global limit, or a hard-coded constant.
**Why.** One noisy client should not exhaust the API for everyone, and CI has to raise the limit to run
the load test.
**Cost.** A user with two integrations shares one budget.

## D-008 — The status numbers are a file CI writes

**Chosen.** `scripts/status_report.py` reads coverage, pytest, load and drill output and writes
`status.json`; the status page renders it, CI commits it back.
**Rejected.** Numbers typed into the template.
**Why.** The page has to describe the run that produced the deployment, with a link to it.
**Cost.** CI needs write permission, and the status commit itself deploys.

## D-006 — search_path stays at the server default

**Chosen:** connect to Postgres without a startup `options` parameter.
**Rejected:** pinning `search_path=public` through `options="-c search_path=public"`.
**Why:** the deployed database is Neon through its PgBouncer pooler, which rejects a `search_path`
startup parameter outright ("unsupported startup parameter in options: search_path"). The pin would
have turned every health check and every query into a connection error on the live deployment, and a
session-level `SET` instead would leak onto other clients' pooled connections. The schema is owned by
the app and there is no second schema to shadow `public`, so the default is the safer setting here.
Found by running the integration suite against the staging database, not by reading the code.

## Limits of the free tier

- No staging deployment with its own database.
- No Redis on the hosted copy, so notifications run inline (D-003).
- Free Neon Postgres has no managed backup: the restore drill in CI plus a `pg_dump` is the story.
- Demo admin and staff accounts are disabled on the live deployment.
