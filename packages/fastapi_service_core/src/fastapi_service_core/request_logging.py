"""Shared ASGI middleware for request and response logging."""

import json
import logging
import re
import time
import uuid

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from fastapi_service_core.logging_setup import request_id_context

logger = logging.getLogger(__name__)

MAX_RESPONSE_LOG_BYTES = 40960
MAX_RESPONSE_STRING_CHARS = 128
MAX_RESPONSE_COLLECTION_ITEMS = 100
SENSITIVE_KEY_PARTS = {
    "access_token",
    "address",
    "authorization",
    "birth",
    "card",
    "cookie",
    "cvv",
    "email",
    "header",
    "mobile",
    "name",
    "password",
    "passwd",
    "phone",
    "pin",
    "refresh_token",
    "secret",
    "ssn",
    "token",
    "url",
    "user",
    "username",
    "customer",
}
SENSITIVE_COMPOUND_KEYS = {
    "access_token",
    "api_key",
    "date_of_birth",
    "path_params",
    "query_params",
    "refresh_token",
    "tax_id",
}


class RequestLoggingMiddleware:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = uuid.uuid4().hex
        token = request_id_context.set(request_id)
        started_at = time.perf_counter()
        method = scope["method"]
        path = scope["path"]
        status_code = 500
        is_json_response = False
        response_body = bytearray()
        response_body_too_large = False

        async def send_with_logging(message: Message) -> None:
            nonlocal status_code, is_json_response, response_body_too_large
            if message["type"] == "http.response.start":
                status_code = message["status"]
                headers = list(message.get("headers", []))
                is_json_response = any(
                    name.lower() == b"content-type"
                    and value.lower().startswith(b"application/json")
                    for name, value in headers
                )
                headers = [
                    (name, value)
                    for name, value in headers
                    if name.lower() != b"x-request-id"
                ]
                headers.append((b"x-request-id", request_id.encode("ascii")))
                message = {**message, "headers": headers}
            elif (
                message["type"] == "http.response.body"
                and is_json_response
                and not response_body_too_large
            ):
                body = message.get("body", b"")
                if len(response_body) + len(body) > MAX_RESPONSE_LOG_BYTES:
                    response_body_too_large = True
                    response_body.clear()
                else:
                    response_body.extend(body)
            await send(message)

        try:
            await self.app(scope, receive, send_with_logging)
        except Exception as exc:
            logger.exception(
                "Request failed",
                extra={
                    "event": "request_failed",
                    "method": method,
                    "path": path,
                    "exception_type": type(exc).__name__,
                },
            )
            raise
        finally:
            response, response_omitted = self._extract_response(
                response_body,
                is_json_response,
                response_body_too_large,
            )
            extra = {
                "event": "http_request",
                "method": method,
                "path": path,
                "status_code": status_code,
                "duration_ms": round((time.perf_counter() - started_at) * 1000, 2),
            }
            if response is not None or (
                is_json_response
                and response_body
                and not response_body_too_large
                and not response_omitted
            ):
                extra["response"] = response
            if response_omitted:
                extra["response_omitted"] = response_omitted
            logger.info("HTTP request completed", extra=extra)
            request_id_context.reset(token)

    @staticmethod
    def _extract_response(
        body: bytearray,
        is_json_response: bool,
        body_too_large: bool,
    ) -> tuple[object | None, str | None]:
        if not is_json_response:
            return None, "response is not JSON"
        if body_too_large:
            return None, f"JSON response exceeds {MAX_RESPONSE_LOG_BYTES} bytes"
        if not body:
            return None, None
        try:
            payload = json.loads(body)
        except (json.JSONDecodeError, UnicodeDecodeError, RecursionError):
            return None, "JSON response could not be parsed"

        sanitized = RequestLoggingMiddleware._sanitize(payload)
        serialized = json.dumps(sanitized, ensure_ascii=False).encode("utf-8")
        if len(serialized) > MAX_RESPONSE_LOG_BYTES:
            return None, "sanitized JSON response exceeds log size limit"
        return sanitized, None

    @staticmethod
    def _sanitize(value: object, depth: int = 0) -> object:
        if depth >= 10:
            return "[TRUNCATED]"
        if isinstance(value, dict):
            sanitized = {}
            for index, (key, item) in enumerate(value.items()):
                if index >= MAX_RESPONSE_COLLECTION_ITEMS:
                    sanitized["_truncated"] = True
                    break
                normalized_key = re.sub(
                    r"(?<!^)(?=[A-Z])", "_", str(key)
                ).lower().replace("-", "_")
                key_parts = set(normalized_key.split("_"))
                if (
                    normalized_key in SENSITIVE_COMPOUND_KEYS
                    or key_parts.intersection(SENSITIVE_KEY_PARTS)
                    or {"api", "key"}.issubset(key_parts)
                ):
                    sanitized[key] = "[REDACTED]"
                else:
                    sanitized[key] = RequestLoggingMiddleware._sanitize(
                        item, depth + 1
                    )
            return sanitized
        if isinstance(value, list):
            sanitized = [
                RequestLoggingMiddleware._sanitize(item, depth + 1)
                for item in value[:MAX_RESPONSE_COLLECTION_ITEMS]
            ]
            if len(value) > MAX_RESPONSE_COLLECTION_ITEMS:
                sanitized.append("[TRUNCATED]")
            return sanitized
        if isinstance(value, str):
            return value[:MAX_RESPONSE_STRING_CHARS]
        if value is None or isinstance(value, (bool, int, float)):
            return value
        return "[UNSUPPORTED]"
