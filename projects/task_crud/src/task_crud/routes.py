from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from fastapi_service_core.passwords import verify_password
from pydantic import BaseModel, Field, field_validator
from pymongo.errors import DuplicateKeyError, PyMongoError

from . import auth, store
from .auth import UserContext, get_current_user, issue_token, require_admin
from .database import database, initialize_database
from .models import (
    SubtaskCreate,
    SubtaskResponse,
    SubtaskUpdate,
    TaskCreate,
    TaskListCreate,
    TaskListResponse,
    TaskListUpdate,
    TaskPage,
    TaskResponse,
    TaskStatus,
    TaskUpdate,
    TaskView,
)

router = APIRouter()
STATIC_DIR = Path(__file__).resolve().parent / "static"
tasks_router = APIRouter(
    prefix="/tasks",
    tags=["tasks"],
    dependencies=[Depends(get_current_user)],
)
lists_router = APIRouter(
    prefix="/lists",
    tags=["lists"],
    dependencies=[Depends(get_current_user)],
)


class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=128, pattern=r"^[a-zA-Z0-9_.@-]+$")
    password: str = Field(min_length=8, max_length=128)

    @field_validator("username")
    @classmethod
    def normalize_username(cls, value: str) -> str:
        return value.strip().lower()


class LoginRequest(BaseModel):
    username: str = Field(min_length=3, max_length=128, pattern=r"^[a-zA-Z0-9_.@-]+$")
    password: str = Field(min_length=1, max_length=128)

    @field_validator("username")
    @classmethod
    def normalize_username(cls, value: str) -> str:
        return value.strip().lower()


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    role: str


def mongo_unavailable() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="MongoDB unavailable. Check MONGO_URI and database connectivity.",
    )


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
    return {"service": "task-crud", "status": "healthy"}


@router.post("/auth/register", response_model=TokenResponse, status_code=201, tags=["auth"])
async def register(request: Credentials):
    if not auth.REGISTRATION_ENABLED:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account registration is disabled",
        )
    try:
        user = await store.create_user(request.username, request.password)
    except DuplicateKeyError as error:
        raise HTTPException(status_code=409, detail="That username is already taken") from error
    except PyMongoError as error:
        raise mongo_unavailable() from error
    token, expires_in = issue_token(user["username"], user["role"])
    return TokenResponse(
        access_token=token,
        expires_in=expires_in,
        role=user["role"],
    )


