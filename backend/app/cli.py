"""Admin command line. Usage:

    uv run python -m app.cli create-admin --email root@example.com [--password ...]
    uv run python -m app.cli reindex
    uv run python -m app.cli seed-demo

Without --password the password is prompted for, so it stays out of shell history.
`reindex` rebuilds the Elasticsearch index from Postgres (e.g. after the index was lost).
`seed-demo` adds sample upcoming events and the shared demo admin (DEMO_ADMIN_EMAIL /
DEMO_ADMIN_PASSWORD below); safe to run again (existing codes and the admin are skipped).
"""

import argparse
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from getpass import getpass

import pydantic

from app.api.schemas.auth import Credentials
from app.config import Settings
from app.container import Container
from app.domain.errors import DomainError, DuplicateEmailError, DuplicateEventCodeError
from app.domain.event import Category, EventDetails

# shortcut: a fixed, public admin login so reviewers can try the console; replace it with
# `create-admin` (prompted password) before real users touch the site.
DEMO_ADMIN_EMAIL = "admin@example.com"
DEMO_ADMIN_PASSWORD = "Admin@12345"

# (code, name, venue, category, days from now, price, seats)
_DEMO_EVENTS = (
    ("ROCK-NIGHT", "Rock Night Live", "City Arena", Category.CONCERT, 7, "1499.00", 60),
    ("JAZZ-EVE", "Evening Jazz Session", "Riverside Lounge", Category.CONCERT, 21, "899.00", 30),
    ("DEVCONF", "Developers Conference", "City Convention Centre", Category.CONFERENCE, 30, "2500.00", 100),
    ("CRICKET-FINAL", "City Cricket Final", "Harbour Stadium", Category.SPORTS, 14, "3200.00", 120),
    ("HAMLET", "Hamlet", "Old Town Theatre", Category.THEATRE, 10, "650.00", 40),
    ("COMEDY-UP", "Stand-up Comedy Night", "The Laugh Club", Category.THEATRE, 5, "499.00", 25),
)


def _create_admin(args: argparse.Namespace) -> int:
    password = args.password or getpass("Admin password: ")
    try:
        # Same rules as public registration (valid email, 8-72 character password).
        credentials = Credentials(email=args.email, password=password)
    except pydantic.ValidationError as error:
        messages = "; ".join(e["msg"] for e in error.errors())
        print(f"Error: {messages}", file=sys.stderr)
        return 1

    container = Container(Settings())
    try:
        admin = container.auth_service().create_admin(credentials.email, credentials.password)
    except DomainError as error:
        print(f"Error: {error.message}", file=sys.stderr)
        return 1
    finally:
        container.close()

    print(f"Admin created: {admin.email}")
    return 0


def _reindex(_args: argparse.Namespace) -> int:
    container = Container(Settings())
    try:
        count = container.event_service().reindex()
    finally:
        container.close()
    print(f"Indexed {count} events")
    return 0


def _seed_demo(_args: argparse.Namespace) -> int:
    container = Container(Settings())
    created = 0
    # 6:30 pm India time (a fixed offset: the slim image has no tz database), like real listings.
    india = timezone(timedelta(hours=5, minutes=30))
    today = datetime.now(india).replace(hour=18, minute=30, second=0, microsecond=0)
    try:
        events = container.event_service()
        for code, name, venue, category, days, price, seats in _DEMO_EVENTS:
            details = EventDetails(
                code=code, name=name, venue=venue, category=category,
                starts_at=today + timedelta(days=days), ticket_price=Decimal(price),
            )
            try:
                events.create(details, total_seats=seats)
                created += 1
            except DuplicateEventCodeError:
                pass
        try:
            container.auth_service().create_admin(DEMO_ADMIN_EMAIL, DEMO_ADMIN_PASSWORD)
            admin_note = ""
        except DuplicateEmailError:
            admin_note = " (already existed)"
    finally:
        container.close()
    print(f"Created {created} demo events ({len(_DEMO_EVENTS) - created} already existed)")
    print(f"Demo admin: {DEMO_ADMIN_EMAIL}{admin_note}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="app.cli")
    commands = parser.add_subparsers(dest="command", required=True)

    create_admin = commands.add_parser("create-admin", help="create an admin user")
    create_admin.add_argument("--email", required=True)
    create_admin.add_argument("--password", help="omit to be prompted")
    create_admin.set_defaults(handler=_create_admin)

    reindex = commands.add_parser("reindex", help="rebuild the search index from the database")
    reindex.set_defaults(handler=_reindex)

    seed_demo = commands.add_parser("seed-demo", help="add sample upcoming events and the demo admin")
    seed_demo.set_defaults(handler=_seed_demo)

    args = parser.parse_args(argv)
    return args.handler(args)


if __name__ == "__main__":
    sys.exit(main())
