"""HTTP routes for the Swiggy order service."""

from fastapi import APIRouter, Request

router = APIRouter()


@router.get("/")
def read_root():
    """Root endpoint - performs a simple health check."""
    return {
        "message": "Welcome to Swiggy order service",
        "status": "healthy!!",
    }


@router.get("/about")
def about():
    """Returns API metadata."""
    return {
        "service": "order service",
        "team": "backend platform",
        "region": "AP South 1",
        "version": "1.0.0",
    }


@router.get("/orders",
    tags=["orders"])
def list_orders():
    """List recent orders."""
    return {
        "orders": [
            {"id": 1, "item": "Butter Chicken", "status": "delivered"},
            {"id": 2, "item": "Masala Dosa", "status": "preparing"},
            {"id": 3, "item": "Paneer Tikka", "status": "delivered"},
        ],
    }


@router.get("/orders/active",
    summary="Get active orders",
    description="Returns all orders that are currently in the system being prepared or are out for delivery.",
    tags=["orders"],
    response_description="A list of active order objects",
    deprecated=False,
)
def get_active_orders():
    """Get active orders endpoint."""
    return {
        "active_orders": [
            {"id": 1, "item": "Masala Dosa", "status": "out for delivery"},
        ],
    }


@router.get("/order/status",
    tags=["orders"],
)
def get_order_status():
    """Get order status - admin stats."""
    return {
        "total_today": 340_233,
        "top_city": "Bengaluru",
    }


@router.get("/debug/request_info")
def request_info(request: Request):
    """Inspect the raw request object."""
    return {
        "method": request.method,
        "url": str(request.url),
        "headers": dict(request.headers),
        "path_params": request.path_params,
        "query_params": dict(request.query_params),
    }
