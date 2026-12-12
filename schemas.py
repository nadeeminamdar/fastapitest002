from datetime import datetime
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class InterviewBase(BaseModel):
    scheduled_at: datetime
    interviewer_name: str = Field(..., min_length=1, max_length=120)
    status: str = Field(default="scheduled", pattern="^(scheduled|completed|cancelled)$")
    notes: str | None = None


class InterviewCreate(InterviewBase):
    candidate_id: int


class InterviewUpdate(BaseModel):
    scheduled_at: datetime | None = None
    interviewer_name: str | None = Field(default=None, min_length=1, max_length=120)
    status: str | None = Field(default=None, pattern="^(scheduled|completed|cancelled)$")
    notes: str | None = None


class InterviewRead(InterviewBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    candidate_id: int


class CandidateBase(BaseModel):
    full_name: str = Field(..., min_length=1, max_length=120)
    email: EmailStr
    role_applied: str = Field(..., min_length=1, max_length=100)


class CandidateCreate(CandidateBase):
    pass


class CandidateRead(CandidateBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    interviews: list[InterviewRead] = []
