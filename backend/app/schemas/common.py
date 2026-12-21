from typing import Generic, TypeVar
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, model_validator

T = TypeVar("T")


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Response(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Page(Response, Generic[T]):
    items: list[T]
    total: int
    page: int
    size: int


class TimeRange(Request):
    start_at: AwareDatetime
    end_at: AwareDatetime

    @model_validator(mode="after")
    def ordered(self):
        if self.end_at <= self.start_at:
            raise ValueError("end_at must be after start_at")
        return self


class Slot(Response):
    slot_id: str
    start_at: AwareDatetime
    end_at: AwareDatetime


class Id(Response):
    id: UUID
