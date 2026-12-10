"""Event endpoints. Browsing needs a logged-in user; changes need an admin."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from app.api.dependencies import get_current_user, get_event_service, get_search_service, require_admin
from app.api.schemas.events import (
    AddSeatsRequest,
    CreateEventRequest,
    EventDetailResponse,
    EventDetailsRequest,
    EventResponse,
    SearchParams,
)
from app.services.event_service import EventService
from app.services.search_service import SearchService

router = APIRouter(prefix="/api/events", tags=["events"])

user_only = [Depends(get_current_user)]
admin_only = [Depends(require_admin)]


@router.get("", response_model=list[EventResponse], dependencies=user_only)
def list_upcoming(events: EventService = Depends(get_event_service)) -> list[EventResponse]:
    return [EventResponse.from_summary(summary) for summary in events.list_upcoming()]


# Declared before /{event_id} so "search" is never read as an event id.
@router.get("/search", response_model=list[EventResponse], dependencies=user_only)
def search_events(
    params: Annotated[SearchParams, Query()], search: SearchService = Depends(get_search_service)
) -> list[EventResponse]:
    return [EventResponse.from_summary(summary) for summary in search.search(params.to_criteria())]


@router.get("/{event_id}", response_model=EventDetailResponse, dependencies=user_only)
def get_event(event_id: UUID, events: EventService = Depends(get_event_service)) -> EventDetailResponse:
    return EventDetailResponse.from_detail(events.get(event_id))


@router.post("", status_code=status.HTTP_201_CREATED, response_model=EventResponse, dependencies=admin_only)
def create_event(body: CreateEventRequest, events: EventService = Depends(get_event_service)) -> EventResponse:
    return EventResponse.from_summary(events.create(body.to_domain(), body.total_seats))


@router.put("/{event_id}", response_model=EventResponse, dependencies=admin_only)
def update_event(
    event_id: UUID, body: EventDetailsRequest, events: EventService = Depends(get_event_service)
) -> EventResponse:
    return EventResponse.from_summary(events.update(event_id, body.to_domain()))


@router.post("/{event_id}/add-seats", response_model=EventResponse, dependencies=admin_only)
def add_seats(
    event_id: UUID, body: AddSeatsRequest, events: EventService = Depends(get_event_service)
) -> EventResponse:
    return EventResponse.from_summary(events.add_seats(event_id, body.seats))


@router.delete("/{event_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=admin_only)
def delete_event(event_id: UUID, events: EventService = Depends(get_event_service)) -> None:
    """Cancels the event's pending and confirmed bookings, then deletes the event and its seats."""
    events.delete(event_id)
