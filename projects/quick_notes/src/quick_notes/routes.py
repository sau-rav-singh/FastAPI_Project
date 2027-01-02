from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from fastapi_service_core.passwords import verify_password
from pydantic import BaseModel, Field, field_validator
from pymongo.errors import DuplicateKeyError, PyMongoError

from . import auth, store
from .auth import UserContext, get_current_user, issue_token
from .database import database, initialize_database
from .models import NoteCreate, NoteResponse, NoteUpdate

router = APIRouter()
notes_router = APIRouter(
    prefix="/api/notes",
    tags=["notes"],
    dependencies=[Depends(get_current_user)],
)
STATIC_DIR = Path(__file__).resolve().parent / "static"


def mongo_unavailable() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="MongoDB unavailable. Check MONGO_URI and database connectivity.",
    )


class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=128, pattern=r"^[a-zA-Z0-9_.@-]+$")
    password: str = Field(min_length=8, max_length=128)

    @field_validator("username")
    @classmethod
    def normalize_username(cls, value: str) -> str:
        return value.strip().lower()


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    username: str


@router.get("/", include_in_schema=False)
def home():
    return FileResponse(STATIC_DIR / "index.html")


@router.get("/health")
async def health():
    try:
        await initialize_database()
        await database.command("ping")
    except PyMongoError as error:
        raise mongo_unavailable() from error
    return {"service": "quick-notes", "status": "healthy"}


@router.post("/auth/register", response_model=TokenResponse, status_code=201, tags=["auth"])
async def register(request: Credentials):
    if not auth.REGISTRATION_ENABLED:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account registration is disabled",
        )
    try:
        await store.create_user(request.username, request.password)
    except DuplicateKeyError as error:
        raise HTTPException(status_code=409, detail="That username is already taken") from error
    except PyMongoError as error:
        raise mongo_unavailable() from error
    token, expires_in = issue_token(request.username)
    return TokenResponse(
        access_token=token,
        expires_in=expires_in,
        username=request.username,
    )


@router.post("/auth/login", response_model=TokenResponse, tags=["auth"])
async def login(request: Credentials):
    try:
        user = await store.get_user(request.username)
    except PyMongoError as error:
        raise mongo_unavailable() from error
    if user is None or not verify_password(request.password, user["password_salt"], user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token, expires_in = issue_token(request.username)
    return TokenResponse(
        access_token=token,
        expires_in=expires_in,
        username=request.username,
    )


@notes_router.get("/", response_model=list[NoteResponse])
async def list_notes(
    user: Annotated[UserContext, Depends(get_current_user)],
    archived: bool = False,
):
    try:
        return await store.list_notes(user.username, archived=archived)
    except PyMongoError as error:
        raise mongo_unavailable() from error


@notes_router.post("/", response_model=NoteResponse, status_code=status.HTTP_201_CREATED)
async def create_note(
    request: NoteCreate,
    user: Annotated[UserContext, Depends(get_current_user)],
):
    try:
        return await store.create_note(user.username, request)
    except PyMongoError as error:
        raise mongo_unavailable() from error


@notes_router.put("/{note_id}", response_model=NoteResponse)
async def update_note(
    note_id: str,
    request: NoteUpdate,
    user: Annotated[UserContext, Depends(get_current_user)],
):
    changes = request.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=422, detail="Provide at least one field to update")
    try:
        note = await store.update_note(note_id, user.username, changes)
    except PyMongoError as error:
        raise mongo_unavailable() from error
    if note is None:
        raise HTTPException(status_code=404, detail="Note not found")
    return note


@notes_router.delete("/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_note(note_id: str, user: Annotated[UserContext, Depends(get_current_user)]):
    try:
        deleted = await store.delete_note(note_id, user.username)
    except PyMongoError as error:
        raise mongo_unavailable() from error
    if not deleted:
        raise HTTPException(status_code=404, detail="Note not found")


router.include_router(notes_router)
