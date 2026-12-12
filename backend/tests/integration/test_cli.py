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


def test_seed_demo_creates_upcoming_events_with_seats_and_search(container, capsys):
    assert main(["seed-demo"]) == 0

    upcoming = container.event_service().list_upcoming()
    assert len(upcoming) >= 4
    assert {summary.event.category for summary in upcoming} == set(Category)
    assert all(summary.seats_available > 0 for summary in upcoming)
    assert container.search_service().search(SearchCriteria())  # indexed too
    assert f"Created {len(upcoming)} demo events" in capsys.readouterr().out


def test_seed_demo_twice_does_not_duplicate(container, capsys):
    main(["seed-demo"])
    count = len(container.event_service().list_upcoming())

    assert main(["seed-demo"]) == 0

    assert len(container.event_service().list_upcoming()) == count
    assert f"Created 0 demo events ({count} already existed)" in capsys.readouterr().out


def test_seed_demo_creates_the_shared_demo_admin(container, capsys):
    from app.cli import DEMO_ADMIN_EMAIL, DEMO_ADMIN_PASSWORD

    assert main(["seed-demo"]) == 0

    auth = container.auth_service()
    assert auth.authenticate(auth.login(DEMO_ADMIN_EMAIL, DEMO_ADMIN_PASSWORD)).is_admin()
    assert f"Demo admin: {DEMO_ADMIN_EMAIL}" in capsys.readouterr().out


def test_seed_demo_twice_keeps_one_demo_admin(container, capsys):
    main(["seed-demo"])

    assert main(["seed-demo"]) == 0
    assert "Demo admin: admin@example.com (already existed)" in capsys.readouterr().out


def test_seed_demo_events_start_at_half_past_six_in_the_evening_india_time(container):
    from datetime import timezone

    main(["seed-demo"])

    india = timezone(timedelta(hours=5, minutes=30))
    local_times = {summary.event.starts_at.astimezone(india).strftime("%H:%M") for summary in container.event_service().list_upcoming()}
    assert local_times == {"18:30"}
