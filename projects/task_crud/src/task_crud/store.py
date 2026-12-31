import asyncio
import sqlite3
from datetime import UTC, date, datetime
from pathlib import Path

from bson import ObjectId
from bson.errors import InvalidId
from fastapi_service_core.passwords import hash_password
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from . import database as mongo_database
from .database import (
    initialize_database,
    task_lists_collection,
    tasks_collection,
    users_collection,
)
from .models import TaskCreate, TaskStatus, TaskView

LEGACY_DB_PATH = Path(__file__).resolve().parents[2] / "data" / "task_crud.sqlite3"
_legacy_migration_checked = False


async def create_user(username: str, password: str) -> dict:
    await initialize_database()
    salt, password_hash = hash_password(password)
    collection = users_collection()
    user = {
        "username": username,
        "password_salt": salt,
        "password_hash": password_hash,
        "role": "admin",
    }
    try:
        await collection.insert_one({"_id": "admin", **user})
    except DuplicateKeyError:
        if await collection.find_one({"_id": "admin"}) is None:
            raise
        user["role"] = "user"
        await collection.insert_one(user)
    return {"username": username, "role": user["role"]}


async def get_user(username: str) -> dict | None:
    await initialize_database()
    return await users_collection().find_one(
        {"username": username},
        {
            "_id": 0,
            "username": 1,
            "password_salt": 1,
            "password_hash": 1,
            "role": 1,
        },
    )


def _object_id(value: str | None) -> ObjectId | None:
    if value is None:
        return None
    try:
        return ObjectId(value)
    except (InvalidId, TypeError):
        return None


def _read_legacy_sqlite() -> tuple[list[dict], list[dict], list[dict]]:
    connection = sqlite3.connect(LEGACY_DB_PATH)
    connection.row_factory = sqlite3.Row
    try:
        connection.execute("PRAGMA query_only = ON")
        lists = [dict(row) for row in connection.execute("SELECT * FROM task_lists")]
        tasks = [dict(row) for row in connection.execute("SELECT * FROM tasks")]
        subtasks = [dict(row) for row in connection.execute("SELECT * FROM subtasks")]
        return lists, tasks, subtasks
    finally:
        connection.close()


async def _migrate_legacy_sqlite() -> None:
    global _legacy_migration_checked
    if _legacy_migration_checked:
        return
    if not LEGACY_DB_PATH.is_file():
        _legacy_migration_checked = True
        return

    migrations = mongo_database.database["task_crud_migrations"]
    if await migrations.find_one({"_id": "sqlite-v1"}):
        _legacy_migration_checked = True
        return

    legacy_lists, legacy_tasks, legacy_subtasks = await asyncio.to_thread(
        _read_legacy_sqlite
    )
    list_ids: dict[int, ObjectId] = {}
    lists_collection = task_lists_collection()
    for legacy_list in legacy_lists:
        existing = await lists_collection.find_one(
            {"owner": legacy_list["owner"], "name": legacy_list["name"]}
        )
        if existing:
            list_ids[legacy_list["id"]] = existing["_id"]
            continue
        list_id = ObjectId(f"{legacy_list['id']:024x}")
        await lists_collection.update_one(
            {"_id": list_id},
            {
                "$setOnInsert": {
                    "_id": list_id,
                    "owner": legacy_list["owner"],
                    "name": legacy_list["name"],
                    "is_default": bool(legacy_list["is_default"]),
                }
            },
            upsert=True,
        )
        list_ids[legacy_list["id"]] = list_id

    subtasks_by_task: dict[int, list[dict]] = {}
    for subtask in legacy_subtasks:
        subtasks_by_task.setdefault(subtask["task_id"], []).append(
            {
                "_id": ObjectId(f"{subtask['id']:024x}"),
                "title": subtask["title"],
                "completed": bool(subtask["completed"]),
            }
        )

    task_collection = tasks_collection()
    for task in legacy_tasks:
        list_id = list_ids.get(task["list_id"])
        if list_id is None:
            raise RuntimeError(f"Legacy task {task['id']} references a missing list")
        created_at = datetime.fromisoformat(task["created_at"])
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=UTC)
        document = {
            "_id": ObjectId(f"{task['id']:024x}"),
            "owner": task["owner"],
            "list_id": list_id,
            "title": task["title"],
            "description": task["description"],
            "status": task["status"],
            "due_date": task["due_date"],
            "important": bool(task["important"]),
            "my_day_date": task["my_day_date"],
            "created_at": created_at,
            "subtasks": subtasks_by_task.get(task["id"], []),
        }
        await task_collection.update_one(
            {"_id": document["_id"]},
            {"$setOnInsert": document},
            upsert=True,
        )

    try:
        await migrations.insert_one(
            {
                "_id": "sqlite-v1",
                "migrated_at": datetime.now(UTC),
                "lists": len(legacy_lists),
                "tasks": len(legacy_tasks),
                "subtasks": len(legacy_subtasks),
            }
        )
    except DuplicateKeyError:
        pass
    _legacy_migration_checked = True


