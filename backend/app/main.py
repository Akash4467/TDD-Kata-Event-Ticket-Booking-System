"""Application factory: builds the FastAPI app, wires the container and mounts every router."""

from fastapi import FastAPI

from app.api.errors import DomainErrorHandler
from app.api.routers import health
from app.config import Settings
from app.container import Container


def create_app(container: Container | None = None) -> FastAPI:
    app = FastAPI(title="Event Ticket Booking API")
    app.state.container = container or Container(Settings())
    DomainErrorHandler().register(app)
    app.include_router(health.router)
    return app


app = create_app()
