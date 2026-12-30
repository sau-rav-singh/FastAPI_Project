from fastapi_service_core import create_app
from fastapi_swagger_ui_theme import setup_swagger_ui_theme

from chai_point.routes import router

app = create_app(
    service_name="chai-point",
    title="Chai Point Menu API",
    description="Read only Menu API for Kiosk displays and mobile app",
    version="1.0.0",
    router=router,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

setup_swagger_ui_theme(app, docs_path="/docs-dark")
