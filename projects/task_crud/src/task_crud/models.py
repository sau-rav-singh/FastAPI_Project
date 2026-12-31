from datetime import date
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator


class TaskStatus(StrEnum):
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    DONE = "done"


class TaskView(StrEnum):
    ALL = "all"
    MY_DAY = "my_day"
    IMPORTANT = "important"
    PLANNED = "planned"
    COMPLETED = "completed"


class TaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    description: str = Field(default="", max_length=2000)
    status: TaskStatus = TaskStatus.TODO
    list_id: str | None = None
    due_date: date | None = None
    important: bool = False
    my_day: bool = False

    @field_validator("title")
    @classmethod
    def title_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Title cannot be blank")
        return value


class TaskUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    status: TaskStatus | None = None
    list_id: str | None = None
    due_date: date | None = None
    important: bool | None = None
    my_day: bool | None = None

    @field_validator("title")
    @classmethod
    def title_must_not_be_blank(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("Title cannot be null")
        value = value.strip()
        if not value:
            raise ValueError("Title cannot be blank")
        return value

    @field_validator("description")
    @classmethod
    def description_cannot_be_null(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("Description cannot be null")
        return value

    @field_validator("status")
    @classmethod
    def status_cannot_be_null(cls, value: TaskStatus | None) -> TaskStatus:
        if value is None:
            raise ValueError("Status cannot be null")
        return value

    @field_validator("important", "my_day")
    @classmethod
    def flags_cannot_be_null(cls, value: bool | None) -> bool:
        if value is None:
            raise ValueError("Flag values cannot be null")
        return value


class SubtaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=160)

    @field_validator("title")
    @classmethod
    def title_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Title cannot be blank")
        return value


class SubtaskUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    completed: bool | None = None

    @field_validator("title")
    @classmethod
    def title_must_not_be_blank(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("Title cannot be null")
        value = value.strip()
        if not value:
            raise ValueError("Title cannot be blank")
        return value

    @field_validator("completed")
    @classmethod
    def completed_cannot_be_null(cls, value: bool | None) -> bool:
        if value is None:
            raise ValueError("Completed cannot be null")
        return value


class TaskListCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)

    @field_validator("name")
    @classmethod
    def name_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("List name cannot be blank")
        return value


class TaskListUpdate(TaskListCreate):
    pass


class TaskListResponse(BaseModel):
    id: str
    name: str
    is_default: bool


class SubtaskResponse(BaseModel):
    id: str
    title: str
    completed: bool


class TaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    list_id: str
    title: str
    description: str
    status: TaskStatus
    due_date: date | None
    important: bool
    my_day: bool
    subtasks: list[SubtaskResponse]


class TaskPage(BaseModel):
    items: list[TaskResponse]
    page: int
    page_size: int
    total: int
    total_pages: int
