from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi_service_core import create_app
from fastapi_swagger_ui_theme import setup_swagger_ui_theme

from amazon.auth import validate_auth_configuration
from amazon.routes import router


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    validate_auth_configuration()
    yield


app = create_app(
    service_name="amazon",
    title="Amazon API",
    description="Product catalog, customer accounts, shopping carts, orders, and Stripe Checkout",
    version="1.0.0",
    router=router,
    docs_url=None,
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

setup_swagger_ui_theme(app, docs_path="/docs")

STATIC_DIR = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
