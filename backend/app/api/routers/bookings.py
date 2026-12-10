"""Booking endpoints. Every route needs a logged-in user."""

from uuid import UUID

from fastapi import APIRouter, Depends, status

from app.api.dependencies import get_booking_service, get_current_user
from app.api.schemas.bookings import BookingResponse, BookRequest, PayRequest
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


@router.post("/bookings/{booking_id}/pay", response_model=BookingResponse)
def pay(
    booking_id: UUID,
    body: PayRequest,
    user: User = Depends(get_current_user),
    bookings: BookingService = Depends(get_booking_service),
) -> BookingResponse:
    """Demo payment for a pending booking. Repeating it returns the same result."""
    return BookingResponse.from_domain(bookings.pay(user, booking_id, body.outcome))


@router.get("/bookings/me", response_model=list[BookingResponse])
def my_bookings(
    user: User = Depends(get_current_user),
    bookings: BookingService = Depends(get_booking_service),
) -> list[BookingResponse]:
    return [BookingResponse.from_domain(booking) for booking in bookings.list_mine(user)]


@router.post("/bookings/{booking_id}/cancel", response_model=BookingResponse)
def cancel(
    booking_id: UUID,
    user: User = Depends(get_current_user),
    bookings: BookingService = Depends(get_booking_service),
) -> BookingResponse:
    """Cancel your own confirmed booking before the event starts."""
    return BookingResponse.from_domain(bookings.cancel(user, booking_id))
