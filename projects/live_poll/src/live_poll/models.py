from pydantic import BaseModel, Field, field_validator


class PollOptionInput(BaseModel):
    label: str = Field(min_length=1, max_length=80)


class PollCreate(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    options: list[PollOptionInput] = Field(min_length=2, max_length=10)

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Title cannot be blank")
        return value

    @field_validator("options")
    @classmethod
    def clean_options(cls, values: list[PollOptionInput]) -> list[PollOptionInput]:
        labels = [value.label.strip() for value in values]
        if any(not label for label in labels):
            raise ValueError("Option labels cannot be blank")
        if len({label.casefold() for label in labels}) != len(labels):
            raise ValueError("Option labels must be unique")
        for value, label in zip(values, labels):
            value.label = label
        return values


class VoteRequest(BaseModel):
    option_id: str = Field(min_length=1)


class OptionResponse(BaseModel):
    id: str
    label: str
    votes: int
    percentage: float


class PollResponse(BaseModel):
    id: str
    title: str
    options: list[OptionResponse]
    total_votes: int
