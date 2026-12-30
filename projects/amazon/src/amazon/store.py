import re
from datetime import UTC, datetime

from bson import ObjectId
from bson.errors import InvalidId
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from .database import (
    carts_collection,
    initialize_database,
    orders_collection,
    payment_events_collection,
    products_collection,
    users_collection,
)
from .models import OrderStatus, PaymentMethod, PaymentStatus, ProductCreate


def _object_id(value: str | None) -> ObjectId | None:
    if value is None:
        return None
    try:
        return ObjectId(value)
    except (InvalidId, TypeError):
        return None


def _product_dict(document: dict) -> dict:
    return {
        "id": str(document["_id"]),
        "name": document["name"],
        "description": document["description"],
        "category": document["category"],
        "price": document["price"],
        "stock": document["stock"],
        "image_url": document.get("image_url", ""),
        "active": document["active"],
    }


def _order_dict(document: dict) -> dict:
    return {
        "id": str(document["_id"]),
        "items": document["items"],
        "total": document["total"],
        "status": document["status"],
        "payment_status": document["payment_status"],
        "payment_method": document.get("payment_method", PaymentMethod.STRIPE.value),
        "checkout_url": document.get("checkout_url"),
        "shipping_address": document.get("shipping_address"),
        "created_at": document["created_at"],
    }


async def create_user(
    email: str,
    password_salt: str,
    password_hash: str,
    role: str = "customer",
) -> dict:
    await initialize_database()
    document = {
        "email": email,
        "password_salt": password_salt,
        "password_hash": password_hash,
        "role": role,
        "created_at": datetime.now(UTC),
    }
    result = await users_collection().insert_one(document)
    document["_id"] = result.inserted_id
    return {"email": email, "role": role}


async def get_user(email: str) -> dict | None:
    await initialize_database()
    return await users_collection().find_one(
        {"email": email},
        {"_id": 0, "email": 1, "password_salt": 1, "password_hash": 1, "role": 1},
    )


async def reset_admin_password(
    email: str, password_salt: str, password_hash: str
) -> bool:
    await initialize_database()
    result = await users_collection().update_one(
        {"email": email, "role": "admin"},
        {"$set": {"password_salt": password_salt, "password_hash": password_hash}},
    )
    return result.matched_count > 0


async def create_product(request: ProductCreate) -> dict:
    await initialize_database()
    document = request.model_dump()
    document["created_at"] = datetime.now(UTC)
    result = await products_collection().insert_one(document)
    document["_id"] = result.inserted_id
    return _product_dict(document)


async def list_products(
    *,
    search: str | None,
    category: str | None,
    page: int,
    page_size: int,
    active_only: bool = True,
) -> tuple[list[dict], int]:
    await initialize_database()
    conditions: list[dict] = [{"active": True}] if active_only else []
    if category:
        conditions.append({"category": {"$regex": f"^{re.escape(category)}$", "$options": "i"}})
    if search:
        pattern = re.escape(search.strip())
        conditions.append(
            {
                "$or": [
                    {"name": {"$regex": pattern, "$options": "i"}},
                    {"description": {"$regex": pattern, "$options": "i"}},
                    {"category": {"$regex": pattern, "$options": "i"}},
                ]
            }
        )
    query = (
        conditions[0]
        if len(conditions) == 1
        else {"$and": conditions}
        if conditions
        else {}
    )
    collection = products_collection()
    total = await collection.count_documents(query)
    cursor = (
        collection.find(query)
        .sort([("created_at", -1), ("_id", 1)])
        .skip((page - 1) * page_size)
        .limit(page_size)
    )
    documents = await cursor.to_list(length=page_size)
    return [_product_dict(document) for document in documents], total


async def list_categories() -> list[str]:
    await initialize_database()
    categories = await products_collection().distinct("category", {"active": True})
    return sorted(categories, key=str.casefold)


async def get_product(product_id: str, *, active_only: bool = True) -> dict | None:
    await initialize_database()
    object_id = _object_id(product_id)
    if object_id is None:
        return None
    query = {"_id": object_id}
    if active_only:
        query["active"] = True
    document = await products_collection().find_one(query)
    return _product_dict(document) if document else None


async def update_product(product_id: str, changes: dict) -> dict | None:
    await initialize_database()
    object_id = _object_id(product_id)
    if object_id is None or not changes:
        return None
    document = await products_collection().find_one_and_update(
        {"_id": object_id},
        {"$set": changes},
        return_document=ReturnDocument.AFTER,
    )
    return _product_dict(document) if document else None


async def delete_product(product_id: str) -> bool:
    await initialize_database()
    object_id = _object_id(product_id)
    if object_id is None:
        return False
    result = await products_collection().update_one(
        {"_id": object_id}, {"$set": {"active": False}}
    )
    return result.matched_count > 0


