# FastAPI learning monorepo

This repository is a uv workspace containing independent FastAPI services, a
reusable service skeleton, and one shared package for application setup and
JSON logging. Each service has its own project metadata and source package;
the services share the workspace lockfile and `fastapi-service-core`.

## Repository structure

```text
pyproject.toml                    # Workspace configuration only
uv.lock                           # One lockfile for all workspace members
packages/
  fastapi_service_core/
    pyproject.toml
    src/fastapi_service_core/
      app.py
      logging_setup.py
      request_logging.py
projects/
  skeleton_project/                # Template; not installed as a service
    pyproject.toml
    src/skeleton_project/
      app.py
      routes.py
      server.py
  swiggy_order_service/
    pyproject.toml
    src/swiggy_order_service/
      app.py
      routes.py
      server.py
  chai_point/
    pyproject.toml
    src/chai_point/
      app.py
      routes.py
      data.py
      models.py
      server.py
  pincode_lookup/
    pyproject.toml
    src/pincode_lookup/
      app.py
      routes.py
      data.py
      models.py
      exceptions.py
      server.py
  live_poll/
    pyproject.toml
    src/live_poll/
      app.py
      routes.py
      database.py
      models.py
      ws_manager.py
      static/
  task_crud/
    pyproject.toml
    src/task_crud/
      app.py
      routes.py
      auth.py
      models.py
      store.py
      static/
    frontend/                       # React/Vite source; production output in static/react/
  quick_notes/
    pyproject.toml
    src/quick_notes/
      app.py
      routes.py
      database.py
      auth.py
      models.py
      store.py
      static/                       # Responsive notes UI
scripts/
  create_service.py                # Generates a service from the skeleton
logs/                             # Ignored by Git; shared log directory
```

The root `pyproject.toml` is a virtual workspace manifest, not an application
project. Its member globs include every package under `packages/` and every
service under `projects/` that has a `pyproject.toml`, except for the
`projects/skeleton_project` template. Each service and shared package has its
own `pyproject.toml`; uv resolves them together into the root `uv.lock` and
uses the root `.venv`.

## Install and run services

From the repository root, install all workspace members:

```powershell
uv sync --all-packages
```

Run Swiggy Order Service:

```powershell
uv run --project projects\swiggy_order_service swiggy-order-service
```

Run Chai Point Menu Service:

```powershell
uv run --project projects\chai_point chai-point
```

Run Pincode Lookup Service:

```powershell
uv run --project projects\pincode_lookup pincode-lookup
```

Run Live Poll:

```powershell
uv run --project projects\live_poll live-poll
```

Run To Do Task Manager:

```powershell
uv run --project projects\task_crud task-crud
```

Run Quick Notes:

```powershell
uv run --project projects\quick_notes quick-notes
```

Run Amazon:

```powershell
uv run --project projects\amazon amazon-admin
uv run --project projects\amazon amazon
```

Swiggy defaults to `127.0.0.1:8000`. Chai Point and Pincode Lookup default to
`127.0.0.1:8000`; set `PORT` to a different value when running multiple
services at once. An IDE run configuration can target the service's
`server.py` file. Service server modules use Uvicorn reload for
learning-time development.

## Services

For production deployment of only Task CRUD and Quick Notes on a small Oracle
Cloud VM, follow [DEPLOYMENT.md](DEPLOYMENT.md). It covers secrets, Atlas,
HTTPS, service startup, and updates.

### Quick Notes
Responsive, account-based notes app with MongoDB-persisted notes for access
across devices. Uses its own `.env` configuration and separate collections;
copy Live Poll's Mongo settings there to use the same database. Includes
search, color-coded notes, pinning, archiving, autosave, and an adaptive
desktop/mobile interface. Its README documents the future PostgreSQL migration path.

### Amazon
Full-stack e-commerce app with a customer storefront, account registration and
JWT authentication, admin-only product management, searchable and paginated
catalog, per-customer carts and order history, and Stripe Checkout with
signature-verified webhooks and inventory reservations. See
[projects/amazon/README.md](projects/amazon/README.md) for setup, environment
configuration, and Stripe test-mode instructions.

