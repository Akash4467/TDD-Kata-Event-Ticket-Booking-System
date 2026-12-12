# Event Ticket Booking System — Design

Status: **draft for review**. Based on the kata spec and the hellointerview Ticketmaster breakdown.

---

## 1. High-Level Design (HLD)

### 1.1 System architecture

```mermaid
flowchart LR
    subgraph Client
        SPA["React + Tailwind SPA"]
    end

    subgraph API["FastAPI application (modular monolith)"]
        direction TB
        MW["Auth dependency<br/>(JWT decode, role check)"]
        AUTH["Auth module"]
        EVT["Event module"]
        SRCH["Search module"]
        BKG["Booking module"]
        PAY["Demo payment gateway"]
        MW --> AUTH & EVT & SRCH & BKG
        BKG --> PAY
    end

    PG[("PostgreSQL<br/>users, events, seats,<br/>bookings, booking_seats")]
    RD[("Redis<br/>seat locks with TTL")]
    ES[("Elasticsearch<br/>events index")]

    SPA -- "HTTPS / JSON + Bearer JWT" --> MW
    AUTH --> PG
    EVT --> PG
    EVT -- "index / delete after DB commit" --> ES
    SRCH -- "full-text + filters" --> ES
    SRCH -- "fresh seat counts" --> PG
    BKG -- "SET NX EX (Lua, all-or-nothing)" --> RD
    BKG --> PG
```

**Why this shape**
- One FastAPI app, split into modules that match the article's services (Event, Search, Booking). They share one Postgres, as the article recommends when data is tightly linked and needs ACID transactions.
- **Postgres** is the source of truth. **Redis** only holds short-lived seat locks. **Elasticsearch** only serves search.
- **Consistency:** booking, payment and cancellation are strongly consistent (Redis lock plus a guarded Postgres update). Viewing and search favour availability: the Elasticsearch index may lag slightly behind the database.
- Search returns event IDs from Elasticsearch, then reads **live seat counts from Postgres**, so the "sold out" state is never stale.

### 1.2 Deployment (local, docker-compose)

```mermaid
flowchart LR
    subgraph compose["docker-compose"]
        FE["frontend<br/>Vite dev server :5173"]
        BE["backend<br/>uvicorn :8000"]
        PG[("postgres :5432")]
        RD[("redis :6379")]
        ES[("elasticsearch :9200")]
    end
    Browser --> FE
    FE -- "/api proxy" --> BE
    BE --> PG & RD & ES
```

Tests run against the same Postgres, Redis and Elasticsearch containers, using separate test databases and indexes.

### 1.3 Deployment (AWS, OpenTofu, Option A)

```mermaid
flowchart LR
    User["Browser"] -- "HTTPS<br/>35-154-17-18.sslip.io" --> EIP["Elastic IP"]

    subgraph VPC["VPC (public subnet), security group: 80/443 only"]
        subgraph EC2["EC2 c7i-flex.large (docker compose)"]
            CADDY["Caddy<br/>Let's Encrypt, SPA files,<br/>load balancer"]
            BE1["api-1: FastAPI<br/>(runs migrations)"]
            BE2["api-2: FastAPI"]
            PG[("Postgres")]
            RD[("Redis")]
            ES[("Elasticsearch")]
            CADDY -- "/api/* round robin,<br/>health checks" --> BE1 & BE2
            BE1 & BE2 --> PG & RD & ES
        end
    end
    EIP --> CADDY

    SSM["SSM Parameter Store<br/>DB password, JWT secret"] -. read at deploy .-> EC2
    ECR[("ECR<br/>tickets-api, tickets-web")] -. images .-> EC2
    Admin["You"] -. "SSM Session Manager<br/>(no SSH port)" .-> EC2
    State[("S3: OpenTofu state<br/>+ lockfile")]
```

Caddy load-balances `/api/*` across two stateless API replicas, with active health checks on
`/api/health`. Seat locks live in Redis and the guarded seat update in Postgres, so the replicas need no
shared memory and can't double-book. Only `api-1` migrates the database; `api-2` waits for it.

Region **ap-south-1 (Mumbai)**. The live address is the Elastic IP through sslip.io, and Caddy gets
its certificate from Let's Encrypt, so no domain is needed.

