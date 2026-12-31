import os
from datetime import UTC, datetime
from pathlib import Path

from bson import ObjectId
from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo import ASCENDING, DESCENDING, TEXT

PROJECT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_DIR / ".env")

MONGO_URI = os.getenv("MONGO_URI", "mongodb://127.0.0.1:27017")
MONGO_DB = os.getenv("MONGO_DB", "personal_apps")
client = AsyncIOMotorClient(
    MONGO_URI,
    serverSelectionTimeoutMS=int(os.getenv("MONGO_SERVER_SELECTION_TIMEOUT_MS", "5000")),
    tz_aware=True,
)
database: AsyncIOMotorDatabase = client[MONGO_DB]
_indexes_initialized = False


def users_collection():
    return database["amazon_users"]


def products_collection():
    return database["amazon_products"]


def carts_collection():
    return database["amazon_carts"]


def orders_collection():
    return database["amazon_orders"]


def payment_events_collection():
    return database["amazon_payment_events"]


async def initialize_database() -> None:
    global _indexes_initialized
    if _indexes_initialized:
        return
    await users_collection().create_index([("email", ASCENDING)], unique=True)
    await products_collection().create_index(
        [("active", ASCENDING), ("category", ASCENDING), ("created_at", DESCENDING)]
    )
    await products_collection().create_index(
        [("name", TEXT), ("description", TEXT), ("category", TEXT)]
    )
    await carts_collection().create_index([("owner", ASCENDING)], unique=True)
    await orders_collection().create_index(
        [("owner", ASCENDING), ("created_at", DESCENDING)]
    )
    await orders_collection().create_index([("created_at", DESCENDING)])
    await orders_collection().create_index(
        [("owner", ASCENDING), ("idempotency_key", ASCENDING)],
        unique=True,
        partialFilterExpression={"idempotency_key": {"$type": "string"}},
    )
    await orders_collection().create_index(
        [("stripe_session_id", ASCENDING)], sparse=True, unique=True
    )
    now = datetime.now(UTC)
    sample_products = [
        {
            "_id": "65a000000000000000000001",
            "name": "Wireless Mechanical Keyboard",
            "description": "A compact keyboard for a more satisfying workday.",
            "category": "Electronics",
            "price": 549900,
            "stock": 18,
        },
        {
            "_id": "65a000000000000000000002",
            "name": "Warm Glow Desk Lamp",
            "description": "Soft, adjustable light for late-night reading.",
            "category": "Home",
            "price": 229900,
            "stock": 24,
        },
        {
            "_id": "65a000000000000000000003",
            "name": "Everyday Wireless Headphones",
            "description": "Comfortable over-ear sound for work and travel.",
            "category": "Audio",
            "price": 399900,
            "stock": 12,
        },
        {
            "_id": "65a000000000000000000004",
            "name": "The Daily Notes Notebook",
            "description": "A sturdy, lay-flat notebook for ideas and plans.",
            "category": "Stationery",
            "price": 49900,
            "stock": 40,
        },
    ]
    for product in sample_products:
        product_id = ObjectId(product.pop("_id"))
        await products_collection().update_one(
            {"_id": product_id},
            {
                "$setOnInsert": {
                    **product,
                    "image_url": "",
                    "active": True,
                    "sample": True,
                    "created_at": now,
                }
            },
            upsert=True,
        )
    _indexes_initialized = True
