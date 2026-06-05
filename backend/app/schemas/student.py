"""Student schemas."""

import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.models.student import Gender, StudentStatus


class StudentCreate(BaseModel):
    admission_number: str = Field(min_length=1, max_length=50)
    full_name: str = Field(min_length=1, max_length=255)
    gender: Gender | None = None
    nemis_number: str | None = Field(default=None, max_length=50)
    status: StudentStatus = StudentStatus.active
    class_id: uuid.UUID | None = None
    stream_id: uuid.UUID | None = None


class StudentUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=255)
    gender: Gender | None = None
    nemis_number: str | None = Field(default=None, max_length=50)
    status: StudentStatus | None = None
    class_id: uuid.UUID | None = None
    stream_id: uuid.UUID | None = None


class ImportRowError(BaseModel):
    row: int
    message: str


class ImportResult(BaseModel):
    created: int
    skipped: int  # duplicates (admission number already present)
    errors: list[ImportRowError]


class StudentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    admission_number: str
    full_name: str
    gender: Gender | None
    nemis_number: str | None
    status: StudentStatus
    photo_url: str | None
    class_id: uuid.UUID | None
    stream_id: uuid.UUID | None
