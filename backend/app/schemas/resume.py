"""Resume API response schemas."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ResumeAnalysis(BaseModel):
    skills: list[str] = Field(default_factory=list)
    education: list[str] = Field(default_factory=list)
    experience: list[str] = Field(default_factory=list)
    projects: list[str] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    word_count: int = 0


class ResumeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    content_type: str
    uploaded_at: datetime
    analysis: ResumeAnalysis
    rag_chunk_count: int = 0
    rag_ingested_at: datetime | None = None


class ResumeDetail(ResumeRead):
    extracted_text: str
