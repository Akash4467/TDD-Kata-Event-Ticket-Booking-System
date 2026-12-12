# Event Ticket Booking System — Project Rules

Spec: `Event Ticket Booking System Incubyte Assessment.pdf` (TDD kata). Architecture follows the
hellointerview Ticketmaster breakdown, adapted to the kata (see "Design" below).

## Working rules (follow for the whole project)

1. **No code until the user says go.** Discuss and agree on design first.
2. **Strictly follow OOP principles.** Classes with single responsibilities, encapsulation,
   dependency injection through constructors, abstractions (interfaces/ABCs) between layers,
   SOLID throughout. Layering: router → service → repository, with domain models separate
   from persistence and API schemas.
3. **TDD.** Write the failing test first (red), make it pass (green), then refactor.
4. **Test after every integration.** After each piece is wired in, run the full test suite and
   report the results. Always list the test files added or changed in that chunk.
5. **Work in chunks.** Split the work into small chunks, each covering one slice of the
   architecture (e.g. model + repository + service + router + tests). After each chunk, stop
   and let the user review before going on. The user makes the commit.
6. **Give ONE commit message per chunk** (covering the whole chunk), using Conventional Commits 1.0.0:

   ```
   <type>[optional scope]: <description>

   [optional body]

   [optional footer(s)]
   ```

   - Types: `feat`, `fix`, `test`, `refactor`, `docs`, `chore`, `build`, `ci`, `style`, `perf`, `revert`.
   - Scope is a noun for the area, e.g. `feat(bookings): ...`, `test(auth): ...`.
   - Description: lowercase, imperative, short, no trailing period.
   - Body starts one blank line after the description; footers one blank line after the body.
   - Breaking change: `!` before the colon and/or a `BREAKING CHANGE: ...` footer.
   - One commit for the whole chunk, as a **single-line message** (no body). Only the
     co-author trailer follows it.
   - Every commit where AI helped ends with two blank lines, then the co-author trailer
     (kata rule):

     ```
     Co-authored-by: Claude <noreply@anthropic.com>
     ```

## Design (agreed)

- **Backend:** Python 3.12 managed with `uv`, FastAPI, PostgreSQL, Redis (seat locks),
  Elasticsearch (search).
- **Frontend:** React + Tailwind (the user will give design rules later).
- **Seats:** one Seat row per seat per event, labelled by row only, **fixed 10 seats per row**
  (A1–A10, B1–B10, …), one price per event. Seat status: `available` | `pending` | `booked`. `seats_available` = count of
  `available` seats.
- **Booking flow:**
  1. `POST /api/events/:id/book` `{ "tickets": N, "seat_ids": [...] }` (`seat_ids` optional →
     auto-pick N free seats).
  2. Lock all seats atomically in Redis (`SET lock:seat:{id} NX EX 300`, **5-minute hold**, Lua script,
     all-or-nothing) → 409 if any is taken.
  3. In Postgres: mark the seats `pending` (only where still `available`, as a guard against
     double-booking) and create a `pending` booking.
  4. Demo payment `POST /api/bookings/:id/pay` `{ "outcome": "success" | "declined" }`:
     success → seats `booked`, booking `confirmed`; declined → seats `available`, booking
     `failed`. Release the Redis locks either way. Idempotent.
  5. Expired hold → booking `expired`, seats back to `available` (cleared lazily on
     read/book); paying after expiry is rejected.
  6. Cancel: only the owner, only a `confirmed` booking, only before the event starts → seats
     `available`, booking `cancelled`; cancelling twice → 409.
- **Booking statuses:** `pending`, `confirmed`, `failed`, `expired`, `cancelled`. Booking
  stores user, event, ticket count, total price (price at booking time), booked_at.
- **Admin:** create/update/delete events (unique event code), add seats (`{ "seats": 50 }`
  creates new seat rows continuing the labels). Admins are created only by a CLI seed command
  (`uv run python -m app.cli create-admin`); register always makes normal users.
- **Deleting an event:** in one transaction, every `pending`/`confirmed` booking for it becomes
  `cancelled` (Redis locks released), then the event and its seats are deleted. Bookings keep an
  event snapshot (code, name, venue, starts_at) and seat labels, so "My Bookings" still shows them.
