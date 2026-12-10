"""Application factory: builds the FastAPI app and mounts every router."""

from fastapi import FastAPI

from app.api.routers import health


def create_app() -> FastAPI:
    app = FastAPI(title="Event Ticket Booking API")
    app.include_router(health.router)
    return app


app = create_app()
