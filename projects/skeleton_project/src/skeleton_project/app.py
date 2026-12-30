from fastapi_service_core import create_app
from fastapi_swagger_ui_theme import setup_swagger_ui_theme

from skeleton_project.routes import router

app = create_app(
    service_name="skeleton-project",
    title="Skeleton Project API",
    description="Starter API for a new service",
    version="1.0.0",
    router=router,
    docs_url=None,
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

setup_swagger_ui_theme(app, docs_path="/docs")
