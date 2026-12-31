import hashlib
import hmac
import json
import os
import time
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv

PROJECT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_DIR / ".env")

STRIPE_SECRET_KEY = os.getenv("STRIPE_SECRET_KEY", "")
STRIPE_WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET", "")
STRIPE_ENABLED = os.getenv("STRIPE_ENABLED", "false").strip().casefold() in {
    "1",
    "true",
    "yes",
    "on",
}
BASE_URL = os.getenv("AMAZON_BASE_URL", "http://127.0.0.1:8000").rstrip("/")


class PaymentProviderError(Exception):
    """Stripe could not create or confirm a payment session."""


async def create_checkout_session(order: dict) -> dict[str, str]:
    if not STRIPE_ENABLED:
        raise PaymentProviderError("Stripe Checkout is disabled.")
    if not STRIPE_SECRET_KEY or STRIPE_SECRET_KEY.startswith("sk_test_replace-"):
        raise PaymentProviderError("Stripe Checkout is not configured.")
    data: dict[str, str] = {
        "mode": "payment",
        "success_url": f"{BASE_URL}/?checkout=success&session_id={{CHECKOUT_SESSION_ID}}",
        "cancel_url": f"{BASE_URL}/?checkout=cancelled",
        "customer_email": order["owner"],
        "client_reference_id": str(order["_id"]),
        "metadata[order_id]": str(order["_id"]),
        "shipping_address_collection[allowed_countries][0]": "IN",
        "shipping_options[0][shipping_rate_data][type]": "fixed_amount",
        "shipping_options[0][shipping_rate_data][fixed_amount][amount]": "0",
        "shipping_options[0][shipping_rate_data][fixed_amount][currency]": "inr",
        "shipping_options[0][shipping_rate_data][display_name]": "Free shipping",
    }
    for index, item in enumerate(order["items"]):
        prefix = f"line_items[{index}]"
        data[f"{prefix}[quantity]"] = str(item["quantity"])
        data[f"{prefix}[price_data][currency]"] = "inr"
        data[f"{prefix}[price_data][unit_amount]"] = str(item["unit_price"])
        data[f"{prefix}[price_data][product_data][name]"] = item["name"]
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.post(
                "https://api.stripe.com/v1/checkout/sessions",
                data=data,
                auth=(STRIPE_SECRET_KEY, ""),
                headers={"Idempotency-Key": f"amazon-{order['_id']}"},
            )
        response.raise_for_status()
        session = response.json()
    except (httpx.HTTPError, ValueError) as error:
        raise PaymentProviderError("Stripe Checkout could not be started.") from error
    if not isinstance(session, dict):
        raise PaymentProviderError("Stripe returned an invalid checkout session.")
    session_id = session.get("id")
    url = session.get("url")
    if not isinstance(session_id, str) or not isinstance(url, str):
        raise PaymentProviderError("Stripe returned an invalid checkout session.")
    return {"id": session_id, "url": url}


def verify_webhook_signature(payload: bytes, signature_header: str | None) -> dict[str, Any]:
    if not STRIPE_WEBHOOK_SECRET or STRIPE_WEBHOOK_SECRET.startswith("whsec_replace-"):
        raise PaymentProviderError("Stripe webhook verification is not configured.")
    if not signature_header:
        raise PaymentProviderError("Missing Stripe signature.")
    fields: dict[str, list[str]] = {}
    for part in signature_header.split(","):
        key, separator, value = part.partition("=")
        if separator:
            fields.setdefault(key, []).append(value)
    timestamps = fields.get("t", [])
    signatures = fields.get("v1", [])
    if len(timestamps) != 1 or not signatures:
        raise PaymentProviderError("Invalid Stripe signature.")
    try:
        timestamp = int(timestamps[0])
    except ValueError as error:
        raise PaymentProviderError("Invalid Stripe signature timestamp.") from error
    if abs(time.time() - timestamp) > 300:
        raise PaymentProviderError("Stripe signature timestamp has expired.")
    signed_payload = str(timestamp).encode() + b"." + payload
    expected = hmac.new(
        STRIPE_WEBHOOK_SECRET.encode(), signed_payload, hashlib.sha256
    ).hexdigest()
    if not any(hmac.compare_digest(expected, candidate) for candidate in signatures):
        raise PaymentProviderError("Invalid Stripe signature.")
    try:
        event = json.loads(payload)
    except (ValueError, UnicodeDecodeError) as error:
        raise PaymentProviderError("Invalid Stripe event payload.") from error
    if not isinstance(event, dict):
        raise PaymentProviderError("Invalid Stripe event payload.")
    return event
