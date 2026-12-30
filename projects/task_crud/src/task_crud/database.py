import os
from pathlib import Path

from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo import ASCENDING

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


def task_lists_collection():
    return database["task_crud_lists"]


def tasks_collection():
    return database["task_crud_tasks"]


def users_collection():
    return database["task_crud_users"]


async def initialize_database() -> None:
    global _indexes_initialized
    if _indexes_initialized:
        return
    await task_lists_collection().create_index(
        [("owner", ASCENDING), ("name", ASCENDING)],
        unique=True,
    )
    await tasks_collection().create_index(
        [("owner", ASCENDING), ("list_id", ASCENDING), ("status", ASCENDING)]
    )
    await tasks_collection().create_index(
        [("owner", ASCENDING), ("due_date", ASCENDING)]
    )
    await tasks_collection().create_index(
        [("owner", ASCENDING), ("my_day_date", ASCENDING)]
    )
    await users_collection().create_index("username", unique=True)
    _indexes_initialized = True
