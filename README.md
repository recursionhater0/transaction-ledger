# Transaction Ledger API

A small HTTP API for money movement between accounts. Accounts hold balances. Clients transfer funds, read balances, and list account transactions. The service stores an append-only journal of events and keeps balances as a projection of that journal.

## Quick start

You need Docker and uv. There is no need to install Python: uv reads `3.14` from `.python-version` and fetches it on the first run. Copy `.env.example` to `.env` — every part of the stack reads it, and nothing starts without it. Then run `make up`: Compose starts Postgres, runs the migration job, and then starts the API on `http://localhost:8000`. Check it with `curl http://localhost:8000/health`; OpenAPI docs live at `http://localhost:8000/docs`.

Run the tests with `make test`. They run on the host through uv against the database from `make up`: the connection takes `POSTGRES_HOST=localhost` from `.env`, and a separate `ledger_test` database is created automatically on the first run. Postgres publishes port 5432 for exactly this reason, so a locally running Postgres will collide with it. The remaining targets are `make lint`, `make migrate`, and `make down`; `make down` stops the stack and keeps the data volume.

## API

Five endpoints: create an account, read a balance, list account transactions, make a transfer, and a health check. Amounts are integers in minor units. There is one currency.

A transfer answers 201 when it is created and 200 when the same request is replayed. The transactions endpoint returns the newest hundred events first and answers 404 for an unknown account. Every error shares one envelope, `{"error": {"code", "message"}}`, with seven codes: `account_not_found` (404), `insufficient_funds`, `transfer_conflict`, and `same_account` (409), `validation_error` (422), and `too_many_retries` and `database_unavailable` (503, both with a `Retry-After` header).

## Design decisions

The journal is the source of truth. Each transfer appends exactly two events with the same `transfer_id` and opposite amounts. The `accounts` table is a projection that the same transaction updates, so a balance read stays a single row lookup.

The `events` table has six columns and a composite primary key, `(account_id, version)`. There is no surrogate id, no JSON payload column, and no global sequence number, because none of the four operations needs them. The account history endpoint reads this table directly: the primary key already gives the right rows in the right order.

The client supplies `transfer_id`. It is the primary key of the `transfers` table, so it is also the idempotency key. No separate key store, no cached response bodies.

The transfer runs at SERIALIZABLE and locks both account rows in id order. Serialization failures are replayed by a stamina retry loop inside the transfer service — up to `TRANSFER_MAX_RETRIES` attempts within a two-second budget. Reads run at READ COMMITTED, because they do not need the stricter level.

Migrations run as a one-shot Compose service, the same shape as a Kubernetes Job. The application image never runs Alembic on start.

Logs are JSON lines through a single root handler; uvicorn, stamina, and SQLAlchemy all flow into it.

## How the three hard requirements are satisfied

**Idempotency.** A retry hits the primary key of `transfers`, reads the stored transfer, and returns the same result with status 200. The same id with different fields returns 409. Two simultaneous duplicates are separated by the database itself.

**Conservation of money.** Two events per transfer, opposite amounts, one transaction. The sum of every amount in the journal equals the sum of all account-opening events. Two `CHECK` constraints back up the application checks: `balance >= 0` on accounts and `amount > 0` on transfers.

**Correctness under concurrency.** Both account rows are locked in id order before the balance check. SERIALIZABLE covers the rest, and the stamina retry loop turns a serialization failure into a correct answer. The composite primary key `(account_id, version)` makes two events with the same position in one account log impossible.

## Multiple instances

The service keeps no state between requests. Every guarantee lives in the shared database: row locks, unique constraints, and the isolation level. A request and its retry may land on different processes and still meet on the same primary key. The `WORKERS` variable in `.env` runs several uvicorn processes inside one container — the same argument exercised at a smaller scale.

## Testing

Tests run against a real Postgres database, not SQLite, because the behaviour under test is locking and isolation. Sixteen tests in four files: eleven for the transfer endpoint, two for accounts, two for concurrency, and one that sums the journal. The two that matter most are fifty concurrent transfers from one account, and a concurrent retry of the same transfer. The storm settles at 10 × 201 and 40 × 409 with no 503, after roughly 180 stamina retries and a worst attempt number of 5.

## Out of scope and next steps

Authentication, pagination, rate limiting, currency conversion, background projections, and CI are out of scope, each for a stated reason. Authentication would be a thin verification layer, never an issuer: one dependency that checks an RS256 signature and reads `sub`, plus a `user_id` column on accounts and one ownership rule in the service layer. I left it out because the task names it as scopeable, and the hours are better spent on the invariants you are actually reading. With more time I would add cursor pagination over `version` within an account, a transfer reversal event, and a transactional outbox for downstream consumers.

One known limit stays open: request amounts are validated up to 2^63 − 1, but a transfer that would push the recipient's balance past the BIGINT range is not checked and surfaces as a 500.
