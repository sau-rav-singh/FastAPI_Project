from fastapi_service_core import create_app
from fastapi_swagger_ui_theme import setup_swagger_ui_theme

from swiggy_order_service.routes import router

app = create_app(
    service_name="swiggy-order-service",
    title="Swiggy Order Service",
    description="Internal API for managing orders.Handles creation and tracking of delivery system",
    version="1.0.0",
    router=router,
    docs_url=None,
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

setup_swagger_ui_theme(app, docs_path="/docs")