async def _ensure_storage() -> None:
    await initialize_database()
    await _migrate_legacy_sqlite()


def _list_dict(document: dict) -> dict:
    return {
        "id": str(document["_id"]),
        "name": document["name"],
        "is_default": document["is_default"],
    }


async def ensure_default_list(owner: str) -> dict:
    await _ensure_storage()
    lists = task_lists_collection()
    task_list = await lists.find_one({"owner": owner, "is_default": True})
    if task_list is None:
        try:
            result = await lists.insert_one(
                {"owner": owner, "name": "Tasks", "is_default": True}
            )
            task_list = await lists.find_one({"_id": result.inserted_id})
        except DuplicateKeyError:
            task_list = await lists.find_one({"owner": owner, "is_default": True})
            if task_list is None:
                raise
    return _list_dict(task_list)


async def list_lists(owner: str) -> list[dict]:
    await ensure_default_list(owner)
    cursor = task_lists_collection().find({"owner": owner}).sort(
        [("is_default", -1), ("name", 1)]
    )
    return [_list_dict(document) for document in await cursor.to_list(length=None)]


async def get_list(list_id: str, owner: str) -> dict | None:
    await _ensure_storage()
    object_id = _object_id(list_id)
    if object_id is None:
        return None
    document = await task_lists_collection().find_one(
        {"_id": object_id, "owner": owner}
    )
    return _list_dict(document) if document else None


async def create_list(owner: str, name: str) -> dict:
    await _ensure_storage()
    document = {"owner": owner, "name": name, "is_default": False}
    result = await task_lists_collection().insert_one(document)
    document["_id"] = result.inserted_id
    return _list_dict(document)


async def update_list(list_id: str, owner: str, name: str) -> dict | None:
    await _ensure_storage()
    object_id = _object_id(list_id)
    if object_id is None:
        return None
    document = await task_lists_collection().find_one_and_update(
        {"_id": object_id, "owner": owner, "is_default": False},
        {"$set": {"name": name}},
        return_document=ReturnDocument.AFTER,
    )
    return _list_dict(document) if document else None


async def delete_list(list_id: str, owner: str) -> bool:
    await _ensure_storage()
    object_id = _object_id(list_id)
    if object_id is None:
        return False
    task_list = await task_lists_collection().find_one(
        {"_id": object_id, "owner": owner}
    )
    if task_list is None or task_list["is_default"]:
        return False
    if await tasks_collection().count_documents(
        {"list_id": object_id, "owner": owner}
    ):
        raise ValueError("Move or delete the list's tasks before deleting this list")
    result = await task_lists_collection().delete_one(
        {"_id": object_id, "owner": owner, "is_default": False}
    )
    return result.deleted_count > 0


def _task_dict(document: dict) -> dict:
    return {
        "id": str(document["_id"]),
        "list_id": str(document["list_id"]),
        "title": document["title"],
        "description": document["description"],
        "status": document["status"],
        "due_date": document.get("due_date"),
        "important": document["important"],
        "my_day": document.get("my_day_date") == date.today().isoformat(),
        "subtasks": [
            {
                "id": str(item["_id"]),
                "title": item["title"],
                "completed": item["completed"],
            }
            for item in document.get("subtasks", [])
        ],
    }


async def create_task(request: TaskCreate, owner: str) -> dict | None:
    default_list = await ensure_default_list(owner)
    list_id = request.list_id if request.list_id is not None else default_list["id"]
    task_list = await get_list(list_id, owner)
    if task_list is None:
        return None
    document = {
        "owner": owner,
        "list_id": ObjectId(task_list["id"]),
        "title": request.title,
        "description": request.description,
        "status": request.status.value,
        "due_date": request.due_date.isoformat() if request.due_date else None,
        "important": request.important,
        "my_day_date": date.today().isoformat() if request.my_day else None,
        "created_at": datetime.now(UTC).replace(microsecond=0),
        "subtasks": [],
    }
    result = await tasks_collection().insert_one(document)
    document["_id"] = result.inserted_id
    return _task_dict(document)


async def get_task(task_id: str, owner: str) -> dict | None:
    await _ensure_storage()
    object_id = _object_id(task_id)
    if object_id is None:
        return None
    document = await tasks_collection().find_one({"_id": object_id, "owner": owner})
    return _task_dict(document) if document else None


