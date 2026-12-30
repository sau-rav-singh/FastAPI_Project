import asyncio
import hashlib
import hmac
import json
import re
import time
from datetime import UTC, datetime

import pytest
from amazon import auth, database, payments, routes, store
from amazon.app import app
from fastapi.testclient import TestClient
from fastapi_service_core.passwords import hash_password, verify_password
from mongomock_motor import AsyncMongoMockClient


@pytest.fixture
def client(monkeypatch, tmp_path):
    mongo_client = AsyncMongoMockClient()
    monkeypatch.setattr(auth, "JWT_SECRET", "test-amazon-secret-at-least-32-characters")
    monkeypatch.setattr(database, "database", mongo_client["amazon_test"])
    monkeypatch.setattr(database, "_indexes_initialized", False)
    monkeypatch.setattr(routes, "database", database.database)
    monkeypatch.setattr(payments, "STRIPE_WEBHOOK_SECRET", "whsec_test_secret")
    monkeypatch.setattr(payments, "STRIPE_ENABLED", True)
    salt, password_digest = hash_password("test-admin-password")
    asyncio.run(
        store.create_user("admin@example.com", salt, password_digest, "admin")
    )
    asyncio.run(database.products_collection().delete_many({"sample": True}))
    with TestClient(app) as test_client:
        yield test_client


def register(client: TestClient, email: str = "customer@example.com") -> str:
    response = client.post(
        "/auth/register",
        json={"email": email, "password": "customer-password-123"},
    )
    assert response.status_code == 201
    return response.json()["access_token"]


