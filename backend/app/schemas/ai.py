"""AI generation request and response schemas."""

from typing import Literal

from pydantic import BaseModel, Field


class GenerationRequest(BaseModel):
    resume_id: int = Field(gt=0)
    job_id: int = Field(gt=0)
    format: Literal["pdf", "docx"] = "pdf"


class GeneratedDocumentResponse(BaseModel):
    document_id: int
    filename: str
    format: Literal["pdf", "docx"]
    provider: str
    download_url: str
    source_policy: str


class InterviewPreparationRequest(BaseModel):
    resume_id: int = Field(gt=0)
    job_id: int = Field(gt=0)
    count: int = Field(default=8, ge=1, le=20)


class InterviewQuestion(BaseModel):
    category: str
    question: str
    difficulty: Literal["foundational", "intermediate", "advanced"]
    answer_guidance: str
    sample_answer: str
    explanation: str
    resume_evidence: list[str] = Field(default_factory=list)


class InterviewPreparationResponse(BaseModel):
    preparation_id: int
    resume_id: int
    job_id: int
    provider: str
    questions: list[InterviewQuestion]
