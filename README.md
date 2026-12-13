# Event Ticket Booking System

A full-stack event ticket booking system built test-first for the Incubyte TDD kata. Users browse
and search events, hold specific seats (Redis locks with a 5-minute TTL), confirm with a demo
payment, and manage their bookings. Admins manage events and seats.

Architecture follows the Ticketmaster system design breakdown, adapted to this kata. See
[docs/DESIGN.md](docs/DESIGN.md) for the HLD, UML and database schema.

## Live demo

**https://35-154-17-18.sslip.io** (AWS, Mumbai region)

| Who | How to sign in |
|---|---|
| Admin | `admin@example.com` / `Admin@12345` (a shared demo account, the same login page sends admins to `/admin`) |
| Customer | Click **Create an account** on the login page; any email and an 8+ character password work |

Payment is a demo: **Pay** confirms the booking, **Simulate a declined card** fails it and frees the seats.

## Architecture

### System design

A modular monolith: one FastAPI app split into layers (router → service → repository) with ports
(interfaces) between them. Postgres is the source of truth, Redis only holds short-lived seat locks,
and Elasticsearch only serves search.

```mermaid
flowchart LR
    SPA["React + Tailwind SPA"]

    subgraph API["FastAPI application"]
        direction TB
        MW["Auth dependency<br/>(JWT decode, role check)"]
        AUTH["AuthService"]
        EVT["EventService<br/>(admin: create, update, delete, add seats)"]
        SRCH["SearchService"]
        BKG["BookingService<br/>(book, pay, cancel)"]
        PAY["Demo payment gateway"]
        MW --> AUTH & EVT & SRCH & BKG
        BKG --> PAY
    end

    PG[("PostgreSQL<br/>users, events, seats, bookings")]
    RD[("Redis<br/>seat locks, 5-minute TTL")]
    ES[("Elasticsearch<br/>events index")]

    CADDY["Caddy<br/>HTTPS, load balancer"]
    SPA -- "HTTPS, JSON + Bearer JWT" --> CADDY
    CADDY -- "/api/* round robin<br/>to api-1, api-2" --> MW
    AUTH --> PG
    EVT --> PG
    EVT -- "index / delete after commit" --> ES
    SRCH -- "full-text, fuzzy, filters" --> ES
    SRCH -- "live seat counts" --> PG
    BKG -- "Lua: SET NX on every seat,<br/>all or nothing" --> RD
    BKG --> PG
```

- **Layers:** routers only translate HTTP; services hold the use cases; repositories, the seat lock,
  the search index and the payment gateway are adapters behind ports, injected through constructors
  from one composition root (`app/container.py`).
- **Consistency:** booking, payment and cancellation are strongly consistent (Redis lock plus a
  guarded Postgres update). Search may lag slightly behind the database, but seat counts are always
  read live from Postgres, so "sold out" is never stale.

The full HLD, UML class diagrams and database schema are in [docs/DESIGN.md](docs/DESIGN.md).

### AWS architecture

Everything runs on one EC2 host in `ap-south-1` (Mumbai), built by OpenTofu and deployed by GitHub
Actions. Caddy is the only thing exposed to the internet: it terminates HTTPS, serves the React app and
load-balances the API across two replicas.

```mermaid
flowchart LR
    User["Browser"] -- "HTTPS :443<br/>35-154-17-18.sslip.io" --> EIP["Elastic IP"]

    subgraph AWS["AWS ap-south-1"]
        subgraph VPC["VPC, public subnet, security group: 80/443 only, no SSH"]
            subgraph EC2["EC2 c7i-flex.large, docker compose"]
                CADDY["Caddy<br/>Let's Encrypt HTTPS,<br/>React SPA files,<br/>load balancer"]
                API1["api-1: FastAPI<br/>(runs migrations)"]
                API2["api-2: FastAPI"]
                PG[("PostgreSQL")]
                RD[("Redis<br/>seat locks")]
                ES[("Elasticsearch")]
                CADDY -- "/api/* round robin,<br/>health checks" --> API1 & API2
                API1 & API2 --> PG & RD & ES
            end
        end
        ECR[("ECR<br/>tickets-api, tickets-web images")]
        SSM["SSM Parameter Store<br/>JWT secret, DB password"]
        RUN["SSM Run Command"]
        S3[("S3<br/>OpenTofu state + lockfile")]
    end

    EIP --> CADDY
    GH["GitHub Actions<br/>CI then Deploy"] -- "OIDC role,<br/>no stored keys" --> ECR & RUN
    RUN -- "deploy.sh: compose pull + up" --> EC2
    ECR -. "pull images" .-> EC2
    SSM -. "secrets at deploy" .-> EC2
    TOFU["OpenTofu (infra/)"] -. "creates and tracks" .-> S3
```

