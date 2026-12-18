# Runbook

What to do when something is wrong, in the order you would actually do it.

## The site is down

1. Open `https://django-orders-bookings-api.vercel.app/api/health/`. A 503 means the app is up and the
   database is not; a timeout or a platform error page means the function is not running.
2. If the health route answers 503, the database is the problem: check the Neon project for the
   environment, then the connection string in the Vercel project's environment variables.
3. If the function itself is failing, open the deployment in Vercel and read the runtime logs. Every
   request carries a request id in its log line; the same id is in the response header, so a user's
   report can be traced to one line.
4. Roll back by promoting the previous production deployment. That is one click and takes seconds; it
   does not need a new build, which matters when the build itself is the suspect.

## The status page shows numbers that do not match the build

The numbers come from `status.json`, committed by CI, so they can lag the build by one deploy. The page
names both commits. To make them match, deploy again from a tree that has the latest `status.json`:
`git pull --rebase` first, because a CLI deploy ships the working tree and a tree missing the file will
serve a page that says no run has happened.

## The status page says "no run yet"

`status.json` is missing from the build. Check that it is in the repository (CI commits it back on main
only) and that it is not listed in `.vercelignore`. Then deploy again from a pulled tree.

## The restore drill fails

Read `drill.log` in the run's artifacts. A failure is one of three things: the database refused the
connection, the dump did not restore (look for the first error line, not the summary), or a table's row
count differs between source and restore. The third is the one that matters: it means rows were lost or
changed in the round trip, and it should be treated as a real backup problem until proven otherwise.

## A customer says their order is stuck

Check the order's status and the transitions the service allows. `ALLOWED_TRANSITIONS` in
`orders/services.py` is the rule; a status that is not reachable from the current one will be refused with
a 400 and the reason. Moving an order by hand in the database bypasses the notification that a real
transition sends, so prefer the API.

## The API is being hammered

Two limits exist: per user, and per IP on login and register. A 429 carries `Retry-After`. If the traffic
is legitimate, raise `PER_USER_RATE_LIMIT` in the environment rather than in code, so the change does not
need a deploy. If it is a password-guessing run, the login limit is already the defence; rotate
`SECRET_KEY` only if there is evidence a token was issued to the attacker, because rotating it signs
everyone out.

## Deploying

`main` deploys to production. `staging` deploys to the staging project, which has its own database and its
own environment variables; nothing in the staging project points at production data. A deploy from a local
tree ships that tree, so pull first, and check `/api/status/` afterwards for the build commit.

## Restoring data

The drill proves the dump restores; it does not restore production for you. To restore for real: take the
dump from the time you want, create a new database, restore into it, point `DATABASE_URL` at it in a
preview deployment first, check the row counts and the app, and only then move production. Never restore
over the live database.
