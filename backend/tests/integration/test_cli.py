"""Admin CLI: `create-admin` (the only way to create an admin) and `reindex`."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.cli import main
from app.domain.event import Category, EventDetails
from app.ports.search_index import SearchCriteria
from app.domain.user import User


def _stored_user(uow, email) -> User | None:
    with uow:
        return uow.users.get_by_email(email)


def test_create_admin_with_password_flag(uow, capsys):
    exit_code = main(["create-admin", "--email", "Root@Example.com", "--password", "s3cret-pass"])

    assert exit_code == 0
    assert _stored_user(uow, "root@example.com").is_admin()
    assert "root@example.com" in capsys.readouterr().out


def test_create_admin_prompts_for_password_when_flag_missing(uow, monkeypatch):
    monkeypatch.setattr("app.cli.getpass", lambda prompt: "s3cret-pass")

    assert main(["create-admin", "--email", "root@example.com"]) == 0
    assert _stored_user(uow, "root@example.com").is_admin()


def test_create_admin_with_taken_email_fails_cleanly(uow, capsys):
    main(["create-admin", "--email", "root@example.com", "--password", "s3cret-pass"])

    exit_code = main(["create-admin", "--email", "root@example.com", "--password", "s3cret-pass"])

    assert exit_code == 1
    assert "Email is already registered" in capsys.readouterr().err


def test_create_admin_rejects_short_password(uow, capsys):
    exit_code = main(["create-admin", "--email", "root@example.com", "--password", "short"])

    assert exit_code == 1
    assert _stored_user(uow, "root@example.com") is None
    assert "at least 8" in capsys.readouterr().err


def test_reindex_rebuilds_search_from_postgres(container, capsys):
    starts_at = datetime.now(UTC) + timedelta(days=5)
    for code in ("ONE", "TWO"):
        details = EventDetails(
            code=code, name="Rock Night", venue="Arena", category=Category.CONCERT,
            starts_at=starts_at, ticket_price=Decimal("10"),
        )
        container.event_service().create(details, total_seats=1)
    container.search_index.rebuild([])  # simulate a lost / out-of-sync index

    assert main(["reindex"]) == 0

    assert "Indexed 2 events" in capsys.readouterr().out
    found = container.search_service().search(SearchCriteria(query="rock"))
    assert sorted(summary.event.code for summary in found) == ["ONE", "TWO"]
