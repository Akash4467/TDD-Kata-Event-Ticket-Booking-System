# Event Ticket Booking System

A full-stack event ticket booking system built test-first for the Incubyte TDD kata. Users browse
and search events, hold specific seats (Redis locks with a 5-minute TTL), confirm with a demo
payment, and manage their bookings. Admins manage events and seats.

Architecture follows the Ticketmaster system design breakdown, adapted to this kata. See
[docs/DESIGN.md](docs/DESIGN.md) for the HLD, UML and database schema.

## Tech stack

- **Backend:** Python 3.12, FastAPI, PostgreSQL, Redis, Elasticsearch (managed with `uv`)
- **Frontend:** React, TypeScript, Tailwind (coming)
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
uv run uvicorn --factory app.main:create_app --reload
```

The API is at http://localhost:8000 (`GET /api/health`, docs at `/docs`).

If search results ever drift from the database (e.g. Elasticsearch was down during a write),
rebuild the index from Postgres:

```bash
uv run python -m app.cli reindex
```

## Running tests

```bash
cd backend
uv run pytest
```

## Test report

_Coming._

## Screenshots

_Coming._

## My AI Usage

_Coming._
