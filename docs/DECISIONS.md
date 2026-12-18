# Decisions

Each entry says what was chosen, what it cost, and what would make it wrong.

## JWT with a 15-minute access token, not sessions

The API is consumed by a client that may be a phone app or a script, and neither carries a cookie jar
naturally. A short access token with a 7-day refresh keeps a stolen access token useful for minutes. The
cost is that logout cannot revoke an access token before it expires; the refresh token is what gets
invalidated. Wrong choice if this becomes a browser-first product, where a session cookie plus CSRF is
simpler and revocable.

## The order state machine lives in services.py, not in the view

Transitions are a business rule, and a view is a transport detail. Putting the table in one module means
the rule can be tested without HTTP and cannot be bypassed by a second endpoint that forgets it. The cost
is an extra function call and a slightly less obvious view. Wrong choice if the rule ever differs per
role, at which point the table needs a dimension it does not have.

## Two throttles, counted differently

Ordinary requests count per user, because a user is the thing that misbehaves. Login and register count
per IP, because an attacker trying passwords has no account yet. The cost is that a shared office IP can
hit the login limit legitimately; the limit is 10 a minute, which is high enough for a person and low
enough to make guessing pointless. Wrong choice if the API is used by a large office behind one address.

## Numbers on the status page are written by CI, never by hand

A number typed into a page drifts from reality the first week and nobody notices. CI writes `status.json`
from junit, coverage, the load test and the drill, and commits it back with `[skip ci]`. The cost is a
second commit per run and a page that can lag the build by one deploy; the page shows both commits so the
lag is visible instead of hidden. Wrong choice if a run cannot write to the repository, at which point the
page would need to read the numbers from somewhere else rather than fall back to typing them.

## The restore drill dumps plain SQL and restores with psql

The custom-format dump plus `pg_restore` broke the day the CI runner's client tools were newer than the
postgres service: `pg_restore` replays `SET transaction_timeout`, the older server rejects it, and a
healthy restore exits non-zero. A drill that fails for that reason teaches people to ignore the drill.
Plain SQL with `ON_ERROR_STOP` tests the data instead of the version pair. The cost is a slower dump on
large databases. Wrong choice if dumps grow past a few hundred megabytes, where the custom format's
compression and parallel restore matter more than version tolerance.

## The drill discovers its tables instead of carrying a list

The first version listed three table names, copied from the project it was written in. In the next two
projects those tables did not exist, so the drill died on a table that was never there and reported a
failure that had nothing to do with backups. Reading `information_schema` costs one query and cannot be
wrong about which project it is running in.

## Only orders are modelled, though the service is named for orders and bookings

Bookings are not implemented. The name was set when the service was scoped, and renaming it now would
break the URLs the portfolio points at. The honest position is stated on the status page and in the case
study rather than implied: there is an orders API here, and a bookings model would be new work.
