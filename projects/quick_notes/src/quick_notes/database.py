import os
from pathlib import Path

from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo import ASCENDING, DESCENDING

PROJECT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_DIR / ".env")

MONGO_URI = os.getenv("MONGO_URI", "mongodb://127.0.0.1:27017")
MONGO_DB = os.getenv("MONGO_DB", "live_poll")

client = AsyncIOMotorClient(
    MONGO_URI,
    serverSelectionTimeoutMS=int(os.getenv("MONGO_SERVER_SELECTION_TIMEOUT_MS", "5000")),
    tz_aware=True,
)
database: AsyncIOMotorDatabase = client[MONGO_DB]
_indexes_initialized = False


def users_collection():
    return database["quick_notes_users"]


def notes_collection():
    return database["quick_notes_notes"]


async def initialize_database() -> None:
    global _indexes_initialized
    if _indexes_initialized:
        return
    await users_collection().create_index("username", unique=True)
    await notes_collection().create_index(
        [
            ("owner", ASCENDING),
            ("archived", ASCENDING),
            ("pinned", DESCENDING),
            ("updated_at", DESCENDING),
        ]
    )
    _indexes_initialized = True
