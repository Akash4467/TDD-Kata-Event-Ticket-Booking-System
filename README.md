# Event Ticket Booking System

A full-stack event ticket booking system built test-first for the Incubyte TDD kata. Users browse
and search events, hold specific seats (Redis locks with a 5-minute TTL), confirm with a demo
payment, and manage their bookings. Admins manage events and seats.

Architecture follows the Ticketmaster system design breakdown, adapted to this kata. See
[docs/DESIGN.md](docs/DESIGN.md) for the HLD, UML and database schema.

## Tech stack

- **Backend:** Python 3.12, FastAPI, PostgreSQL, Redis, Elasticsearch (managed with `uv`)
- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS 4, React Router (tests: Vitest + Testing Library)
- **Infra:** docker-compose locally; AWS (EC2, S3, CloudFront) with OpenTofu (coming)

## Running locally

Prerequisites: Docker, [uv](https://docs.astral.sh/uv/).

```bash
docker compose up -d                     # Postgres, Redis, Elasticsearch
cd backend
cp .env.example .env                     # then set a real JWT_SECRET (32+ chars)
uv sync
uv run alembic upgrade head              # create tables
uv run python -m app.cli create-admin --email admin@example.com   # prompts for a password
uv run python -m app.cli seed-demo       # optional: sample upcoming events (safe to rerun)
uv run uvicorn --factory app.main:create_app --reload
```

The API is at http://localhost:8000 (`GET /api/health`, docs at `/docs`).

In a second terminal, start the frontend (Node 20+):

```bash
cd frontend
npm install
npm run dev                              # http://localhost:5173, /api is proxied to the backend
```

If search results ever drift from the database (e.g. Elasticsearch was down during a write),
rebuild the index from Postgres:

```bash
uv run python -m app.cli reindex
```

## Running tests

The tests run against the real services from `docker compose up -d`. They use their own
`tickets_test` database (created and migrated automatically), the `events_test` search index and
Redis database 15, so your dev data is never touched.

```bash
cd backend
uv run pytest                                              # whole suite
uv run pytest --cov=app --cov-report=term-missing          # with coverage

cd ../frontend
npm test                                                   # frontend unit and page tests
```

## Test report

Backend: **282 tests, all passing, 99% line coverage** (`uv run pytest --cov=app`).

| Layer | What is tested |
|---|---|
| `tests/unit` | Domain rules (ticket count, booking states, seat labels, event details), JWT, bcrypt, auth service, error mapping, demo payment |
| `tests/integration` | Repositories, migrations, Redis seat locks, Elasticsearch index, services with real Postgres/Redis/ES, CLI |
| `tests/api` | Every endpoint end to end: auth, events, search, book, pay, cancel, My Bookings, admin delete |
| Concurrency | 10 threads booking the same seat: exactly one wins, with and without the Redis lock |

## Screenshots

_Coming._

## My AI Usage

_Coming._