@router.post("/auth/login", response_model=TokenResponse, tags=["auth"])
async def login(request: LoginRequest):
    try:
        user = await store.get_user(request.username)
    except PyMongoError as error:
        raise mongo_unavailable() from error
    if (
        user is None
        or not verify_password(
            request.password,
            user["password_salt"],
            user["password_hash"],
        )
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token, expires_in = issue_token(user["username"], user["role"])
    return TokenResponse(access_token=token, expires_in=expires_in, role=user["role"])


@lists_router.get("/", response_model=list[TaskListResponse])
async def list_lists(user: Annotated[UserContext, Depends(get_current_user)]):
    try:
        return await store.list_lists(user.username)
    except PyMongoError as error:
        raise mongo_unavailable() from error


@lists_router.post("/", response_model=TaskListResponse, status_code=status.HTTP_201_CREATED)
async def create_list(
    request: TaskListCreate,
    user: Annotated[UserContext, Depends(get_current_user)],
):
    try:
        return await store.create_list(user.username, request.name)
    except DuplicateKeyError as error:
        raise HTTPException(status_code=409, detail="A list with this name already exists") from error
    except PyMongoError as error:
        raise mongo_unavailable() from error


@lists_router.put("/{list_id}", response_model=TaskListResponse)
async def update_list(
    list_id: str,
    request: TaskListUpdate,
    user: Annotated[UserContext, Depends(get_current_user)],
):
    try:
        task_list = await store.update_list(list_id, user.username, request.name)
    except DuplicateKeyError as error:
        raise HTTPException(status_code=409, detail="A list with this name already exists") from error
    except PyMongoError as error:
        raise mongo_unavailable() from error
    if task_list is None:
        raise HTTPException(status_code=404, detail="List not found or cannot be renamed")
    return task_list


@lists_router.delete(
    "/{list_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_list(list_id: str, user: Annotated[UserContext, Depends(get_current_user)]):
    try:
        deleted = await store.delete_list(list_id, user.username)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except PyMongoError as error:
        raise mongo_unavailable() from error
    if not deleted:
        raise HTTPException(status_code=404, detail="List not found or cannot be deleted")


@tasks_router.post("/", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
async def create_task(
    request: TaskCreate,
    user: Annotated[UserContext, Depends(get_current_user)],
):
    try:
        task = await store.create_task(request, user.username)
    except PyMongoError as error:
        raise mongo_unavailable() from error
    if task is None:
        raise HTTPException(status_code=404, detail="Task list not found")
    return task


@tasks_router.get("/", response_model=TaskPage)
async def list_tasks(
    user: Annotated[UserContext, Depends(get_current_user)],
    status_filter: Annotated[
        TaskStatus | None,
        Query(alias="status", description="Filter by task status"),
    ] = None,
    view: Annotated[
        TaskView,
        Query(description="Smart view: all, my_day, important, planned, or completed"),
    ] = TaskView.ALL,
    list_id: str | None = None,
    page: Annotated[int, Query(ge=1, description="1-based page number")] = 1,
    page_size: Annotated[
        int,
        Query(ge=1, le=100, description="Items per page (maximum 100)"),
    ] = 20,
):
    try:
        if list_id is not None and await store.get_list(list_id, user.username) is None:
            raise HTTPException(status_code=404, detail="Task list not found")
        items, total = await store.list_tasks(
            owner=user.username,
            status=status_filter,
            view=view,
            list_id=list_id,
            page=page,
            page_size=page_size,
        )
    except PyMongoError as error:
        raise mongo_unavailable() from error
    return TaskPage(
        items=items,
        page=page,
        page_size=page_size,
        total=total,
        total_pages=(total + page_size - 1) // page_size,
    )


@tasks_router.get("/{task_id}", response_model=TaskResponse)
async def read_task(task_id: str, user: Annotated[UserContext, Depends(get_current_user)]):
    try:
        task = await store.get_task(task_id, user.username)
    except PyMongoError as error:
        raise mongo_unavailable() from error
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@tasks_router.put("/{task_id}", response_model=TaskResponse)
async def update_task(
    task_id: str,
    request: TaskUpdate,
    user: Annotated[UserContext, Depends(get_current_user)],
):
    changes = request.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=422, detail="Provide at least one field to update")
    try:
        task = await store.update_task(task_id, user.username, changes)
    except PyMongoError as error:
        raise mongo_unavailable() from error
    if task is None:
        raise HTTPException(status_code=404, detail="Task or destination list not found")
    return task


@tasks_router.delete(
    "/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_admin)],
)
async def delete_task(task_id: str, user: Annotated[UserContext, Depends(get_current_user)]):
    try:
        deleted = await store.delete_task(task_id, user.username)
    except PyMongoError as error:
        raise mongo_unavailable() from error
    if not deleted:
        raise HTTPException(status_code=404, detail="Task not found")


@tasks_router.post(
    "/{task_id}/subtasks",
    response_model=SubtaskResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_subtask(
    task_id: str,
    request: SubtaskCreate,
    user: Annotated[UserContext, Depends(get_current_user)],
):
    try:
        subtask = await store.create_subtask(task_id, user.username, request.title)
    except PyMongoError as error:
        raise mongo_unavailable() from error
    if subtask is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return subtask


@tasks_router.patch(
    "/{task_id}/subtasks/{subtask_id}",
    response_model=SubtaskResponse,
)
async def update_subtask(
    task_id: str,
    subtask_id: str,
    request: SubtaskUpdate,
    user: Annotated[UserContext, Depends(get_current_user)],
):
    try:
        subtask = await store.update_subtask(
            task_id,
            subtask_id,
            user.username,
            request.model_dump(exclude_unset=True),
        )
    except PyMongoError as error:
        raise mongo_unavailable() from error
    if subtask is None:
        raise HTTPException(status_code=404, detail="Subtask not found")
    return subtask


@tasks_router.delete(
    "/{task_id}/subtasks/{subtask_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_subtask(
    task_id: str,
    subtask_id: str,
    user: Annotated[UserContext, Depends(get_current_user)],
):
    try:
        deleted = await store.delete_subtask(task_id, subtask_id, user.username)
    except PyMongoError as error:
        raise mongo_unavailable() from error
    if not deleted:
        raise HTTPException(status_code=404, detail="Subtask not found")


router.include_router(lists_router)
router.include_router(tasks_router)
