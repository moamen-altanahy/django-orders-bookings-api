# Runbook — Orders and Bookings API

## 1. Check the service

```bash
curl -s https://django-orders-bookings-api.vercel.app/api/health/ | jq .
curl -s https://django-orders-bookings-api.vercel.app/api/status/ | jq '.tests, .coverage.lines, .load.p95Ms'
curl -s https://django-orders-bookings-api.vercel.app/status | head -20
```

The home page shows the service description and the database status; `/api/` returns the same as JSON.
`/api/health/` answers 503 when the database is unreachable.

## 2. Run it locally

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                     # set SECRET_KEY; DATABASE_URL empty means SQLite
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver               # http://127.0.0.1:8000
```

Docker Compose brings up the app with Postgres and Redis:

```bash
docker compose up --build
```

## 3. Environment

| Variable | Meaning |
| --- | --- |
| `DEBUG`, `SECRET_KEY`, `ALLOWED_HOSTS` | standard Django settings; the secret must be long and random |
| `DATABASE_URL` | Postgres connection string; empty means SQLite |
| `REDIS_URL`, `CELERY_BROKER_URL` | the broker and the throttle cache; with no broker the notification runs inline |
| `PER_USER_RATE_LIMIT` | requests per user, e.g. `60/min` |
| `ACCESS_TOKEN_MINUTES` | access token lifetime, 15 by default |

## 4. Tests, the way CI runs them

```bash
coverage run -m pytest --junitxml=junit.xml
coverage json -o coverage.json
python manage.py migrate && python manage.py seed_edge_cases      # the edge-case seed CI uses
python manage.py runserver 127.0.0.1:3000 &
LOAD_URL=http://127.0.0.1:3000/api/health LOAD_REQUESTS=300 LOAD_CONCURRENCY=15 node scripts/load-test.mjs
node scripts/backup-restore-drill.mjs
python scripts/status_report.py --coverage coverage.json --junit junit.xml \
  --load load-results.json --drill drill.json --out status.json
```

## 5. Deploy

Push to `main`: GitHub Actions runs the pipeline, Vercel builds the same commit. `DATABASE_URL`,
`SECRET_KEY`, `DEBUG=0` and `ALLOWED_HOSTS` live in the Vercel project. CI commits the fresh
`status.json`, and that commit is the deployment that carries the numbers.

## 6. Rollback

Revert the commit on `main` and push; Vercel redeploys the previous build. Migrations are additive in this
project; if a rollback would drop a column, restore from the last dump instead (section 7).

## 7. Backup and restore

```bash
node scripts/backup-restore-drill.mjs                    # dump → scratch DB → compare 12 tables → drop
pg_dump "$DATABASE_URL" -Fc > orders-$(date +%F).dump
pg_restore -d "$DATABASE_URL" --clean --if-exists orders-$(date +%F).dump
```

The drill compares twelve tables, including Django's own, and fails the build when the counts differ.

## 8. Seed

`python manage.py seed_edge_cases` creates the ugly cases the demo walks through: an order in each state,
one that a customer may not cancel, and the refusals the guided demo triggers.

## 9. When something looks wrong

1. `curl -s <base>/api/health/ | jq .` — the database check is here.
2. `<base>/api/status/` — the numbers of the last green run, with the run link.
3. `X-Request-ID` from the response header, then grep the logs for it.
4. `GET /api/audit/` as an admin — who wrote what, with the request id.
5. `curl -s <base>/api/errors/summary` — client-side errors in the last 24 hours.

| Symptom | Likely cause | What to do |
| --- | --- | --- |
| `401` | access token expired (15 minutes) | refresh with the refresh token, or log in again |
| `403` on an order | not the owner, or the role lacks the permission | check the token's user and role |
| `400` on `POST /api/orders/{id}/status/` | the transition is not in `ALLOWED_TRANSITIONS` | check the flow in `docs/ARCHITECTURE.md` |
| `429` with `Retry-After` | `PER_USER_RATE_LIMIT` spent | wait; raise it only for a test run |
| Notification never arrives | no broker, or the customer has no email | the row is still in `notifications`; the email is the extra channel |
| `500` on every request | `SECRET_KEY` or `DATABASE_URL` missing on the host | set both, redeploy |
