# Case study: an orders API that refuses what it should refuse

**Live.** <https://django-orders-bookings-api.vercel.app> ·
**Status.** <https://django-orders-bookings-api.vercel.app/status> ·
**Guided demo.** <https://django-orders-bookings-api.vercel.app/demo> ·
**Code.** <https://github.com/moamen-altanahy/django-orders-bookings-api>

## The problem

A small business takes orders by phone and message, and the status of an order lives in somebody's head.
Two people update the same order, one of them marks it delivered before it was paid, and the customer
gets no message either way. The request that started this was an API the business could put a client on:
customers see their own orders, staff move them along, and the rules about which move is allowed are not
a convention people remember but something the service enforces.

## What was built

A Django REST API with four pieces. Accounts: registration, login, refresh, and roles, with JWT access
tokens that last fifteen minutes. Orders: create, list, filter, and change status, where the allowed
transitions are a table in `orders/services.py` and anything else is a 400 with the reason. Notifications:
a row written and an email sent through a Celery task whenever an order is created or its status changes.
Meta: a health route that checks the database, a status page carrying the nine production sections, and a
guided demo that runs the refusals live.

## The hard parts

**The state machine had to be one table, not scattered checks.** The first version checked transitions in
the view, which meant a second endpoint would eventually forget. It is now `ALLOWED_TRANSITIONS` plus one
function, so the rule is testable without HTTP and cannot be bypassed.

**Two throttles, counted on different things.** Ordinary requests count per user; login and register count
per IP, because an attacker guessing passwords has no account yet. Both rates come from environment
variables, so the limit can be raised during a launch without a deploy.

**The status page was the hardest thing to keep honest.** Every number on it - tests, coverage, load,
backup - is written by CI from the runner's own output and committed back. That caught two real bugs: the
test counter could publish "31 tests, 31 passed, 1 failed" because the total ignored failures, and the
restore drill had been failing invisibly because its exit status was swallowed by a pipe into `tee`. Both
are fixed, and there is now a test that fails if the counter ever contradicts itself again.

**A backup claim with nothing behind it.** The project had no database in CI at all, so "restore drill in
CI" was a sentence, not a fact. It now runs a real postgres service, migrates, seeds three orders, dumps,
restores into a scratch database and compares row counts table by table. The status page reads that
result instead of describing it.

## Results, measured

From the run the status page links to: 68 tests passing, 93.2% line coverage, p95 54.3 ms over 300
requests at concurrency 15 against the health route, and a restore drill that restored 12 of 12 tables
with identical row counts from a 28 KB dump. The seed script loads customers, orders across every status,
a cancelled order, a delivered-but-unpaid order and a stale booking, and running it twice changes nothing;
a test proves both of those.

## What is deliberately not there

No bookings model, though the service is named for orders and bookings: the orders side is real and
tested, and a bookings model would be new work rather than a rename. No audit log yet, so that axis shows
Pending with the reason. The guided demo writes one audit row tagged `demo` and reads it back, which
proves the mechanism without touching a customer's order.