### Swiggy Order Service
Demo service with order management endpoints:
- `GET /` - Welcome message
- `GET /about` - API metadata
- `GET /orders` - List recent orders
- `GET /orders/active` - Get active orders
- `GET /order/status` - Admin stats
- `GET /debug/request_info` - Inspect raw request object

### Chai Point Menu Service
Read-only menu API for kiosk displays and mobile apps:
- `GET /` - Welcome message
- `GET /menu` - Get full menu or filter by category (chai, filter_coffee, black_chai, green_tea_herbal, shakes_coolers, combos)
- `GET /menu/{item_id}` - Get specific menu item by ID

Uses Pydantic models for request/response validation with `MenuItem` and `MenuResponse` schemas.

### Pincode Lookup Service
Auto-fill city and state from Indian pincode during checkout:
- `GET /` - Welcome message
- `GET /health` - Health check
- `GET /pincode/{code}` - Lookup location by 6-digit pincode
- `POST /pincode/bulk` - Bulk lookup for multiple pincodes (max 20)

Features:
- Pydantic validation for 6-digit pincode format
- Custom exceptions for invalid/not found pincodes
- Bulk response with found count, not found count, results, and missing pincodes

## Add a service

Create a new service from the repository root by running the generator with a
project name in `snake_case` (kebab-case is also accepted):

```powershell
python scripts\create_service.py movie_api
```

The generator copies `projects\skeleton_project` into
`projects\movie_api`, changes the package name to `movie_api`, derives the
distribution and command name `movie-api`, and updates the service title,
logging name, imports, and Uvicorn app path. It also excludes Python and tool
cache files. The generated service includes `pyproject.toml`, a README, an app
factory setup, a `/health` route, and a server entry point.

Run the generated service with the command printed by the generator; for this
example:

```powershell
uv run --project projects\movie_api movie-api
```

The root workspace discovers generated projects automatically. `uv run`
resolves and synchronizes the workspace lock/environment when needed; use
`uv sync --all-packages` to explicitly install all workspace members.
Generated projects use port `8001` by default, so set `PORT` when running more
than one generated service simultaneously.

## Logging configuration

`create_app()` calls `configure_logging(service_name=...)` before constructing
the FastAPI application. The implementation is shared in
`packages/fastapi_service_core/src/fastapi_service_core/`.

### Environment variables and destinations

| Variable | Default | Effect |
| --- | --- | --- |
| `LOG_LEVEL` | `INFO` | Root and Uvicorn logger level. |
| `LOG_DIR` | `<repository-root>\logs` | Directory shared by service log files. |
| `SERVICE_NAME` | Value passed to `create_app()` | Overrides the filename prefix for this process. |
| `HOST` | `127.0.0.1` | Uvicorn bind address. |
| `PORT` | Service default (`8000` for Swiggy, `8001` for generated services) | Uvicorn port. |

`LOG_DIR` defaults to the repository root, calculated from the shared package
location rather than the IDE's working directory. `logs/` is Git-ignored.
Each service should have a unique `service_name`; avoid setting one shared
`SERVICE_NAME` override when running multiple services.

### Initialization and handlers

The service's `app.py` calls the common `create_app()` factory.
`fastapi_service_core.app.create_app()` calls
`configure_logging(service_name=...)`, constructs the FastAPI app, installs
`RequestLoggingMiddleware`, and includes the supplied router.
`configure_logging()` uses `logging.config.dictConfig` to attach two handlers
to the root logger:

1. A `StreamHandler` writing formatted records to standard output.
2. `DailySizeRotatingFileHandler` writing records to the service's file.

Both use `JsonFormatter` and `RequestContextFilter`. `server.py` passes
`log_config=None` so Uvicorn does not replace this configuration and
`access_log=False` so its basic access line does not duplicate middleware
records. `uvicorn.error` propagates to the root logger; `uvicorn.access` is
disabled in `dictConfig`.