def authorization(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def make_product(
    client: TestClient, token: str, *, name: str = "Desk lamp", stock: int = 5
) -> dict:
    response = client.post(
        "/products",
        json={
            "name": name,
            "description": "A warm reading light",
            "category": "Home",
            "price": 1250,
            "stock": stock,
        },
        headers=authorization(token),
    )
    assert response.status_code == 201
    return response.json()


def test_registration_auth_and_admin_product_crud(client: TestClient):
    customer_token = register(client)
    admin_login = client.post(
        "/auth/login",
        json={"email": "admin@example.com", "password": "test-admin-password"},
    )
    admin_token = admin_login.json()["access_token"]

    assert client.post(
        "/products",
        json={"name": "Hidden", "category": "Home", "price": 500, "stock": 1},
        headers=authorization(customer_token),
    ).status_code == 403
    product = make_product(client, admin_token)
    assert client.get("/products?search=lamp&category=home").json()["total"] == 1
    assert client.get("/products?page=0").status_code == 422
    assert client.get("/categories").json() == ["Home"]

    updated = client.put(
        f"/products/{product['id']}",
        json={"price": 2000, "name": "Reading lamp"},
        headers=authorization(admin_token),
    )
    assert updated.status_code == 200
    assert updated.json()["price"] == 2000
    assert client.delete(
        f"/products/{product['id']}", headers=authorization(admin_token)
    ).status_code == 204
    assert client.get("/products").json()["total"] == 0


def test_passwords_are_salted_and_verified():
    first_salt, first_hash = hash_password("same-password")
    second_salt, _ = hash_password("same-password")
    assert first_salt != second_salt
    assert verify_password("same-password", first_salt, first_hash)
    assert not verify_password("wrong-password", first_salt, first_hash)


def test_admin_password_reset_updates_only_the_existing_admin(client: TestClient):
    new_salt, new_hash = hash_password("replacement-admin-password")
    assert asyncio.run(
        store.reset_admin_password("admin@example.com", new_salt, new_hash)
    )
    new_login = client.post(
        "/auth/login",
        json={"email": "admin@example.com", "password": "replacement-admin-password"},
    )
    assert new_login.status_code == 200
    assert new_login.json()["role"] == "admin"
    assert not asyncio.run(
        store.reset_admin_password("missing@example.com", new_salt, new_hash)
    )


def test_cart_checkout_and_signed_webhook_are_idempotent(client: TestClient, monkeypatch):
    customer_token = register(client)
    admin_token = client.post(
        "/auth/login",
        json={"email": "admin@example.com", "password": "test-admin-password"},
    ).json()["access_token"]
    product = make_product(client, admin_token)
    headers = authorization(customer_token)
    assert client.put(
        "/cart/items",
        json={"product_id": product["id"], "quantity": 2},
        headers=headers,
    ).json()["total"] == 2500

    async def create_session(order):
        return {"id": "cs_test_order", "url": "https://checkout.stripe.com/test"}

    monkeypatch.setattr(payments, "create_checkout_session", create_session)
    checkout_headers = {**headers, "Idempotency-Key": "checkout-order-001"}
    checkout = client.post(
        "/checkout?payment_method=stripe",
        headers=checkout_headers,
        json={"shipping_address": None},
    )
    assert checkout.status_code == 200
    order_id = checkout.json()["order"]["id"]
    assert checkout.json()["order"]["payment_status"] == "unpaid"
    assert client.post(
        "/checkout?payment_method=stripe",
        headers=checkout_headers,
        json={"shipping_address": None},
    ).json()["order"]["id"] == order_id

    event = {
        "id": "evt_test_paid",
        "type": "checkout.session.completed",
        "data": {
            "object": {
                "id": "cs_test_order",
                "payment_status": "paid",
                "payment_method": "stripe",
                "amount_total": 2500,
                "currency": "inr",
                "shipping_details": {
                    "name": "Customer Name",
                    "address": {
                        "line1": "42 Example Road",
                        "line2": None,
                        "city": "Mumbai",
                        "state": "Maharashtra",
                        "postal_code": "400001",
                        "country": "IN",
                    },
                },
            }
        },
    }
    payload = json.dumps(event).encode()
    timestamp = str(int(time.time()))
    digest = hmac.new(
        b"whsec_test_secret", timestamp.encode() + b"." + payload, hashlib.sha256
    ).hexdigest()
    webhook_headers = {"Stripe-Signature": f"t={timestamp},v1={digest}"}
    mismatched_event = {
        **event,
        "data": {"object": {**event["data"]["object"], "amount_total": 1}},
    }
    mismatched_payload = json.dumps(mismatched_event).encode()
    mismatched_digest = hmac.new(
        b"whsec_test_secret",
        timestamp.encode() + b"." + mismatched_payload,
        hashlib.sha256,
    ).hexdigest()
    assert client.post(
        "/payments/stripe/webhook",
        content=mismatched_payload,
        headers={"Stripe-Signature": f"t={timestamp},v1={mismatched_digest}"},
    ).status_code == 400
    assert client.post(
        "/payments/stripe/webhook", content=payload, headers=webhook_headers
    ).status_code == 200
    assert client.post(
        "/payments/stripe/webhook", content=payload, headers=webhook_headers
    ).status_code == 200
    order = client.get("/orders", headers=headers).json()["items"][0]
    assert order["id"] == order_id
    assert order["payment_status"] == "paid"
    assert order["status"] == "processing"
    assert order["shipping_address"]["postal_code"] == "400001"
    assert client.get("/products").json()["items"][0]["stock"] == 3
    shipped = client.patch(
        f"/admin/orders/{order_id}",
        json={"status": "shipped"},
        headers=authorization(admin_token),
    )
    assert shipped.status_code == 200
    assert shipped.json()["status"] == "shipped"
    assert client.patch(
        f"/admin/orders/{order_id}",
        json={"status": "shipped"},
        headers=authorization(admin_token),
    ).status_code == 409
    assert client.patch(
        f"/admin/orders/{order_id}",
        json={"status": "delivered"},
        headers=authorization(admin_token),
    ).json()["status"] == "delivered"


def test_cart_is_private_and_webhook_signature_is_required(client: TestClient):
    token = register(client)
    assert client.get("/cart").status_code == 401
    response = client.post(
        "/payments/stripe/webhook",
        content=b'{"id":"evt"}',
        headers={"Stripe-Signature": "t=1,v1=invalid"},
    )
    assert response.status_code == 400
    assert client.get("/orders", headers=authorization(token)).json()["items"] == []


def test_expired_checkout_releases_reserved_stock_once(client: TestClient, monkeypatch):
    customer_token = register(client)
    admin_token = client.post(
        "/auth/login",
        json={"email": "admin@example.com", "password": "test-admin-password"},
    ).json()["access_token"]
    product = make_product(client, admin_token, stock=2)
    customer_headers = authorization(customer_token)
    client.put(
        "/cart/items",
        json={"product_id": product["id"], "quantity": 2},
        headers=customer_headers,
    )

    async def create_session(order):
        return {"id": "cs_test_expired", "url": "https://checkout.stripe.com/test"}

    monkeypatch.setattr(payments, "create_checkout_session", create_session)
    checkout = client.post(
        "/checkout?payment_method=stripe",
        headers={**customer_headers, "Idempotency-Key": "checkout-expired-001"},
        json={"shipping_address": None},
    )
    assert checkout.status_code == 200
    assert client.get("/products").json()["items"][0]["stock"] == 0

    payload = json.dumps(
        {
            "id": "evt_test_expired",
            "type": "checkout.session.expired",
            "data": {"object": {"id": "cs_test_expired"}},
        }
    ).encode()
    timestamp = str(int(time.time()))
    digest = hmac.new(
        b"whsec_test_secret", timestamp.encode() + b"." + payload, hashlib.sha256
    ).hexdigest()
    headers = {"Stripe-Signature": f"t={timestamp},v1={digest}"}
    for _ in range(2):
        assert client.post(
            "/payments/stripe/webhook", content=payload, headers=headers
        ).status_code == 200
    assert client.get("/products").json()["items"][0]["stock"] == 2
    assert client.get("/orders", headers=customer_headers).json()["items"][0]["status"] == "cancelled"


def test_health_and_storefront_static_assets(client: TestClient):
    assert client.get("/health").json() == {
        "service": "amazon",
        "status": "healthy",
    }
    html = client.get("/").text
    script_path = re.search(r'<script[^>]+src="([^"]+)"', html).group(1)
    style_path = re.search(r'<link[^>]+href="([^"]+\.css)"', html).group(1)
    assert "Amazon" in html
    assert 'id="root"' in html
    assert 'localStorage.getItem("amazon-theme") || "dark"' in html
    assert client.get(script_path).status_code == 200
    styles = client.get(style_path).text
    assert re.search(r':root\[data-theme="?dark"?\]', styles)
    assert client.get("/static/favicon.svg").status_code == 200


def test_sample_products_are_seeded_idempotently(client: TestClient, monkeypatch):
    monkeypatch.setattr(database, "_indexes_initialized", False)
    asyncio.run(database.initialize_database())
    assert asyncio.run(
        database.products_collection().count_documents({"sample": True})
    ) == 4

    monkeypatch.setattr(database, "_indexes_initialized", False)
    asyncio.run(database.initialize_database())
    assert asyncio.run(
        database.products_collection().count_documents({"sample": True})
    ) == 4
    assert client.get("/products").json()["total"] == 4


def test_admin_can_paginate_all_customer_orders(client: TestClient):
    customer_token = register(client)
    admin_token = client.post(
        "/auth/login",
        json={"email": "admin@example.com", "password": "test-admin-password"},
    ).json()["access_token"]
    documents = [
        {
            "owner": "customer@example.com",
            "items": [],
            "total": 100 + index,
            "status": "processing",
            "payment_status": "paid",
            "checkout_url": None,
            "created_at": datetime.now(UTC),
        }
        for index in range(3)
    ]
    asyncio.run(database.orders_collection().insert_many(documents))

    first_page = client.get(
        "/admin/orders?page=1&page_size=1",
        headers=authorization(admin_token),
    ).json()
    second_page = client.get(
        "/admin/orders?page=2&page_size=1",
        headers=authorization(admin_token),
    ).json()
    assert first_page["total"] == 3
    assert first_page["total_pages"] == 3
    assert first_page["items"][0]["id"] != second_page["items"][0]["id"]
    assert client.get(
        "/admin/orders", headers=authorization(customer_token)
    ).status_code == 403


def test_cod_checkout_reserves_stock_and_collects_address(
    client: TestClient, monkeypatch
):
    monkeypatch.setattr(payments, "STRIPE_ENABLED", False)
    customer_token = register(client)
    admin_token = client.post(
        "/auth/login",
        json={"email": "admin@example.com", "password": "test-admin-password"},
    ).json()["access_token"]
    product = make_product(client, admin_token, stock=2)
    customer_headers = authorization(customer_token)
    client.put(
        "/cart/items",
        json={"product_id": product["id"], "quantity": 1},
        headers=customer_headers,
    )

    assert client.get("/checkout/options").json() == {"methods": ["cod"]}
    stripe_attempt = client.post(
        "/checkout?payment_method=stripe",
        headers={**customer_headers, "Idempotency-Key": "cod-stripe-attempt"},
        json={"shipping_address": None},
    )
    assert stripe_attempt.status_code == 400
    address_required = client.post(
        "/checkout?payment_method=cod",
        headers={**customer_headers, "Idempotency-Key": "cod-missing-address"},
        json={"shipping_address": None},
    )
    assert address_required.status_code == 422
    assert client.get("/products").json()["items"][0]["stock"] == 2

    placed = client.post(
        "/checkout?payment_method=cod",
        headers={**customer_headers, "Idempotency-Key": "cod-order-0001"},
        json={
            "shipping_address": {
                "name": "Customer Name",
                "line1": "42 Example Road",
                "city": "Mumbai",
                "state": "Maharashtra",
                "postal_code": "400001",
            }
        },
    )
    assert placed.status_code == 200
    order = placed.json()["order"]
    assert order["payment_method"] == "cod"
    assert order["status"] == "processing"
    assert order["payment_status"] == "unpaid"
    assert order["shipping_address"]["postal_code"] == "400001"
    assert placed.json()["checkout_url"] is None
    stored_order = asyncio.run(
        database.orders_collection().find_one(
            {"owner": "customer@example.com", "idempotency_key": "cod-order-0001"}
        )
    )
    assert "stripe_session_id" not in stored_order

    shipped = client.patch(
        f"/admin/orders/{order['id']}",
        json={"status": "shipped"},
        headers=authorization(admin_token),
    )
    assert shipped.status_code == 200
    delivered = client.patch(
        f"/admin/orders/{order['id']}",
        json={"status": "delivered"},
        headers=authorization(admin_token),
    )
    assert delivered.status_code == 200
    assert delivered.json()["payment_status"] == "paid"

    client.put(
        "/cart/items",
        json={"product_id": product["id"], "quantity": 1},
        headers=customer_headers,
    )
    second_order = client.post(
        "/checkout?payment_method=cod",
        headers={**customer_headers, "Idempotency-Key": "cod-order-0002"},
        json={
            "shipping_address": {
                "name": "Customer Name",
                "line1": "42 Example Road",
                "city": "Mumbai",
                "state": "Maharashtra",
                "postal_code": "400001",
            }
        },
    )
    assert second_order.status_code == 200
