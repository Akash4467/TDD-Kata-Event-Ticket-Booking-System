"""Elasticsearch-backed event search: full text with typo tolerance plus structured filters.

Only stable event fields are indexed; seat availability changes on every booking, so it is
read from Postgres for the ids a search returns.
"""

import logging
from collections.abc import Iterable
from datetime import datetime
from uuid import UUID

from elasticsearch import ApiError, Elasticsearch, TransportError, helpers

from app.domain.errors import UnavailableError
from app.domain.event import Event
from app.ports.search_index import SearchCriteria, SearchIndex

logger = logging.getLogger(__name__)

_ES_ERRORS = (ApiError, TransportError)

# shortcut: no paging, one search returns at most 100 events; add from/size paging when catalogues grow.
_MAX_RESULTS = 100

_MAPPINGS = {
    "dynamic": "strict",
    "properties": {
        "code": {"type": "keyword"},
        "name": {"type": "text", "fields": {"keyword": {"type": "keyword"}}},
        "venue": {"type": "text", "fields": {"keyword": {"type": "keyword"}}},
        "category": {"type": "keyword"},
        "starts_at": {"type": "date"},
        "ticket_price": {"type": "scaled_float", "scaling_factor": 100},
    },
}


class ElasticsearchEventIndex(SearchIndex):
    def __init__(self, client: Elasticsearch, index_name: str, refresh_on_write: bool = False) -> None:
        self._client = client
        self._index = index_name
        # Tests need writes visible at once; in production the 1s refresh interval is fine.
        self._refresh = refresh_on_write
        self._index_ready = False

    def upsert(self, event: Event) -> None:
        try:
            self._ensure_index()
            self._client.index(
                index=self._index, id=str(event.id), document=self._document(event), refresh=self._refresh
            )
        except _ES_ERRORS:
            logger.exception("Could not index event %s; run `app.cli reindex` to repair", event.id)

    def remove(self, event_id: UUID) -> None:
        try:
            self._client.options(ignore_status=404).delete(
                index=self._index, id=str(event_id), refresh=self._refresh
            )
        except _ES_ERRORS:
            logger.exception("Could not remove event %s from index; run `app.cli reindex`", event_id)

    def search(self, criteria: SearchCriteria, now: datetime) -> list[UUID]:
        try:
            self._ensure_index()
            response = self._client.search(
                index=self._index,
                query=self._query(criteria, now),
                sort=(["_score"] if criteria.query else []) + [{"starts_at": "asc"}],
                size=_MAX_RESULTS,
                source=False,
            )
        except _ES_ERRORS as error:
            raise UnavailableError("Search is temporarily unavailable") from error
        return [UUID(hit["_id"]) for hit in response["hits"]["hits"]]

    def rebuild(self, events: Iterable[Event]) -> int:
        self._client.options(ignore_status=404).indices.delete(index=self._index)
        self._index_ready = False
        self._ensure_index()
        actions = (
            {"_index": self._index, "_id": str(event.id), "_source": self._document(event)} for event in events
        )
        indexed, _ = helpers.bulk(self._client, actions, refresh=True)
        return indexed

    def _ensure_index(self) -> None:
        if self._index_ready:
            return
        if not self._client.indices.exists(index=self._index):
            # 400 = another process created it first; that's fine.
            self._client.options(ignore_status=400).indices.create(index=self._index, mappings=_MAPPINGS)
        self._index_ready = True

    @staticmethod
    def _document(event: Event) -> dict:
        return {
            "code": event.code,
            "name": event.name,
            "venue": event.venue,
            "category": event.category.value,
            "starts_at": event.starts_at.isoformat(),
            "ticket_price": float(event.ticket_price),
        }

    @staticmethod
    def _query(criteria: SearchCriteria, now: datetime) -> dict:
        filters: list[dict] = [{"range": {"starts_at": {"gt": now.isoformat()}}}]
        if criteria.category:
            filters.append({"term": {"category": criteria.category.value}})
        if criteria.date_from:
            filters.append({"range": {"starts_at": {"gte": criteria.date_from.isoformat()}}})
        if criteria.date_to:
            filters.append({"range": {"starts_at": {"lte": criteria.date_to.isoformat()}}})
        if criteria.price_min is not None:
            filters.append({"range": {"ticket_price": {"gte": float(criteria.price_min)}}})
        if criteria.price_max is not None:
            filters.append({"range": {"ticket_price": {"lte": float(criteria.price_max)}}})

        must = (
            {
                "multi_match": {
                    "query": criteria.query,
                    "fields": ["name^3", "venue^2", "code"],
                    "fuzziness": "AUTO",
                    "operator": "and",
                }
            }
            if criteria.query
            else {"match_all": {}}
        )
        return {"bool": {"must": must, "filter": filters}}
