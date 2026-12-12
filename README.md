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

## Tech stack

- **Backend:** Python 3.12, FastAPI, PostgreSQL, Redis, Elasticsearch (managed with `uv`)
- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS 4, React Router (tests: Vitest + Testing Library)
- **Infra:** docker-compose locally; AWS (one EC2 host running Caddy and docker compose, ECR, SSM) with OpenTofu; GitHub Actions for CI and deploys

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

GitHub Actions runs all three suites on every push and pull request (`.github/workflows/ci.yml`).

## Test report

Latest run (GitHub Actions CI, every suite green):

| Suite | Result |
|---|---|
| Backend (pytest, real Postgres/Redis/Elasticsearch) | **285 passed**, **99% line coverage** (1564 statements, 15 missed) |
| Frontend (Vitest + Testing Library) | **94 passed** in 16 test files |
| Infrastructure (`tofu test`, mocked AWS provider) | **3 passed** |

```
============================= 285 passed in 22.73s =============================
TOTAL                                     1564     15    99%
 Test Files  16 passed (16)
      Tests  94 passed (94)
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
as local development: Caddy, FastAPI, Postgres, Redis and Elasticsearch
([deploy/docker-compose.prod.yml](deploy/docker-compose.prod.yml)).

```
browser ──HTTPS──▶ Caddy (EC2, Let's Encrypt) ──▶ /api/*  FastAPI ──▶ Postgres, Redis, Elasticsearch
                                              └─▶ /*      built React SPA
```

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

## My AI Usage

### Tools

- **Claude Code** (Anthropic, Claude Opus model) in the Claude desktop app: the main tool for the
  whole project, from design to deployment.
- **Claude in Chrome** (browser extension): used once, to fill in the AWS support case asking to
  enable CloudFront on the account.
- **Claude Code skills** installed in the project: `frontend-design` (design plan and self-critique
  before each frontend chunk) and `charles-hero-effects` (layered hero effects).

The complete, unedited chat history is in [prompts/](prompts/).

### How I used it

- **Design first, no code.** I gave Claude the assessment PDF and the Hello Interview Ticketmaster
  breakdown and asked it to discuss the design before writing anything. We agreed the stack, seat
  model, Redis seat locks with a 5-minute hold, booking states and admin rules, and I had it write
  my working rules into [CLAUDE.md](CLAUDE.md) (strict OOP and SOLID, TDD, small chunks, tests after
  every integration, one Conventional Commit per chunk) so it followed them for the whole project.
  It also drew the HLD and UML in [docs/DESIGN.md](docs/DESIGN.md) for me to review.
- **TDD in chunks.** Each chunk (auth, events, search, booking, payment, cancel, admin, each frontend
  page, infra) went red-green-refactor: Claude wrote the failing tests, then the code, ran the whole
  suite and listed the test files. I reviewed each chunk, asked for changes, and made every commit
  myself with Claude as co-author.
- **Frontend design.** I gave a Dribbble reference for the visual style; Claude used the
  frontend-design skill to plan, build and critique the pages, and I steered the details.
- **Infrastructure and deployment.** Claude wrote the OpenTofu modules and their tests, the Docker
  images and the GitHub Actions workflows. I ran `aws configure` and approved every `tofu apply`
  and `tofu destroy` before it ran.
- **Debugging.** Claude diagnosed real problems along the way: GitHub's OIDC subject format that
  broke the deploy role, the CloudFront account block, a free-tier instance type refusal, a
  security group replacement deadlock, Docker Desktop failing on Windows, and the demo events being
  seeded at midnight instead of in the evening.

### Reflection

AI made me much faster, especially on boilerplate, test cases and infrastructure I'd otherwise have
had to look up line by line. Setting the rules up front mattered most: with CLAUDE.md in place,
the work stayed test-first, layered and reviewable in small chunks instead of arriving as one big
generated blob. It wasn't hands-off. I had to make the design calls (seat holds, what happens
to bookings when an event is deleted, Caddy instead of CloudFront under a deadline) and check what
it produced, and a few of its first answers were wrong until we looked at the actual error. Used
like a pair programmer whose work I review, it let me deliver a tested, deployed, full-stack
system in a few days.
