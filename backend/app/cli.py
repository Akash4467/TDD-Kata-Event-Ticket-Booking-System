"""Admin command line. Usage:

    uv run python -m app.cli create-admin --email root@example.com [--password ...]
    uv run python -m app.cli reindex

Without --password the password is prompted for, so it stays out of shell history.
`reindex` rebuilds the Elasticsearch index from Postgres (e.g. after the index was lost).
"""

import argparse
import sys
from getpass import getpass

import pydantic

from app.api.schemas.auth import Credentials
from app.config import Settings
from app.container import Container
from app.domain.errors import DomainError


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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="app.cli")
    commands = parser.add_subparsers(dest="command", required=True)

    create_admin = commands.add_parser("create-admin", help="create an admin user")
    create_admin.add_argument("--email", required=True)
    create_admin.add_argument("--password", help="omit to be prompted")
    create_admin.set_defaults(handler=_create_admin)

    reindex = commands.add_parser("reindex", help="rebuild the search index from the database")
    reindex.set_defaults(handler=_reindex)

    args = parser.parse_args(argv)
    return args.handler(args)


if __name__ == "__main__":
    sys.exit(main())