- **Caddy** replaces a cloud load balancer and CDN on this single host: one HTTPS origin for the app and
  the API (no CORS), automatic certificates, and health-checked round robin across `api-1` and `api-2`.
- **No open admin ports:** there is no SSH; the host is reached only through SSM.
- **No keys in GitHub:** the deploy workflow assumes an AWS role through OIDC, trusted only for `main`.
- See [Deployment](#deployment) for the steps, why Caddy rather than CloudFront, and the scaling path.

### Seat lock: booking and confirmation

Booking is two steps: **hold** the seats, then **pay**. A hold locks each seat in Redis for
5 minutes so nobody else can take it while the user pays.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as BookingService
    participant R as Redis (seat locks)
    participant DB as Postgres

    Note over U,DB: 1. Hold the seats
    U->>B: POST /api/events/{id}/book {tickets, seat_ids?}
    B->>DB: free expired holds, check event not started, check ticket count
    B->>DB: chosen seats, or pick the best free seats
    B->>R: Lua script: SET lock:seat:{id} NX PX 300000 for every seat
    alt any seat already locked
        R-->>B: fail (script deletes the locks it just set)
        B-->>U: 409 seat unavailable
    else all seats locked
        R-->>B: ok
        B->>DB: INSERT booking (pending)<br/>UPDATE seats SET status='pending'<br/>WHERE id IN (...) AND status='available'
        alt rows updated ≠ tickets (Redis lost a lock)
            B->>R: release the locks
            B-->>U: 409 seat unavailable
        else
            B->>DB: COMMIT
            B-->>U: 201 pending booking, hold_expires_at
        end
    end

    Note over U,DB: 2. Pay within 5 minutes
    U->>B: POST /api/bookings/{id}/pay {outcome}
    alt already confirmed or failed
        B-->>U: 200 same booking (idempotent, no second charge)
    else hold expired
        B-->>U: 409 hold expired (seats already back to available)
    else success
        B->>DB: seats → booked, booking → confirmed, COMMIT
        B->>R: release locks (compare-and-delete)
        B-->>U: 200 confirmed
    else declined
        B->>DB: seats → available, booking → failed, COMMIT
        B->>R: release locks (compare-and-delete)
        B-->>U: 200 failed
    end
```

- **All or nothing:** one Lua script locks every seat of the booking atomically. If any seat is taken,
  it rolls back the locks it set, so a user never holds half a booking.
- **Two guards:** Redis rejects most collisions fast; the guarded `UPDATE ... WHERE status='available'`
  is the real double-booking guard if a lock is ever lost. The concurrency test (10 threads, one seat)
  proves exactly one wins, with and without Redis.
- **Safe release:** the lock value is the booking id, and release is a Lua compare-and-delete, so one
  booking can never release another booking's lock.
- **Expiry:** if the user never pays, the Redis key expires by itself and the booking is marked
  `expired` (seats back to `available`) the next time anyone books, pays or reads bookings.

```mermaid
stateDiagram-v2
    direction LR
    [*] --> pending : hold (seats locked)
    pending --> confirmed : pay success
    pending --> failed : pay declined
    pending --> expired : 5-minute hold passed
    confirmed --> cancelled : owner cancels before the event
    pending --> cancelled : admin deletes event
    confirmed --> cancelled : admin deletes event
```

Booking states. A seat follows the same path: `available` → `pending` (held) → `booked` (paid), and
back to `available` when a hold is declined, expires or a booking is cancelled.

## Project structure

```
backend/
  app/
    domain/        # entities and rules (Booking, Event, Seat, User, TicketCount): no database or web code
    ports/         # interfaces the services depend on: repositories, seat lock, search index, payment, clock
    services/      # use cases: AuthService, EventService, SearchService, BookingService, HoldReleaser
    adapters/      # implementations of the ports: db (SQLAlchemy), redis (seat lock), search (Elasticsearch),
                   #   security (JWT, bcrypt), payments (demo gateway), system clock
    api/           # FastAPI routers, request/response schemas, auth dependencies, error mapping
    container.py   # composition root: builds the adapters and injects them into the services
    cli.py         # create-admin, seed-demo, reindex
  migrations/      # Alembic
  tests/
    unit/          # domain and services with in-memory fakes
    integration/   # adapters against real Postgres, Redis, Elasticsearch; concurrency test
    api/           # every endpoint end to end
frontend/
  src/
    api/           # typed API clients (auth, events, bookings) over one HttpClient
    auth/          # session and route guards
    pages/         # login, register
    events/        # events dashboard, search and filters
    bookings/      # event page, seat map, hold countdown, payment, My Bookings
    admin/         # admin console: dashboard, events, forms
    ui/            # shared components
  Caddyfile, Dockerfile   # production web image: HTTPS, SPA, API load balancer
infra/             # OpenTofu: bootstrap (state bucket), modules (network, backend, ci), tests, dev.tfvars
deploy/            # docker-compose.prod.yml, deploy.sh (runs on EC2), ssm-deploy.sh
.github/workflows/ # ci.yml, deploy.yml
docs/              # DESIGN.md (HLD, UML, schema), screenshots
prompts/           # raw AI chat history
```

## Design principles

The backend is built test-first, with object-oriented layers and SOLID throughout:

- **Single responsibility:** each class has one job. Routers only translate HTTP, services hold one
  area of use cases (`BookingService` books, pays and cancels; `HoldReleaser` only frees expired holds),
  repositories only persist, and domain objects only enforce their own rules.
- **Open/closed:** a new payment provider, search engine or lock store is a new adapter behind an
  existing port; the services don't change.
- **Liskov substitution:** the unit tests swap every adapter for an in-memory fake implementing the
  same port, and the services behave the same.
- **Interface segregation:** ports are small and separate (`SeatLock`, `SearchIndex`,
  `PaymentGateway`, `Clock`, one repository per aggregate), so no class depends on methods it doesn't use.
- **Dependency inversion:** services depend only on the ports. `container.py` is the one place that
  creates the real adapters and passes them in through constructors.
- **Domain separate from persistence and API:** domain models, database records (`adapters/db`) and
  API schemas (`api/schemas`) are separate classes, mapped at the edges.

## Tech stack

- **Backend:** Python 3.12, FastAPI, PostgreSQL, Redis, Elasticsearch (managed with `uv`)
- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS 4, React Router (tests: Vitest + Testing Library)
- **Infra:** docker-compose locally; AWS (one EC2 host running docker compose, Caddy as HTTPS proxy and load balancer, ECR, SSM) with OpenTofu; GitHub Actions for CI and deploys

## Running locally

Prerequisites: Docker, [uv](https://docs.astral.sh/uv/).

```bash
docker compose up -d                     # Postgres, Redis, Elasticsearch
cd backend
cp .env.example .env                     # then set a real JWT_SECRET (32+ chars)
uv sync
uv run alembic upgrade head              # create tables
uv run python -m app.cli seed-demo       # demo admin (admin@example.com / Admin@12345) + 6 sample events, safe to rerun
uv run python -m app.cli create-admin --email you@example.com      # optional: your own admin, prompts for a password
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

cd ../infra
tofu init -backend=false && tofu test                      # infrastructure tests (mocked AWS provider)
```

GitHub Actions runs four CI jobs on every push and pull request (`.github/workflows/ci.yml`):
backend tests with real Postgres, Redis and Elasticsearch service containers, frontend tests plus a
type-checked build, infrastructure tests (`tofu fmt`, `validate`, `test`), and a `deploy-config` check
that the production compose file resolves and the Caddyfile is valid. The deploy workflow runs only
after all of them pass on `main`.

## Test report

Latest run (GitHub Actions CI, every suite green):

| Suite | Result |
|---|---|
| Backend (pytest, real Postgres/Redis/Elasticsearch) | **285 passed**, **99% line coverage** (1564 statements, 15 missed) |
| Frontend (Vitest + Testing Library) | **95 passed** in 16 test files |
| Infrastructure (`tofu test`, mocked AWS provider) | **3 passed** |

```
============================= 285 passed in 22.73s =============================
TOTAL                                     1564     15    99%
 Test Files  16 passed (16)
      Tests  95 passed (95)
Success! 3 passed, 0 failed.
```

| Layer | What is tested |
|---|---|
| `backend/tests/unit` | Domain rules (ticket count, booking states, seat labels, event details), JWT, bcrypt, auth service, error mapping, demo payment |
| `backend/tests/integration` | Repositories, migrations, Redis seat locks, Elasticsearch index, services with real Postgres/Redis/ES, CLI (seed data, demo admin) |
| `backend/tests/api` | Every endpoint end to end: auth, events, search, book, pay, cancel, My Bookings, admin delete |
| Concurrency | 10 threads booking the same seat: exactly one wins, with and without the Redis lock |
| `frontend/src/**/*.test.ts(x)` | API client, auth, events and search, seat map, hold countdown, payment, My Bookings, cancel, admin console, shared login routing |
| `infra/tests` | Network shape; only ports 80/443 open, IMDSv2, encrypted disk, secrets as SecureString; deploy role trusts only `main` |

## Deployment

The live site runs on **one EC2 host** (c7i-flex.large, Mumbai) with the same docker compose stack
as local development: Caddy, two FastAPI replicas, Postgres, Redis and Elasticsearch
([deploy/docker-compose.prod.yml](deploy/docker-compose.prod.yml)).

```
                                                     ┌─▶ api-1 (FastAPI) ─┐
browser ──HTTPS──▶ Caddy (EC2, Let's Encrypt) ─/api/*┤    round robin     ├─▶ Postgres, Redis, Elasticsearch
                   load balancer              │      └─▶ api-2 (FastAPI) ─┘
                                              └─/*──▶ built React SPA
```

- **Load balancer:** Caddy spreads `/api/*` across two API replicas (round robin), checks
  `/api/health` every 10 s and takes a failing replica out of rotation; a request that can't reach one
  replica is retried on the other. The replicas are stateless (JWT auth, seat locks in Redis, data in
  Postgres), so either can serve any request and two of them can't double-book a seat. Only `api-1`
  runs the database migrations (`RUN_MIGRATIONS=0` on `api-2`, which starts after `api-1` is healthy).
  Both replicas share one host, so this gives failover and room for rolling restarts rather than
  more capacity; real scale-out is Option B below.

- **Infrastructure as code:** OpenTofu in [infra/](infra/): VPC, security group (80/443 only, no SSH),
  EC2 with an Elastic IP, ECR repositories, SSM parameters for secrets, and a GitHub OIDC role.
  State lives in S3 with a lockfile ([infra/bootstrap](infra/bootstrap)).
- **HTTPS without a domain:** the host name is the Elastic IP through [sslip.io](https://sslip.io)
  (`35-154-17-18.sslip.io`). Caddy gets and renews its Let's Encrypt certificate itself.
- **CI/CD:** after CI passes on `main`, [deploy.yml](.github/workflows/deploy.yml) assumes the AWS
  role through OIDC (no stored keys), builds and pushes the API and web images to ECR, and runs
  [deploy/deploy.sh](deploy/deploy.sh) on the host through SSM Run Command (`docker compose pull`
  and `up --wait`; migrations run when the API starts). It finishes with a smoke test of `/api/health`.
- **Secrets** (JWT secret, Postgres password) are generated by OpenTofu into SSM Parameter Store and
  read on the host at deploy time; they are never in the repository.

To stand it up in your own account:

```bash
cd infra/bootstrap && tofu init && tofu apply            # S3 bucket for the state
cd .. && cp backend.hcl.example backend.hcl              # put the bucket name in it
tofu init -backend-config=backend.hcl
tofu apply -var-file=dev.tfvars                          # then copy the outputs into the GitHub repo variables:
# AWS_REGION, DEPLOY_ROLE_ARN, API_REPOSITORY_URL, WEB_REPOSITORY_URL, INSTANCE_ID, PARAMETERS_PATH, SITE_HOST
```

**Why Caddy and not CloudFront.** The first design put CloudFront in front (SPA from S3, `/api/*` to
EC2). AWS blocks CloudFront on new accounts until the account is verified, and the verification
support case was still open at the submission deadline. So Caddy on the host does the same jobs:
HTTPS, one origin for the SPA and the API (no CORS), compression and caching headers. The trade-off:
no CDN edge caching, and the host's ports 80/443 are open to the internet instead of only to CloudFront.

**Scaling path (Option B).** For real traffic, split the single host into managed services: ECS
Fargate for the API behind an Application Load Balancer, RDS PostgreSQL (Multi-AZ), ElastiCache Redis,
Amazon OpenSearch, the SPA on S3 behind CloudFront, and change data capture (Debezium or DMS) to
keep the search index in sync instead of the service writing to it after each commit. The code
needs no changes for this: each service is behind a port (repository, seat lock, search index)
and configured by environment variables.

## Screenshots

From the live site.

| | |
|---|---|
| ![Login](docs/screenshots/01-login.jpg) Shared login (customers and admins) | ![Events](docs/screenshots/02-events-hero.jpg) Upcoming events |
| ![Search](docs/screenshots/03-search.jpg) Search by name or venue, date and price filters | ![Event](docs/screenshots/04-event-stage.jpg) Scroll-driven event cards with a Book button |
| ![Seat map](docs/screenshots/05-seat-map.jpg) Pick seats (or let it pick the best free ones) | ![Hold](docs/screenshots/06-seat-hold.jpg) Seats held for 5 minutes while you pay |
| ![Confirmed](docs/screenshots/07-confirmed.jpg) Payment confirmed | ![My bookings](docs/screenshots/08-my-bookings.jpg) My bookings, with Cancel |
| ![Admin dashboard](docs/screenshots/09-admin-dashboard.jpg) Admin dashboard | ![Admin events](docs/screenshots/10-admin-events.jpg) Admin: add, edit, delete events and add seats |