async def list_tasks(
    *,
    owner: str,
    status: TaskStatus | None,
    view: TaskView,
    list_id: str | None,
    page: int,
    page_size: int,
) -> tuple[list[dict], int]:
    await _ensure_storage()
    conditions: list[dict] = [{"owner": owner}]
    if status is not None:
        conditions.append({"status": status.value})
    if list_id is not None:
        object_id = _object_id(list_id)
        if object_id is None:
            return [], 0
        conditions.append({"list_id": object_id})
    if view == TaskView.MY_DAY:
        conditions.append({"my_day_date": date.today().isoformat()})
    elif view == TaskView.IMPORTANT:
        conditions.append({"important": True})
    elif view == TaskView.PLANNED:
        conditions.extend([{"due_date": {"$ne": None}}, {"status": {"$ne": "done"}}])
    elif view == TaskView.COMPLETED:
        conditions.append({"status": "done"})

    query = conditions[0] if len(conditions) == 1 else {"$and": conditions}
    tasks = tasks_collection()
    total = await tasks.count_documents(query)
    cursor = (
        tasks.find(query)
        .sort([("due_date", 1), ("created_at", -1), ("_id", 1)])
        .skip((page - 1) * page_size)
        .limit(page_size)
    )
    documents = await cursor.to_list(length=page_size)
    return [_task_dict(document) for document in documents], total


async def update_task(task_id: str, owner: str, changes: dict) -> dict | None:
    await _ensure_storage()
    object_id = _object_id(task_id)
    if object_id is None:
        return None
    db_changes: dict = {}
    for key, value in changes.items():
        if key == "list_id":
            if value is None:
                value = (await ensure_default_list(owner))["id"]
            task_list = await get_list(value, owner)
            if task_list is None:
                return None
            db_changes[key] = ObjectId(task_list["id"])
        elif key == "my_day":
            db_changes["my_day_date"] = date.today().isoformat() if value else None
        elif key == "due_date":
            db_changes[key] = value.isoformat() if value else None
        elif key == "status":
            db_changes[key] = value.value if isinstance(value, TaskStatus) else value
        else:
            db_changes[key] = value
    if not db_changes:
        return await get_task(task_id, owner)
    result = await tasks_collection().update_one(
        {"_id": object_id, "owner": owner},
        {"$set": db_changes},
    )
    if result.matched_count == 0:
        return None
    return await get_task(task_id, owner)


async def delete_task(task_id: str, owner: str) -> bool:
    await _ensure_storage()
    object_id = _object_id(task_id)
    if object_id is None:
        return False
    result = await tasks_collection().delete_one({"_id": object_id, "owner": owner})
    return result.deleted_count > 0


async def create_subtask(task_id: str, owner: str, title: str) -> dict | None:
    await _ensure_storage()
    object_id = _object_id(task_id)
    if object_id is None:
        return None
    subtask = {"_id": ObjectId(), "title": title, "completed": False}
    result = await tasks_collection().update_one(
        {"_id": object_id, "owner": owner},
        {"$push": {"subtasks": subtask}},
    )
    if result.matched_count == 0:
        return None
    return {"id": str(subtask["_id"]), "title": title, "completed": False}


async def update_subtask(
    task_id: str,
    subtask_id: str,
    owner: str,
    changes: dict,
) -> dict | None:
    await _ensure_storage()
    task_object_id = _object_id(task_id)
    subtask_object_id = _object_id(subtask_id)
    if task_object_id is None or subtask_object_id is None or not changes:
        return None
    document = await tasks_collection().find_one_and_update(
        {
            "_id": task_object_id,
            "owner": owner,
            "subtasks._id": subtask_object_id,
        },
        {
            "$set": {
                f"subtasks.$.{key}": value
                for key, value in changes.items()
            }
        },
        return_document=ReturnDocument.AFTER,
    )
    if document is None:
        return None
    subtask = next(
        item for item in document["subtasks"] if item["_id"] == subtask_object_id
    )
    return {
        "id": str(subtask["_id"]),
        "title": subtask["title"],
        "completed": subtask["completed"],
    }


async def delete_subtask(task_id: str, subtask_id: str, owner: str) -> bool:
    await _ensure_storage()
    task_object_id = _object_id(task_id)
    subtask_object_id = _object_id(subtask_id)
    if task_object_id is None or subtask_object_id is None:
        return False
    result = await tasks_collection().update_one(
        {
            "_id": task_object_id,
            "owner": owner,
            "subtasks._id": subtask_object_id,
        },
        {"$pull": {"subtasks": {"_id": subtask_object_id}}},
    )
    return result.matched_count > 0
