"""RAG ingestion, query, attribution, and retrieval evaluation schemas."""

from typing import Literal

from pydantic import BaseModel, Field


class RagIngestRequest(BaseModel):
    resume_id: int = Field(gt=0)


class RagIngestResponse(BaseModel):
    resume_id: int
    filename: str
    chunk_count: int
    embedding_model: str
    status: Literal["indexed"] = "indexed"


class RagQueryRequest(BaseModel):
    resume_id: int = Field(gt=0)
    question: str = Field(min_length=3, max_length=2000)
    top_k: int = Field(default=4, ge=1, le=10)


class RagSource(BaseModel):
    source_id: str
    filename: str
    chunk_index: int
    content: str
    relevance_score: float


class RagQueryResponse(BaseModel):
    resume_id: int
    question: str
    answer: str
    answer_mode: Literal["gemini", "retrieval_only"]
    sources: list[RagSource]


class RagEvaluationSample(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    expected_source_ids: list[str] = Field(min_length=1, max_length=20)


class RagEvaluationRequest(BaseModel):
    resume_id: int = Field(gt=0)
    samples: list[RagEvaluationSample] = Field(min_length=1, max_length=50)
    top_k: int = Field(default=4, ge=1, le=10)
