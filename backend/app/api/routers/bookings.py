"""Booking endpoints. Every route needs a logged-in user."""

from uuid import UUID

from fastapi import APIRouter, Depends, status

from app.api.dependencies import get_booking_service, get_current_user
from app.api.schemas.bookings import BookingResponse, BookRequest
from app.domain.user import User
from app.services.booking_service import BookingService

router = APIRouter(prefix="/api", tags=["bookings"])


@router.post("/events/{event_id}/book", status_code=status.HTTP_201_CREATED, response_model=BookingResponse)
def book(
    event_id: UUID,
    body: BookRequest,
    user: User = Depends(get_current_user),
    bookings: BookingService = Depends(get_booking_service),
) -> BookingResponse:
    """Hold seats for 5 minutes as a pending booking (pay to confirm)."""
    return BookingResponse.from_domain(bookings.book(user, event_id, body.tickets, body.seat_ids))
