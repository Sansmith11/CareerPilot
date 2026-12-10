"""Application tracker request and response schemas."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

ApplicationStatus = Literal["Saved", "Applied", "Assessment", "Interview", "Selected", "Rejected"]


class ApplicationCreate(BaseModel):
    job_id: int = Field(gt=0)
    status: ApplicationStatus = "Saved"
    applied_date: date | None = None
    notes: str = Field(default="", max_length=4000)


class ApplicationUpdate(BaseModel):
    status: ApplicationStatus | None = None
    applied_date: date | None = None
    notes: str | None = Field(default=None, max_length=4000)

    @field_validator("status", "notes")
    @classmethod
    def reject_null_status_and_notes(cls, value):
        if value is None:
            raise ValueError("This field cannot be null")
        return value


class ApplicationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    job_id: int
    status: ApplicationStatus
    applied_date: date | None
    notes: str
    created_at: datetime
