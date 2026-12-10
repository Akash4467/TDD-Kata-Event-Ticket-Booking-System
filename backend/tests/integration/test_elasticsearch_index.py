"""ElasticsearchEventIndex against the real Elasticsearch container."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from elasticsearch import Elasticsearch

from app.adapters.search.elasticsearch_index import ElasticsearchEventIndex
from app.domain.errors import UnavailableError
from app.domain.event import Category, Event, EventDetails
from app.ports.search_index import SearchCriteria

NOW = datetime(2027, 1, 1, 12, 0, tzinfo=UTC)


def make_event(code, name="Rock Night", venue="Arena", category=Category.CONCERT, days=10, price="50"):
    return Event.create(
        EventDetails(
            code=code,
            name=name,
            venue=venue,
            category=category,
            starts_at=NOW + timedelta(days=days),
            ticket_price=Decimal(price),
        )
    )


def search(index, **criteria):
    return index.search(SearchCriteria(**criteria), now=NOW)


@pytest.fixture
def events(search_index):
    """A small catalogue covering every filter."""
    catalogue = {
        "rock": make_event("ROCK", name="Rock Night", venue="Arena", days=3, price="50"),
        "jazz": make_event("JAZZ", name="Jazz Evening", venue="Blue Hall", days=7, price="30"),
        "tech": make_event("TECH", name="PyCon India", venue="Expo Centre", category=Category.CONFERENCE, days=20, price="120"),
        "past": make_event("OLD", name="Rock Classics", venue="Arena", days=-1, price="40"),
    }
    for event in catalogue.values():
        search_index.upsert(event)
    return catalogue


def test_text_search_matches_name(search_index, events):
    assert search(search_index, query="jazz") == [events["jazz"].id]


def test_text_search_tolerates_typos(search_index, events):
    assert search(search_index, query="Rokc Nigth") == [events["rock"].id]


def test_text_search_matches_venue(search_index, events):
    assert search(search_index, query="expo") == [events["tech"].id]


def test_category_filter(search_index, events):
    assert search(search_index, category=Category.CONFERENCE) == [events["tech"].id]


def test_price_range_filter(search_index, events):
    found = search(search_index, price_min=Decimal("40"), price_max=Decimal("100"))

    assert found == [events["rock"].id]


def test_date_range_filter(search_index, events):
    found = search(search_index, date_from=NOW + timedelta(days=5), date_to=NOW + timedelta(days=30))

    assert found == [events["jazz"].id, events["tech"].id]


def test_no_criteria_lists_upcoming_soonest_first_and_skips_past(search_index, events):
    assert search(search_index) == [events["rock"].id, events["jazz"].id, events["tech"].id]


def test_upsert_replaces_existing_document(search_index, events):
    jazz = events["jazz"]
    jazz.update_details(make_event("JAZZ", name="Blues Evening", venue="Blue Hall").details)

    search_index.upsert(jazz)

    assert search(search_index, query="jazz") == []
    assert search(search_index, query="blues") == [jazz.id]


def test_remove_deletes_document(search_index, events):
    search_index.remove(events["jazz"].id)

    assert events["jazz"].id not in search(search_index)


def test_rebuild_replaces_everything(search_index, events):
    fresh = make_event("FRESH", name="Fresh Festival")

    assert search_index.rebuild([fresh]) == 1
    assert search(search_index) == [fresh.id]


def test_unreachable_index_fails_search_but_not_writes():
    client = Elasticsearch("http://127.0.0.1:1", request_timeout=1, max_retries=0)
    index = ElasticsearchEventIndex(client, "events_test", refresh_on_write=True)

    index.upsert(make_event("ROCK"))  # logged, not raised
    index.remove(make_event("ROCK").id)

    with pytest.raises(UnavailableError):
        index.search(SearchCriteria(), now=NOW)
