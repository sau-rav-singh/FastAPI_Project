from fastapi_service_core import create_app
from fastapi_swagger_ui_theme import setup_swagger_ui_theme

from pincode_lookup.routes import router
from pincode_lookup.exceptions import (
    InvalidPinCodeError,
    PinCodeNotFoundError,
    invalid_pincode_handler,
    pincode_not_found_handler,
)

app = create_app(
    service_name="pincode-lookup",
    title="Pincode Lookup API",
    description="Auto fill city and state from Indian Pincode during checkout",
    version="1.0.0",
    router=router,
    docs_url=None,
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

# Register exception handlers
app.add_exception_handler(PinCodeNotFoundError, pincode_not_found_handler)
app.add_exception_handler(InvalidPinCodeError, invalid_pincode_handler)

setup_swagger_ui_theme(app, docs_path="/docs")
