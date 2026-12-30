"""Reusable FastAPI application factory for services in this repository."""

from fastapi import APIRouter, FastAPI
from starlette.types import Lifespan

from fastapi_service_core.logging_setup import configure_logging
from fastapi_service_core.request_logging import RequestLoggingMiddleware


def create_app(
    *,
    service_name: str,
    title: str,
    description: str,
    version: str,
    router: APIRouter,
    docs_url: str | None = None,
    redoc_url: str | None = "/redoc",
    openapi_url: str | None = "/openapi.json",
    lifespan: Lifespan[FastAPI] | None = None,
) -> FastAPI:
    configure_logging(service_name=service_name)
    app = FastAPI(
        title=title,
        description=description,
        version=version,
        docs_url=docs_url,
        redoc_url=redoc_url,
        openapi_url=openapi_url,
        lifespan=lifespan,
    )
    app.add_middleware(RequestLoggingMiddleware)
    app.include_router(router)
    return app
