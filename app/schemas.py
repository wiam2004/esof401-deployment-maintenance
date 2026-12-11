from datetime import date, datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class AssignmentStatus(str, Enum):
    pending = "pending"
    in_progress = "in_progress"
    completed = "completed"


class AssignmentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=200)
    course: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=2000)
    due_date: date
    status: AssignmentStatus = AssignmentStatus.pending


class AssignmentUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str | None = Field(default=None, min_length=1, max_length=200)
    course: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=2000)
    due_date: date | None = None
    status: AssignmentStatus | None = None


class Assignment(BaseModel):
    id: int
    title: str
    course: str
    description: str
    due_date: date
    status: AssignmentStatus
    created_at: datetime
