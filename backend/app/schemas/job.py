"""Job description and transparent matching schemas."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator


class JobDescriptionInput(BaseModel):
    title: str = Field(default="Untitled role", max_length=255)
    company: str | None = Field(default=None, max_length=255)
    location: str | None = Field(default=None, max_length=255)
    source_url: HttpUrl | None = None
    description: str = Field(min_length=30, max_length=50_000)

    @field_validator("description")
    @classmethod
    def strip_description(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 30:
            raise ValueError("Job description must contain at least 30 non-whitespace characters")
        return value


class JobUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    company: str | None = Field(default=None, max_length=255)
    location: str | None = Field(default=None, max_length=255)
    source_url: HttpUrl | None = None
    description: str | None = Field(default=None, min_length=30, max_length=50_000)

    @field_validator("title", "description")
    @classmethod
    def reject_null_required_fields(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("This field cannot be null")
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank")
        return value

    @field_validator("description")
    @classmethod
    def strip_optional_description(cls, value: str | None) -> str | None:
        if value is None:
            return value
        value = value.strip()
        if len(value) < 30:
            raise ValueError("Job description must contain at least 30 non-whitespace characters")
        return value


class JobAnalysis(BaseModel):
    job_id: int | None = None
    title: str
    company: str | None = None
    location: str | None = None
    required_skills: list[str]
    preferred_skills: list[str]
    detected_skills: list[str]
    experience_requirements: list[str]
    education_requirements: list[str]
    responsibilities: list[str]
    keywords: list[str]
    classification_note: str


class JobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    company: str | None
    location: str | None
    description: str
    source_url: str | None
    analysis: dict
    created_at: datetime


class MatchInput(BaseModel):
    resume_id: int = Field(gt=0)
    job_id: int = Field(gt=0)


class ScoreBreakdown(BaseModel):
    skill_coverage: int
    experience_evidence: int
    project_evidence: int


class MatchReport(BaseModel):
    id: int | None = None
    resume_id: int
    job_id: int
    match_score: int
    matching_skills: list[str]
    missing_skills: list[str]
    breakdown: ScoreBreakdown
    methodology: str
    limitations: list[str]
    created_at: datetime | None = None
