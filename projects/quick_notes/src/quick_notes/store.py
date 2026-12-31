from datetime import UTC, datetime

from bson import ObjectId
from bson.errors import InvalidId
from fastapi_service_core.passwords import hash_password
from pymongo import ReturnDocument

from .database import initialize_database, notes_collection, users_collection
from .models import NoteCreate


async def create_user(username: str, password: str) -> None:
    await initialize_database()
    salt, hashed = hash_password(password)
    await users_collection().insert_one(
        {"username": username, "password_salt": salt, "password_hash": hashed}
    )


async def get_user(username: str) -> dict | None:
    await initialize_database()
    return await users_collection().find_one(
        {"username": username},
        {"_id": 0, "username": 1, "password_salt": 1, "password_hash": 1},
    )


def _note_dict(document: dict) -> dict:
    return {
        "id": str(document["_id"]),
        "title": document["title"],
        "content": document["content"],
        "color": document["color"],
        "pinned": document["pinned"],
        "archived": document["archived"],
        "created_at": document["created_at"].isoformat(timespec="seconds"),
        "updated_at": document["updated_at"].isoformat(timespec="seconds"),
    }


async def list_notes(owner: str, *, archived: bool = False) -> list[dict]:
    await initialize_database()
    cursor = (
        notes_collection()
        .find({"owner": owner, "archived": archived})
        .sort([("pinned", -1), ("updated_at", -1), ("_id", -1)])
    )
    documents = await cursor.to_list(length=None)
    return [_note_dict(document) for document in documents]


async def create_note(owner: str, note: NoteCreate) -> dict:
    await initialize_database()
    now = datetime.now(UTC)
    document = {
        "owner": owner,
        "title": note.title,
        "content": note.content,
        "color": note.color,
        "pinned": False,
        "archived": False,
        "created_at": now,
        "updated_at": now,
    }
    result = await notes_collection().insert_one(document)
    document["_id"] = result.inserted_id
    return _note_dict(document)


async def update_note(note_id: str, owner: str, changes: dict) -> dict | None:
    await initialize_database()
    try:
        object_id = ObjectId(note_id)
    except (InvalidId, TypeError):
        return None
    document = await notes_collection().find_one_and_update(
        {"_id": object_id, "owner": owner},
        {"$set": {**changes, "updated_at": datetime.now(UTC)}},
        return_document=ReturnDocument.AFTER,
    )
    return _note_dict(document) if document else None


async def delete_note(note_id: str, owner: str) -> bool:
    await initialize_database()
    try:
        object_id = ObjectId(note_id)
    except (InvalidId, TypeError):
        return False
    result = await notes_collection().delete_one({"_id": object_id, "owner": owner})
    return result.deleted_count > 0
