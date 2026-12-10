"""Application factory: builds the FastAPI app, wires the container and mounts every router.

Run with: uvicorn --factory app.main:create_app
"""

from fastapi import FastAPI

from app.api.errors import DomainErrorHandler, RequestValidationHandler
from app.api.routers import auth, bookings, events, health
from app.config import Settings
from app.container import Container


def create_app(container: Container | None = None) -> FastAPI:
    app = FastAPI(title="Event Ticket Booking API")
    app.state.container = container or Container(Settings())
    DomainErrorHandler().register(app)
    RequestValidationHandler().register(app)
    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(events.router)
    app.include_router(bookings.router)
    return app
