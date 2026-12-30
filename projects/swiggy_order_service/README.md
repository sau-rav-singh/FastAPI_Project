# Swiggy Order Service

Learning FastAPI service that demonstrates basic health, metadata, order, and
request-inspection endpoints. The order and statistics responses are sample
data; this service does not currently store or modify orders.

## Run locally

From the repository root:

```powershell
uv sync --all-packages
uv run --project projects\swiggy_order_service swiggy-order-service
```

The service listens on `http://127.0.0.1:8000` by default. Override the host or
port with `HOST` or `PORT`:

```powershell
$env:PORT = "8002"
uv run --project projects\swiggy_order_service swiggy-order-service
```

Interactive API documentation is at
[`http://127.0.0.1:8000/docs`](http://127.0.0.1:8000/docs); ReDoc is at
[`http://127.0.0.1:8000/redoc`](http://127.0.0.1:8000/redoc).

## Endpoints

All endpoints currently use `GET` and return JSON.

| Endpoint | Purpose |
| --- | --- |
| `/` | Basic service health and welcome message. |
| `/about` | Service metadata: team, region, and API version. |
| `/orders` | Sample list of recent orders. |
| `/orders/active` | Sample list of active orders; currently includes an order out for delivery. |
| `/order/status` | Sample aggregate statistics for today's orders and the top city. |
| `/debug/request_info` | Echoes request details, including method, URL, headers, path parameters, and query parameters. |

### Example responses

`GET /`

```json
{
  "message": "Welcome to Swiggy order service",
  "status": "healthy!!"
}
```

`GET /orders`

```json
{
  "orders": [
    {"id": 1, "item": "Butter Chicken", "status": "delivered"},
    {"id": 2, "item": "Masala Dosa", "status": "preparing"},
    {"id": 3, "item": "Paneer Tikka", "status": "delivered"}
  ]
}
```

`GET /orders/active`

```json
{
  "active_orders": [
    {"id": 1, "item": "Masala Dosa", "status": "out for delivery"}
  ]
}
```

`GET /order/status`

```json
{
  "total_today": 340233,
  "top_city": "Bengaluru"
}
```

`/debug/request_info` is intended for local learning and debugging. Its response
includes request headers, so do not expose this endpoint publicly or send it
credentials or other sensitive headers.

## Shared service behavior

The application is created with `fastapi-service-core`, which supplies the
shared request logging and JSON logging setup. See the repository
[README](../../README.md) for workspace setup and the technical logging details.