`JsonFormatter.format()` emits:

- `timestamp` in IST as ISO 8601 with `+05:30`.
- `level`, `logger`, `message`, and `request_id`.
- Recognized structured `extra` fields: `event`, `method`, `path`,
  `status_code`, `duration_ms`, `exception_type`, `response`, and
  `response_omitted`.
- `exception` with a formatted traceback if the record has `exc_info`.

The formatter uses `json.dumps(..., indent=2)`. Other `extra` fields are not
included in the serialized object. The timestamp is generated when formatting
occurs, not from `LogRecord.created`.

`RequestContextFilter` copies the active request ID from a `ContextVar` onto
each record. Records outside a request use `"-"`. Propagating loggers can
therefore include the request ID while they run in the request context.

### ASGI request/response flow

`RequestLoggingMiddleware` is ASGI middleware, not `BaseHTTPMiddleware`. Its
`__call__` receives `scope`, `receive`, and `send`:

1. Non-HTTP scopes pass through without request logging.
2. For an HTTP scope, middleware generates a UUID hex request ID, stores it in
   the context variable, starts a monotonic timer, and reads method and path.
   The request record does not include query strings, client IPs, or request
   bodies.
3. Middleware wraps ASGI's `send`. On `http.response.start`, it records the
   status, removes an existing `X-Request-ID` header, and inserts its ID.
4. It captures response-body bytes only if the content type starts with
   `application/json`. At most 4,096 bytes are buffered. If the next chunk
   would exceed that limit, the captured buffer is cleared and the response is
   marked too large. The original response body is still sent unchanged.
5. In `finally`, middleware logs an `http_request` record with method, path,
   status, elapsed milliseconds, and sanitized `response` data or a
   `response_omitted` reason, then resets the context variable.

Response capture applies to every route; there is no per-route allow-list.
`_extract_response()` omits response content for non-JSON responses,
oversized bodies, invalid JSON, or sanitized JSON that exceeds 4,096 bytes.
Request metadata is still logged when response data is omitted.

### Response sanitization and exceptions

`_sanitize()` recursively processes JSON dictionaries and lists:

- Sensitive-looking key names, including `password`, `token`, `secret`,
  `authorization`, `cookie`, `email`, `phone`, `address`, `name`, `user`, and
  `customer`, are replaced with `"[REDACTED]"`. Compound keys such as
  `api_key`, `query_params`, `path_params`, and `date_of_birth` are covered.
- Camel-case and hyphenated key names are normalized before matching.
- Strings are truncated to 128 characters; lists and dictionaries are capped
  at 100 items; nesting at depth 10 is replaced with `"[TRUNCATED]"`.

Redaction is based on key names, not content. A sensitive value under an
unrecognized key can still be logged. Exception messages and tracebacks are
not passed through the response sanitizer; review schemas and sensitive-key
rules before logging real personal or business data.

If the application raises, middleware emits `request_failed` with exception
type and traceback, then re-raises. The completion record is emitted from
`finally`; status defaults to `500` until a response-start message is observed.

### File naming and rotation

The file handler uses each service's `service_name` prefix:

```text
logs\
  swiggy-order-service-2026-12-30.json
  swiggy-order-service-2026-12-30.1.json
  movie-api-2026-12-30.json
```

Date and timestamp use IST. The handler switches to the new day's file on the
first log record after IST midnight; there is no background timer. Before
each write it checks whether the existing file size plus the encoded record
would exceed `5 * 1024 * 1024` bytes (5 MiB), then opens a numbered segment if
needed. At startup it resumes the latest under-limit segment. It flushes each
record but does not call `fsync()`.

A single record larger than 5 MiB can exceed the limit when written to an
empty segment. Rotation is process-local; multiple worker processes writing
to the same service files are not coordinated.

Records are pretty-printed JSON objects separated by blank lines. Each record
is valid JSON, but the complete `.json` file is a sequence of objects, not one
JSON array or newline-delimited JSON.
