from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

NoteColor = Literal["yellow", "pink", "blue", "green", "lavender"]


class NoteCreate(BaseModel):
    title: str = Field(default="", max_length=120)
    content: str = Field(default="", max_length=20000)
    color: NoteColor = "yellow"

    @field_validator("title", "content")
    @classmethod
    def fields_cannot_be_null(cls, value: str) -> str:
        if value is None:
            raise ValueError("Text fields cannot be null")
        return value


class NoteUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=120)
    content: str | None = Field(default=None, max_length=20000)
    color: NoteColor | None = None
    pinned: bool | None = None
    archived: bool | None = None

    @field_validator("title", "content", "color", "pinned", "archived")
    @classmethod
    def fields_cannot_be_null(cls, value):
        if value is None:
            raise ValueError("Fields cannot be null")
        return value


class NoteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    content: str
    color: NoteColor
    pinned: bool
    archived: bool
    created_at: str
    updated_at: str