async def read_cart(owner: str) -> dict:
    await initialize_database()
    cart = await carts_collection().find_one({"owner": owner}) or {"items": []}
    lines = []
    total = 0
    for item in cart.get("items", []):
        product = await products_collection().find_one(
            {"_id": item["product_id"], "active": True}
        )
        if product is None:
            await carts_collection().update_one(
                {"owner": owner},
                {"$pull": {"items": {"product_id": item["product_id"]}}},
            )
            continue
        line_total = product["price"] * item["quantity"]
        total += line_total
        lines.append(
            {
                "product": _product_dict(product),
                "quantity": item["quantity"],
                "line_total": line_total,
            }
        )
    return {"items": lines, "total": total}


async def update_cart_item(owner: str, product_id: str, quantity: int) -> dict | None:
    await initialize_database()
    object_id = _object_id(product_id)
    if object_id is None:
        return None
    product = await products_collection().find_one(
        {"_id": object_id, "active": True, "stock": {"$gte": quantity}}
    )
    if product is None:
        return None
    await carts_collection().update_one(
        {"owner": owner, "items.product_id": object_id},
        {"$set": {"items.$.quantity": quantity}},
    )
    cart = await carts_collection().find_one({"owner": owner})
    if cart is None or not any(item["product_id"] == object_id for item in cart["items"]):
        await carts_collection().update_one(
            {"owner": owner},
            {"$push": {"items": {"product_id": object_id, "quantity": quantity}}},
            upsert=True,
        )
    return await read_cart(owner)


async def remove_cart_item(owner: str, product_id: str) -> bool:
    await initialize_database()
    object_id = _object_id(product_id)
    if object_id is None:
        return False
    result = await carts_collection().update_one(
        {"owner": owner}, {"$pull": {"items": {"product_id": object_id}}}
    )
    return result.matched_count > 0


async def clear_cart(owner: str) -> None:
    await carts_collection().delete_one({"owner": owner})


async def create_order(
    owner: str,
    idempotency_key: str,
    payment_method: PaymentMethod,
    shipping_address: dict | None,
) -> tuple[dict | None, bool]:
    await initialize_database()
    existing = await orders_collection().find_one(
        {"owner": owner, "idempotency_key": idempotency_key}
    )
    if existing is not None:
        if existing.get("payment_method", PaymentMethod.STRIPE.value) != payment_method.value:
            raise ValueError("This idempotency key was already used for another payment method")
        return _order_dict(existing), False

    cart = await carts_collection().find_one({"owner": owner})
    if not cart or not cart.get("items"):
        return None, False

    lines: list[dict] = []
    for cart_item in cart["items"]:
        product = await products_collection().find_one(
            {"_id": cart_item["product_id"], "active": True}
        )
        if product is None:
            raise ValueError("A product in your cart is no longer available")
        if product["stock"] < cart_item["quantity"]:
            raise ValueError(f"Not enough stock for {product['name']}")
        quantity = cart_item["quantity"]
        unit_price = product["price"]
        lines.append(
            {
                "product_id": str(product["_id"]),
                "name": product["name"],
                "quantity": quantity,
                "unit_price": unit_price,
                "line_total": unit_price * quantity,
            }
        )

    order = {
        "owner": owner,
        "idempotency_key": idempotency_key,
        "items": lines,
        "total": sum(item["line_total"] for item in lines),
        "status": (
            OrderStatus.PROCESSING.value
            if payment_method == PaymentMethod.COD
            else OrderStatus.PENDING_PAYMENT.value
        ),
        "payment_status": PaymentStatus.UNPAID.value,
        "payment_method": payment_method.value,
        "checkout_url": None,
        "shipping_address": shipping_address,
        "inventory_reserved": False,
        "stock_released": False,
        "created_at": datetime.now(UTC),
    }
    try:
        result = await orders_collection().insert_one(order)
    except DuplicateKeyError:
        existing = await orders_collection().find_one(
            {"owner": owner, "idempotency_key": idempotency_key}
        )
        if existing is None:
            raise
        if existing.get("payment_method", PaymentMethod.STRIPE.value) != payment_method.value:
            raise ValueError("This idempotency key was already used for another payment method")
        return _order_dict(existing), False
    order["_id"] = result.inserted_id

    reserved: list[tuple[ObjectId, int]] = []
    for item in lines:
        product_id = ObjectId(item["product_id"])
        result = await products_collection().update_one(
            {"_id": product_id, "active": True, "stock": {"$gte": item["quantity"]}},
            {"$inc": {"stock": -item["quantity"]}},
        )
        if result.modified_count == 0:
            for reserved_id, quantity in reserved:
                await products_collection().update_one(
                    {"_id": reserved_id}, {"$inc": {"stock": quantity}}
                )
            await orders_collection().delete_one({"_id": order["_id"]})
            raise ValueError(f"Not enough stock for {item['name']}")
        reserved.append((product_id, item["quantity"]))

    await orders_collection().update_one(
        {"_id": order["_id"]}, {"$set": {"inventory_reserved": True}}
    )
    await clear_cart(owner)
    return _order_dict(order), True


async def attach_checkout_session(order_id: str, session: dict[str, str]) -> dict | None:
    await initialize_database()
    object_id = _object_id(order_id)
    if object_id is None:
        return None
    document = await orders_collection().find_one_and_update(
        {"_id": object_id},
        {
            "$set": {
                "stripe_session_id": session["id"],
                "checkout_url": session["url"],
            }
        },
        return_document=ReturnDocument.AFTER,
    )
    return _order_dict(document) if document else None


