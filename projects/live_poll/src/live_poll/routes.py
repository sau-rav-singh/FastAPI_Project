import uuid
from pathlib import Path

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from pymongo import ReturnDocument
from pymongo.errors import PyMongoError

from .database import polls_collection
from .models import PollCreate, PollResponse, VoteRequest
from .ws_manager import ConnectionManager

router = APIRouter()
manager = ConnectionManager()
STATIC_DIR = Path(__file__).resolve().parent / "static"


def poll_response(document: dict) -> PollResponse:
    options = []
    total_votes = sum(option["votes"] for option in document["options"])
    for option in document["options"]:
        percentage = (option["votes"] / total_votes * 100) if total_votes else 0.0
        options.append({
            "id": option["id"],
            "label": option["label"],
            "votes": option["votes"],
            "percentage": round(percentage, 1),
        })
    return PollResponse(
        id=str(document["_id"]),
        title=document["title"],
        options=options,
        total_votes=total_votes,
    )


def object_id(poll_id: str) -> ObjectId:
    try:
        return ObjectId(poll_id)
    except (InvalidId, TypeError):
        raise HTTPException(status_code=404, detail="Poll not found")


async def get_poll(poll_id: str) -> dict:
    try:
        document = await polls_collection().find_one({"_id": object_id(poll_id)})
    except PyMongoError as error:
        raise HTTPException(
            status_code=503,
            detail="MongoDB unavailable. Check MONGO_URI and database connectivity.",
        ) from error
    if document is None:
        raise HTTPException(status_code=404, detail="Poll not found")
    return document


@router.get("/health")
async def health():
    try:
        await polls_collection().database.command("ping")
    except PyMongoError as error:
        raise HTTPException(
            status_code=503,
            detail="MongoDB unavailable. Check MONGO_URI and database connectivity.",
        ) from error
    return {"service": "live-poll", "status": "healthy"}


@router.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")


@router.get("/poll/{poll_id}")
def voting_page(poll_id: str):
    return FileResponse(STATIC_DIR / "poll.html")


@router.get("/results/{poll_id}")
def results_page(poll_id: str):
    return FileResponse(STATIC_DIR / "results.html")


@router.post("/polls/", response_model=PollResponse, status_code=201)
async def create_poll(request: PollCreate):
    document = {
        "title": request.title,
        "options": [
            {"id": uuid.uuid4().hex, "label": option.label, "votes": 0}
            for option in request.options
        ],
    }
    try:
        result = await polls_collection().insert_one(document)
    except PyMongoError as error:
        raise HTTPException(
            status_code=503,
            detail="MongoDB unavailable. Check MONGO_URI and database connectivity.",
        ) from error
    document["_id"] = result.inserted_id
    return poll_response(document)


@router.get("/polls/", response_model=list[PollResponse])
async def list_polls():
    try:
        documents = await polls_collection().find().sort("_id", -1).to_list(length=50)
    except PyMongoError as error:
        raise HTTPException(
            status_code=503,
            detail="MongoDB unavailable. Check MONGO_URI and database connectivity.",
        ) from error
    return [poll_response(document) for document in documents]


@router.get("/polls/{poll_id}", response_model=PollResponse)
async def read_poll(poll_id: str):
    return poll_response(await get_poll(poll_id))


@router.post("/polls/{poll_id}/vote", response_model=PollResponse)
async def cast_vote(poll_id: str, request: VoteRequest):
    poll = await get_poll(poll_id)
    option_exists = any(option["id"] == request.option_id for option in poll["options"])
    if not option_exists:
        raise HTTPException(status_code=404, detail="Poll option not found")

    try:
        updated = await polls_collection().find_one_and_update(
            {"_id": poll["_id"], "options.id": request.option_id},
            {"$inc": {"options.$.votes": 1}},
            return_document=ReturnDocument.AFTER,
        )
    except PyMongoError as error:
        raise HTTPException(
            status_code=503,
            detail="MongoDB unavailable. Check MONGO_URI and database connectivity.",
        ) from error
    if updated is None:
        raise HTTPException(status_code=404, detail="Poll option not found")

    response = poll_response(updated)
    await manager.broadcast_to_room(poll_id, response.model_dump())
    return response


@router.websocket("/ws/polls/{poll_id}")
async def poll_websocket(websocket: WebSocket, poll_id: str):
    await manager.connect(poll_id, websocket)
    try:
        try:
            poll = await get_poll(poll_id)
            await websocket.send_json(poll_response(poll).model_dump())
        except HTTPException as error:
            await websocket.send_json({"error": error.detail})

        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(poll_id, websocket)