**Why Caddy and not CloudFront.** The first version of this design put CloudFront in front (SPA from
S3, `/api/*` to EC2, with the API port open only to CloudFront's prefix list). AWS blocks CloudFront
on new accounts until they are verified, and that case was still open at the deadline. Caddy on the
host does the same jobs: HTTPS, one origin for the SPA and the API, compression and cache headers.
The cost: no CDN edge caching, and ports 80/443 are open to the internet.

### 1.4 CI/CD (GitHub Actions)

```mermaid
flowchart LR
    Push["push / PR"] --> T["CI<br/>backend: pytest with postgres, redis, ES<br/>frontend: vitest<br/>infra: tofu fmt, validate, test"]
    T -- "passed on main" --> OIDC["Deploy: assume AWS role<br/>via GitHub OIDC"]
    OIDC --> IMG["build API image and<br/>web image (Caddy + SPA)<br/>push to ECR"]
    IMG --> DEP["SSM Run Command on EC2:<br/>.env from SSM, compose pull + up --wait<br/>(alembic upgrade head on API start)"]
    DEP --> SMOKE["smoke test<br/>GET /api/health"]
```

No AWS keys are stored in GitHub. The OIDC role (trusted only for `main`), ECR repositories and IAM
permissions are created by OpenTofu.

- The API containers publish no port; only Caddy listens, on 80 and 443.
- Data sits on the instance's EBS volume. That's acceptable for a demo; the scaling path is ECS
  Fargate with RDS, ElastiCache, OpenSearch and CloudFront in front (README).

### 1.5 API surface

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/api/auth/register` | public | Create a user (role `user`) |
| POST | `/api/auth/login` | public | Returns a JWT |
| GET | `/api/auth/me` | user | The logged-in user |
| GET | `/api/health` | public | Liveness check |
| GET | `/api/events` | user | Upcoming events (from Postgres), with `seats_available` |
| GET | `/api/events/search` | user | `q`, `category`, `date_from`, `date_to`, `price_min`, `price_max` (Elasticsearch) |
| GET | `/api/events/{id}` | user | Event detail with the seat map |
| POST | `/api/events` | admin | Create an event, plus `total_seats` seat rows |
| PUT | `/api/events/{id}` | admin | Update details (the code must stay unique) |
| DELETE | `/api/events/{id}` | admin | Cancel its pending/confirmed bookings, then delete the event and seats |
| POST | `/api/events/{id}/add-seats` | admin | `{ "seats": 50 }` |
| POST | `/api/events/{id}/book` | user | `{ "tickets": 2, "seat_ids"?: [...] }` → `pending` booking |
| POST | `/api/bookings/{id}/pay` | owner | `{ "outcome": "success" \| "declined" }` (demo payment) |
| GET | `/api/bookings/me` | user | The user's own bookings |
| POST | `/api/bookings/{id}/cancel` | owner | Cancel a `confirmed` booking |

Success codes: `201` for register, create event and book; `204` for delete event; `200` otherwise.

**Error mapping** (body `{ "detail": "<clear message>" }`, including FastAPI's own request
validation, e.g. `"tickets: Input should be a valid integer"`)

| Domain error | HTTP |
|---|---|
| `ValidationError` (bad ticket count, seat_ids length ≠ tickets), wrong types or missing fields | 422 |
| `AuthenticationError` (bad credentials, bad or missing token) | 401 |
| `ForbiddenError` (not admin, not booking owner) | 403 |
| `NotFoundError` | 404 |
| `ConflictError` (duplicate code or email, seat taken, already cancelled, event started, hold expired) | 409 |
| `UnavailableError` (search index or Redis unreachable) | 503 |

---

## 2. Low-Level Design (LLD)

### 2.1 Layers

```mermaid
flowchart TB
    R["Routers (FastAPI)<br/>HTTP ↔ schemas only"] --> S["Services<br/>use-case orchestration"]
    S --> D["Domain models<br/>entities + business rules"]
    S --> I["Ports (ABCs)<br/>repositories, SeatLock, SearchIndex,<br/>PaymentGateway, Clock, PasswordHasher, TokenService"]
    A["Adapters<br/>SQLAlchemy, Redis, Elasticsearch, bcrypt, PyJWT"] -. implements .-> I
```

Services depend only on the abstract ports (dependency inversion). Concrete adapters are wired in one composition root (`container.py`), so unit tests can swap in fakes.

Repositories are reached through the Unit of Work (`with uow: uow.users.add(...); uow.commit()`), so every repository in one use case shares the same database transaction. Services therefore hold a `UnitOfWork` rather than individual repositories.

### 2.2 Domain model (UML class diagram)

```mermaid
classDiagram
    direction LR

    class Role {
        <<enumeration>>
        USER
        ADMIN
    }
    class Category {
        <<enumeration>>
        CONCERT
        CONFERENCE
        SPORTS
        THEATRE
    }
    class SeatStatus {
        <<enumeration>>
        AVAILABLE
        PENDING
        BOOKED
    }
    class BookingStatus {
        <<enumeration>>
        PENDING
        CONFIRMED
        FAILED
        EXPIRED
        CANCELLED
    }

    class User {
        -UUID id
        -str email
        -str password_hash
        -Role role
        +is_admin() bool
    }

    class Event {
        -UUID id
        -str code
        -str name
        -str venue
        -Category category
        -datetime starts_at
        -Decimal ticket_price
        +has_started(now) bool
        +update_details(details) void
    }

    class Seat {
        -UUID id
        -UUID event_id
        -str row_label
        -int seat_number
        -SeatStatus status
        -UUID booking_id
        +label() str
        +hold(booking_id) void
        +book() void
        +release() void
        +is_available() bool
    }

    class Booking {
        -UUID id
        -UUID user_id
        -UUID event_id
        -int tickets
        -Decimal unit_price
        -Decimal total_price
        -BookingStatus status
        -datetime booked_at
        -datetime hold_expires_at
        -EventSnapshot event_snapshot
        -List~BookedSeat~ seats
        +create_pending(user, event, seats, now, ttl) Booking
        +confirm(now) void
        +fail() void
        +expire() void
        +cancel(now, event_starts_at) void
        +cancel_for_event_removal() void
        +is_hold_expired(now) bool
        +is_owned_by(user_id) bool
    }

    class EventSnapshot {
        <<value object>>
        -str code
        -str name
        -str venue
        -datetime starts_at
    }

    class BookedSeat {
        <<value object>>
        -UUID seat_id
        -str label
    }

    class TicketCount {
        <<value object>>
        -int value
        +TicketCount(value, seats_available)
    }

    class SeatLabeler {
        -int seats_per_row
        +next_positions(last_row, last_number, count) List~Tuple~
    }

    User "1" --> "0..*" Booking : makes
    Event "1" *-- "1..*" Seat : owns
    Event "1" --> "0..*" Booking : for
    Booking "1" o-- "1..*" Seat : holds
    User --> Role
    Event --> Category
    Seat --> SeatStatus
    Booking --> BookingStatus
    Booking ..> TicketCount : validated by
    Booking *-- EventSnapshot
    Booking *-- "1..*" BookedSeat
    Event ..> SeatLabeler : add seats uses
```

Business rules live on the entities:
- `Booking.confirm` only from `PENDING` and before `hold_expires_at`.
- `Booking.cancel` only by the owner, only from `CONFIRMED`, and only before the event starts.
- `TicketCount` checks the value is a whole number, at least 1 and no more than the seats available.
- `Booking.cancel_for_event_removal` is used only when an admin deletes the event. It moves `PENDING` or `CONFIRMED` to `CANCELLED` and skips the owner and start-time checks.
- `EventSnapshot` and `BookedSeat` are copied in at booking time, so a booking still shows its event and seats after the event is deleted.

Invalid transitions raise a `DomainError`.

### 2.3 Services, ports and adapters (UML class diagram)

```mermaid
classDiagram
    direction TB

    class AuthService {
        -UnitOfWork uow
        -PasswordHasher hasher
        -TokenService tokens
        +register(email, password) User
        +create_admin(email, password) User
        +login(email, password) str
        +authenticate(token) User
    }

    class EventService {
        -UnitOfWork uow
        -SearchIndex index
        -SeatLabeler labeler
        -HoldReleaser holds
        -SeatLock lock
        -Clock clock
        +create(data, total_seats) Event
        +update(event_id, data) Event
        +delete(event_id) void
        +list_upcoming() List~EventSummary~
        +get(event_id) EventDetail
        +add_seats(event_id, count) Event
        +reindex() int
    }

    class SearchService {
        -SearchIndex index
        -UnitOfWork uow
        -Clock clock
        +search(criteria) List~EventSummary~
    }

    class BookingService {
        -UnitOfWork uow
        -SeatLock lock
        -PaymentGateway payments
        -HoldReleaser holds
        -Clock clock
        -timedelta hold_ttl
        +book(user, event_id, tickets, seat_ids) Booking
        +pay(user, booking_id, outcome) Booking
        +cancel(user, booking_id) Booking
        +list_mine(user) List~Booking~
    }
    class HoldReleaser {
        -UnitOfWork uow
        -SeatLock lock
        -Clock clock
        +release_expired(event_ids) int
    }

    class UserRepository {
        <<interface>>
        +add(user) void
        +get_by_email(email) User
        +get(user_id) User
    }
    class EventRepository {
        <<interface>>
        +add(event) void
        +get(event_id, for_update) Event
        +save(event) void
        +get_by_code(code) Event
        +list_upcoming(now) List~Event~
        +delete(event_id) void
    }
    class SeatRepository {
        <<interface>>
        +add_many(seats) void
        +list_for_event(event_id) List~Seat~
        +pick_available(event_id, count) List~Seat~
        +mark_pending(seat_ids, booking_id) int
        +get_many(seat_ids) List~Seat~
        +mark_booked(seat_ids, booking_id) void
        +release(seat_ids, booking_id) void
        +count_available(event_ids) Dict
        +last_position(event_id) Tuple
    }
    class BookingRepository {
        <<interface>>
        +add(booking) void
        +get(booking_id, for_update) Booking
        +list_for_user(user_id) List~Booking~
        +list_expired_holds(now, event_ids) List~Booking~
        +list_active_for_event(event_id) List~Booking~
        +save(booking) void
    }
    class UnitOfWork {
        <<interface>>
        +UserRepository users
        +EventRepository events
        +SeatRepository seats
        +BookingRepository bookings
        +enter() UnitOfWork
        +commit() void
        +rollback() void
    }
    class SeatLock {
        <<interface>>
        +acquire_all(seat_ids, owner, ttl) bool
        +release_all(seat_ids, owner) void
    }
    class SearchIndex {
        <<interface>>
        +upsert(event) void
        +remove(event_id) void
        +search(criteria, now) List~UUID~
        +rebuild(events) int
    }
    class PaymentGateway {
        <<interface>>
        +charge(reference, amount, token) bool
    }
    class Clock {
        <<interface>>
        +now() datetime
    }
    class PasswordHasher {
        <<interface>>
        +hash(raw) str
        +verify(raw, hashed) bool
    }
    class TokenService {
        <<interface>>
        +issue(user) str
        +decode(token) TokenClaims
    }

    class SqlAlchemyUserRepository
    class SqlAlchemyEventRepository
    class SqlAlchemySeatRepository
    class SqlAlchemyBookingRepository
    class SqlAlchemyUnitOfWork
    class RedisSeatLock {
        -Redis client
        -Script acquire_script
        -Script release_script
    }
    class ElasticsearchEventIndex {
        -Elasticsearch client
        -str index_name
    }
    class DemoPaymentGateway
    class SystemClock
    class BcryptPasswordHasher
    class JwtTokenService {
        -str secret
        -timedelta ttl
    }

    AuthService --> UnitOfWork
    UnitOfWork --> UserRepository
    UnitOfWork --> EventRepository
    UnitOfWork --> SeatRepository
    UnitOfWork --> BookingRepository
    AuthService --> PasswordHasher
    AuthService --> TokenService
    EventService --> UnitOfWork
    EventService --> SearchIndex
    EventService --> Clock
    EventService --> SeatLock : delete releases cancelled holds
    EventService --> HoldReleaser
    SearchService --> SearchIndex
    SearchService --> UnitOfWork
    SearchService --> Clock
    BookingService --> UnitOfWork
    BookingService --> SeatLock
    BookingService --> PaymentGateway
    BookingService --> Clock

    UserRepository <|.. SqlAlchemyUserRepository
    EventRepository <|.. SqlAlchemyEventRepository
    SeatRepository <|.. SqlAlchemySeatRepository
    BookingRepository <|.. SqlAlchemyBookingRepository
    UnitOfWork <|.. SqlAlchemyUnitOfWork
    SeatLock <|.. RedisSeatLock
    SearchIndex <|.. ElasticsearchEventIndex
    PaymentGateway <|.. DemoPaymentGateway
    Clock <|.. SystemClock
    PasswordHasher <|.. BcryptPasswordHasher
    TokenService <|.. JwtTokenService
```

### 2.4 Errors (UML class diagram)

```mermaid
classDiagram
    class DomainError {
        <<abstract>>
        +str message
    }
    DomainError <|-- ValidationError
    DomainError <|-- AuthenticationError
    DomainError <|-- ForbiddenError
    DomainError <|-- NotFoundError
    DomainError <|-- ConflictError
    DomainError <|-- UnavailableError
    ConflictError <|-- DuplicateEventCodeError
    ConflictError <|-- DuplicateEmailError
    ConflictError <|-- SeatUnavailableError
    ConflictError <|-- EventStartedError
    ConflictError <|-- HoldExpiredError
    ConflictError <|-- InvalidBookingStateError
```

A single FastAPI exception handler maps each `DomainError` subclass to its HTTP status (table in 1.5).

### 2.5 Sequence: book seats (lock → pending)

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant R as BookingRouter
    participant S as BookingService
    participant L as RedisSeatLock
    participant DB as Postgres (UoW)

    U->>R: POST /api/events/{id}/book {tickets, seat_ids?}
    R->>S: book(user, event_id, tickets, seat_ids)
    S->>DB: expire_stale_holds(event_id)
    S->>DB: get event, count available seats
    S->>S: TicketCount(tickets, available) / event.has_started(now)
    alt seat_ids not given
        S->>DB: pick_available(event_id, tickets)
    end
    S->>L: acquire_all(seat_ids, owner=user, ttl=5m)
    alt any seat already locked
        L-->>S: false
        S-->>R: SeatUnavailableError (409)
    else all locked
        L-->>S: true
        S->>DB: BEGIN
        S->>DB: UPDATE seats SET status='pending' WHERE id IN (...) AND status='available'
        alt rows updated ≠ tickets
            S->>DB: ROLLBACK
            S->>L: release_all(seat_ids, user)
            S-->>R: SeatUnavailableError (409)
        else ok
            S->>DB: INSERT booking (pending, unit_price, total_price, hold_expires_at)
            S->>DB: COMMIT
            S-->>R: Booking(pending)
            R-->>U: 201 {booking_id, hold_expires_at}
        end
    end
```

### 2.6 Sequence: demo payment (confirm or decline)

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant R as BookingRouter
    participant S as BookingService
    participant P as DemoPaymentGateway
    participant DB as Postgres (UoW)
    participant L as RedisSeatLock

    U->>R: POST /api/bookings/{id}/pay {outcome}
    R->>S: pay(user, booking_id, outcome)
    S->>DB: BEGIN, get_for_update(booking_id)
    S->>S: check owner
    alt already confirmed / failed
        S-->>R: return booking unchanged (idempotent)
    else hold expired
        S->>DB: booking.expire(), release seats, COMMIT
        S->>L: release_all
        S-->>R: HoldExpiredError (409)
    else pending and valid
        S->>P: charge(booking, outcome)
        alt success
            S->>DB: seats → booked, booking.confirm()
        else declined
            S->>DB: seats → available, booking.fail()
        end
        S->>DB: COMMIT
        S->>L: release_all(seat_ids, user)
        S-->>R: Booking
        R-->>U: 200 {status}
    end
```

### 2.7 Sequence: cancel

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant R as BookingRouter
    participant S as BookingService
    participant DB as Postgres (UoW)

    U->>R: POST /api/bookings/{id}/cancel
    R->>S: cancel(user, booking_id)
    S->>DB: BEGIN, get_for_update(booking_id), get event
    S->>S: owner check, then booking.cancel(now, event.starts_at)
    Note right of S: raises Forbidden (not owner),<br/>InvalidBookingState (not confirmed),<br/>EventStarted (event began)
    S->>DB: seats → available, save booking (cancelled)
    S->>DB: COMMIT
    R-->>U: 200 {status: cancelled}
```

### 2.8 Sequence: admin deletes an event

```mermaid
sequenceDiagram
    autonumber
    actor A as Admin
    participant R as EventRouter
    participant E as EventService
    participant DB as Postgres (UoW)
    participant L as RedisSeatLock
    participant X as ElasticsearchEventIndex

    A->>R: DELETE /api/events/{id}
    R->>E: delete(event_id)
    E->>DB: BEGIN, get event (404 if missing)
    E->>DB: list_active_for_event (pending + confirmed), FOR UPDATE
    E->>E: booking.cancel_for_event_removal() for each
    E->>DB: save bookings (cancelled)
    E->>DB: DELETE event (seats cascade)
    E->>DB: COMMIT
    E->>L: release_all for each cancelled booking's seat locks
    E->>X: remove(event_id)
    R-->>A: 204
```

### 2.9 State machines

```mermaid
stateDiagram-v2
    direction LR
    state "Booking" as B {
        [*] --> pending : book (seats locked)
        pending --> confirmed : pay success
        pending --> failed : pay declined
        pending --> expired : hold TTL passed
        confirmed --> cancelled : owner cancels before start
        pending --> cancelled : admin deletes event
        confirmed --> cancelled : admin deletes event
        failed --> [*]
        expired --> [*]
        cancelled --> [*]
    }
```

```mermaid
stateDiagram-v2
    direction LR
    state "Seat" as S {
        [*] --> available : created / add-seats
        available --> pending : booking holds it
        pending --> booked : payment success
        pending --> available : declined / expired
        booked --> available : booking cancelled
    }
```

---

## 3. Database schema (PostgreSQL)

### 3.1 ER diagram

```mermaid
erDiagram
    USERS ||--o{ BOOKINGS : makes
    EVENTS ||--|{ SEATS : has
    EVENTS ||--o{ BOOKINGS : for
    BOOKINGS ||--|{ BOOKING_SEATS : includes
    SEATS ||--o{ BOOKING_SEATS : "booked in"
    BOOKINGS |o--o{ SEATS : "currently holds"

    USERS {
        uuid id PK
        varchar email UK "lower-cased"
        varchar password_hash
        user_role role "user | admin"
        timestamptz created_at
    }

    EVENTS {
        uuid id PK
        varchar code UK
        varchar name
        varchar venue
        event_category category "concert | conference | sports | theatre"
        timestamptz starts_at
        numeric ticket_price "10,2 CHECK >= 0"
        timestamptz created_at
        timestamptz updated_at
    }

    SEATS {
        uuid id PK
        uuid event_id FK "ON DELETE CASCADE"
        varchar row_label "A, B, ..., AA"
        int seat_number "1..seats_per_row"
        seat_status status "available | pending | booked"
        uuid booking_id FK "nullable, current holder"
    }

    BOOKINGS {
        uuid id PK
        uuid user_id FK
        uuid event_id FK "nullable, ON DELETE SET NULL"
        varchar event_code "snapshot"
        varchar event_name "snapshot"
        varchar event_venue "snapshot"
        timestamptz event_starts_at "snapshot"
        int tickets "CHECK >= 1"
        numeric unit_price "price snapshot"
        numeric total_price "unit_price * tickets"
        booking_status status "pending | confirmed | failed | expired | cancelled"
        timestamptz booked_at
        timestamptz hold_expires_at
        timestamptz updated_at
    }

    BOOKING_SEATS {
        uuid booking_id PK, FK "ON DELETE CASCADE"
        varchar seat_label PK "snapshot, e.g. B7"
        uuid seat_id FK "nullable, ON DELETE SET NULL"
        int position "booking order"
    }
```

### 3.2 Constraints and indexes

| Table | Constraint / index | Why |
|---|---|---|
| users | `UNIQUE (email)` | No duplicate accounts |
| events | `UNIQUE (code)` | Unique event code rule, enforced by the DB as well as the service |
| events | `INDEX (starts_at)` | Upcoming-events listing |
| seats | `UNIQUE (event_id, row_label, seat_number)` | No duplicate seat labels, even when add-seats runs at the same time |
| seats | `INDEX (event_id, status)` | Available-seat counts and picking free seats |
| bookings | `INDEX (user_id, booked_at DESC)` | My bookings |
| bookings | `INDEX (event_id, status, hold_expires_at)` | Finding stale pending holds |
| bookings | `CHECK (total_price = unit_price * tickets)` | Booking record rule |
| seats | `booking_id` FK `ON DELETE SET NULL` | Seat's current holder |
| bookings | `event_id` FK `ON DELETE SET NULL` + snapshot columns | Cancelled bookings survive event deletion and still show the event |
| booking_seats | `PK (booking_id, seat_label)`, `seat_id ON DELETE SET NULL` | Permanent record of which seats a booking had, even after the seats are deleted |

`seats.booking_id` points to whichever booking holds the seat **right now** (cleared on release). `booking_seats` keeps the **history**, so a cancelled booking still shows its seats after someone else re-books them or the event is deleted.

### 3.3 Redis keys

| Key | Value | TTL | Purpose |
|---|---|---|---|
| `lock:seat:{seat_id}` | `{user_id}:{token}` | 300 s | Seat hold. Acquired for all seats together by a Lua script (`SET NX EX` each, roll back on first failure). Released by a Lua compare-and-delete, so one user can't release another user's lock. |

### 3.4 Elasticsearch index `events`

| Field | Type | Notes |
|---|---|---|
| `id` | keyword | |
| `code` | keyword | |
| `name` | text (+ `name.keyword`) | full-text, `fuzziness: AUTO` |
| `venue` | text (+ `venue.keyword`) | full-text, `fuzziness: AUTO` |
| `category` | keyword | term filter |
| `starts_at` | date | range filter; search hides past events |
| `ticket_price` | scaled_float (×100) | range filter |

`seats_available` is deliberately **not** stored in the index, because it changes on every booking. It's read from Postgres for the returned IDs.

---

## 4. Planned project layout

```
backend/
  app/
    domain/          # entities, enums, value objects, errors
    ports/           # ABCs: repositories, UoW, SeatLock, SearchIndex, PaymentGateway, Clock, hasher, tokens
    services/        # AuthService, EventService, SearchService, BookingService
    adapters/
      db/            # SQLAlchemy models, repositories, UoW, Alembic migrations
      redis/         # RedisSeatLock + Lua scripts
      search/        # ElasticsearchEventIndex
      security/      # BcryptPasswordHasher, JwtTokenService
      payment/       # DemoPaymentGateway
    api/
      routers/       # auth, events, bookings
      schemas/       # Pydantic request/response models
      dependencies.py
      errors.py      # DomainError → HTTP mapping
    container.py     # composition root (wiring)
    main.py
  tests/
    unit/            # domain + services with fakes
    integration/     # adapters against real Postgres/Redis/ES
    api/             # end-to-end HTTP tests
frontend/            # React SPA; Dockerfile + Caddyfile build the web image
infra/               # OpenTofu: bootstrap (state bucket), modules (network, backend, ci), tests, dev.tfvars
deploy/              # docker-compose.prod.yml, deploy.sh (runs on EC2), ssm-deploy.sh
.github/workflows/   # ci.yml (tests), deploy.yml (main → AWS)
docker-compose.yml
```

---

## 5. Decisions (confirmed)

1. **Seats per row:** fixed at 10 (A1–A10, B1–B10, …).
2. **Deleting an event with bookings:** its `pending` and `confirmed` bookings are cancelled, then the event is deleted. Bookings keep an event snapshot and seat labels.
3. **Updating `starts_at` or `ticket_price`:** existing bookings keep their price snapshot.
4. **Admin creation:** CLI seed command `uv run python -m app.cli create-admin`.
5. **Hold TTL:** 5 minutes (Redis `EX 300`, `hold_expires_at = booked_at + 5 min`).
6. **AWS:** region `ap-south-1`, one EC2 host with Caddy at `35-154-17-18.sslip.io` (CloudFront was blocked on the account), deploys through GitHub Actions with OIDC.
7. **Tooling:** Python 3.12 with `uv`.