async def get_order_for_checkout(owner: str, idempotency_key: str) -> dict | None:
    await initialize_database()
    document = await orders_collection().find_one(
        {"owner": owner, "idempotency_key": idempotency_key}
    )
    return document


async def list_orders(
    owner: str | None,
    *,
    page: int,
    page_size: int,
) -> tuple[list[dict], int]:
    await initialize_database()
    query = {"owner": owner} if owner is not None else {}
    collection = orders_collection()
    total = await collection.count_documents(query)
    cursor = (
        collection.find(query)
        .sort([("created_at", -1), ("_id", -1)])
        .skip((page - 1) * page_size)
        .limit(page_size)
    )
    documents = await cursor.to_list(length=page_size)
    return [_order_dict(document) for document in documents], total


async def get_order(order_id: str) -> dict | None:
    await initialize_database()
    object_id = _object_id(order_id)
    if object_id is None:
        return None
    document = await orders_collection().find_one({"_id": object_id})
    return _order_dict(document) if document else None


async def update_order_status(order_id: str, order_status: str) -> dict | None:
    await initialize_database()
    object_id = _object_id(order_id)
    if object_id is None:
        return None
    changes = {"status": order_status}
    if order_status == OrderStatus.DELIVERED.value:
        order = await orders_collection().find_one({"_id": object_id})
        if order and order.get("payment_method") == PaymentMethod.COD.value:
            changes["payment_status"] = PaymentStatus.PAID.value
    document = await orders_collection().find_one_and_update(
        {"_id": object_id},
        {"$set": changes},
        return_document=ReturnDocument.AFTER,
    )
    return _order_dict(document) if document else None


async def process_payment_event(event: dict) -> bool:
    await initialize_database()
    event_id = event.get("id")
    event_type = event.get("type")
    event_data = event.get("data")
    if not isinstance(event_data, dict):
        raise TypeError("Invalid Stripe event data")
    data = event_data.get("object")
    if not isinstance(event_id, str) or not isinstance(event_type, str):
        raise TypeError("Invalid Stripe event")
    if not isinstance(data, dict):
        raise TypeError("Invalid Stripe event object")
    if event_type not in {
        "checkout.session.completed",
        "checkout.session.async_payment_succeeded",
        "checkout.session.expired",
        "checkout.session.async_payment_failed",
    }:
        return False
    session_id = data.get("id")
    if not isinstance(session_id, str):
        raise TypeError("Stripe event has no checkout session")
    order = await orders_collection().find_one({"stripe_session_id": session_id})
    if order is None:
        return False
    if await payment_events_collection().find_one({"_id": event_id}):
        return True
    if event_type in {
        "checkout.session.completed",
        "checkout.session.async_payment_succeeded",
    }:
        if data.get("payment_status") != "paid":
            return False
        if data.get("amount_total") != order["total"] or data.get("currency") != "inr":
            raise ValueError("Stripe payment amount does not match the order")
        shipping = data.get("shipping_details")
        address = shipping.get("address") if isinstance(shipping, dict) else None
        shipping_address = None
        if isinstance(shipping, dict) and isinstance(address, dict):
            name = shipping.get("name")
            country = address.get("country")
            line1 = address.get("line1")
            if isinstance(name, str) and isinstance(country, str) and isinstance(line1, str):
                shipping_address = {
                    "name": name,
                    "line1": line1,
                    "line2": address.get("line2"),
                    "city": address.get("city"),
                    "state": address.get("state"),
                    "postal_code": address.get("postal_code"),
                    "country": country,
                }
        changes = {
            "payment_status": PaymentStatus.PAID.value,
            "status": OrderStatus.PROCESSING.value,
        }
        if shipping_address is not None:
            changes["shipping_address"] = shipping_address
        await orders_collection().update_one(
            {"_id": order["_id"], "payment_status": PaymentStatus.UNPAID.value},
            {"$set": changes},
        )
    elif (
        order["payment_status"] == PaymentStatus.UNPAID.value
        and order.get("inventory_reserved", False)
    ):
        released = await orders_collection().find_one_and_update(
            {
                "_id": order["_id"],
                "payment_status": PaymentStatus.UNPAID.value,
                "stock_released": False,
            },
            {
                "$set": {
                    "stock_released": True,
                    "status": OrderStatus.CANCELLED.value,
                }
            },
            return_document=ReturnDocument.AFTER,
        )
        if released is not None:
            for item in order["items"]:
                await products_collection().update_one(
                    {"_id": ObjectId(item["product_id"])},
                    {"$inc": {"stock": item["quantity"]}},
                )
    try:
        await database_payment_event_insert(event_id)
    except DuplicateKeyError:
        pass
    return True


async def database_payment_event_insert(event_id: str) -> None:
    await payment_events_collection().insert_one(
        {"_id": event_id, "received_at": datetime.now(UTC)}
    )