- **Search:** Elasticsearch index (full-text + fuzzy on name/venue; filters for category, date
  range, price range). Synced by the event service after each DB commit, plus a reindex
  command. CDC is noted in the README as the production path.
- **Tests:** pytest against real Postgres, Redis and Elasticsearch via docker-compose, including
  a concurrency test (parallel bookings for the same seat → only one wins).

## Frontend design (reference given by the user)

- **Visual reference:** Dribbble "Festival Landing Page" by Gapsy Studio
  (https://dribbble.com/shots/27924223-Festival-Landing-Page). Take its style, not its content or brand:
  - Black hero: huge condensed all-caps display type on the left, a cut-out photo of a performer in front of a
    big white circle, outlined pill tags, a big stat number bottom-left, stacked right-aligned nav top-right.
  - Then white sections: a centred heading with small photo tiles placed off to the sides, a short paragraph,
    a black pill button paired with a small round icon button.
  - Benefit grid: a 3x2 grid with thin dividers, alternating condensed headings and rounded photos.
  - A black rounded "date and time" card with an event photo; a lavender FAQ card beside pill-shaped
    accordion rows; a full-bleed photo call-to-action with white condensed type.
  - Motion: smooth scroll-driven reveals; sections slide and scale in as you scroll.
- **Project skills** (installed locally in `.claude/skills/`, which git ignores; use them for every frontend chunk).
  Sources: `frontend-design` from github.com/anthropics/skills; `charles-hero-effects` from
  github.com/LemonFace0309/charles-skills (skills/drops); the `3d-*` and `claude-code-setup` skills from
  github.com/UCHIHA-OBITO003/claude-3d-web-skills.
  - `frontend-design`: design plan and self-critique before building.
  - `charles-hero-effects`: layered hero effects (3D parallax from a depth map, grain, background text).
  - `3d-scene-models`, `3d-materials`: only if a three.js element is added.
  - `claude-code-setup`: changes `.claude/settings.json`; run it only when the user asks.
- Where the reference and a skill disagree, the reference wins.

## Deployment (agreed: Option A, single EC2, Caddy instead of CloudFront)

- **IaC:** OpenTofu in `infra/` (modules + `dev.tfvars`), state in S3 with native lockfile.
- **Region:** `ap-south-1` (Mumbai). **Address:** the Elastic IP via sslip.io
  (`35-154-17-18.sslip.io`), no custom domain.
- **CI/CD:** GitHub Actions. On push/PR: run tests (services as containers) and `tofu test`. After CI
  passes on `main`: build the API image and the web image (Caddy + built SPA) → push to ECR → deploy
  to EC2 via SSM Run Command (`deploy/deploy.sh`: docker compose pull + up; migrations run on API
  start) → smoke-test `/api/health`. AWS access through a GitHub OIDC role created by OpenTofu, no
  stored keys.
- **Shape:** one EC2 c7i-flex.large (free-tier eligible) running `deploy/docker-compose.prod.yml`:
  Caddy (HTTPS with Let's Encrypt, serves the SPA, load-balances `/api/*` across two FastAPI replicas
  `api-1`/`api-2` with health checks; only `api-1` runs migrations), Postgres, Redis, Elasticsearch. Same origin, so no CORS.
- **Why not CloudFront:** AWS blocks CloudFront until the account is verified (support case still
  open at the deadline), so the user chose Caddy. Trade-off: no CDN, ports 80/443 open to the internet.
- Secrets in SSM Parameter Store, not in the repo. Security group allows only 80/443; SSH via SSM
  Session Manager, no open port 22.
- Infra is the **last chunk**, after backend and frontend.
- The user handles AWS credentials. `tofu plan` is fine to run; **always ask before
  `tofu apply` or `tofu destroy`**.
- README explains Option B (ECS Fargate + RDS + ElastiCache + OpenSearch, CloudFront in front) as the scaling path.

## Deliverables to remember

README with setup, screenshots, "My AI Usage" section, test report; `prompts/` folder with raw
AI chat history.
