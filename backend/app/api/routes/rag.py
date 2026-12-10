"""Resume RAG ingestion, semantic query, and retrieval evaluation endpoints."""

import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.auth import get_current_user
from app.db.session import get_db_session
from app.models.resume import Resume
from app.models.user import User
from app.rag.evaluation import evaluate_queries
from app.rag.ingestion import index_resume
from app.rag.retriever import generate_grounded_answer, retrieve_resume_chunks
from app.schemas.rag import RagIngestRequest, RagIngestResponse, RagQueryRequest, RagQueryResponse, RagEvaluationRequest

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/rag", tags=["rag"])


async def _resume(resume_id: int, session: AsyncSession, user: User) -> Resume:
    record = await session.scalar(select(Resume).where(Resume.id == resume_id, Resume.owner_id == user.id))
    if record is None:
        raise HTTPException(status_code=404, detail="Resume not found")
    return record


@router.post("/ingest", response_model=RagIngestResponse)
async def ingest_resume(
    payload: RagIngestRequest, session: AsyncSession = Depends(get_db_session), user: User = Depends(get_current_user)
) -> RagIngestResponse:
    """Chunk a stored resume, embed it locally, and replace its Chroma vectors."""
    resume = await _resume(payload.resume_id, session, user)
    try:
        count = await run_in_threadpool(index_resume, resume.extracted_text, resume.id, resume.filename)
    except Exception as exc:
        logger.exception("RAG ingestion failed for resume %s", resume.id)
        raise HTTPException(status_code=503, detail="Resume could not be indexed. Check embedding model availability and server logs.") from exc
    resume.rag_chunk_count = count
    resume.rag_ingested_at = datetime.now(timezone.utc)
    await session.commit()
    return RagIngestResponse(
        resume_id=resume.id,
        filename=resume.filename,
        chunk_count=count,
        embedding_model=settings.embedding_model_name,
    )


@router.post("/query", response_model=RagQueryResponse)
async def query_resume(
    payload: RagQueryRequest, session: AsyncSession = Depends(get_db_session), user: User = Depends(get_current_user)
) -> RagQueryResponse:
    """Retrieve top-k passages from one resume and generate a grounded response."""
    resume = await _resume(payload.resume_id, session, user)
    if resume.rag_chunk_count < 1:
        raise HTTPException(status_code=409, detail="Resume has not been indexed. Call POST /api/rag/ingest first.")

    def query() -> tuple[list[dict], str, str]:
        sources = retrieve_resume_chunks(payload.question, resume.id, payload.top_k)
        answer, answer_mode = generate_grounded_answer(payload.question, sources)
        return sources, answer, answer_mode

    try:
        sources, answer, answer_mode = await run_in_threadpool(query)
    except Exception as exc:
        logger.exception("RAG query failed for resume %s", resume.id)
        raise HTTPException(status_code=503, detail="Resume retrieval or answer generation failed. Check server logs.") from exc
    return RagQueryResponse(
        resume_id=resume.id,
        question=payload.question,
        answer=answer,
        answer_mode=answer_mode,
        sources=sources,
    )


@router.post("/evaluate")
async def evaluate_resume_retrieval(
    payload: RagEvaluationRequest, session: AsyncSession = Depends(get_db_session), user: User = Depends(get_current_user)
) -> dict:
    """Compute hit rate, recall@k, and MRR against expected source IDs."""
    resume = await _resume(payload.resume_id, session, user)
    if resume.rag_chunk_count < 1:
        raise HTTPException(status_code=409, detail="Resume has not been indexed. Call POST /api/rag/ingest first.")
    samples = [sample.model_dump() for sample in payload.samples]

    def evaluate() -> dict:
        return evaluate_queries(
            samples,
            payload.top_k,
            lambda question, top_k: retrieve_resume_chunks(question, resume.id, top_k),
        )

    try:
        return await run_in_threadpool(evaluate)
    except Exception as exc:
        logger.exception("RAG evaluation failed for resume %s", resume.id)
        raise HTTPException(status_code=503, detail="Retrieval evaluation failed. Check server logs.") from exc
