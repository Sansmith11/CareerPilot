"""Career document generation and interview preparation endpoints."""

from __future__ import annotations

import logging
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.config import settings
from app.db.session import get_db_session
from app.auth import get_current_user
from app.models.generated_document import GeneratedDocument, InterviewPreparation
from app.models.job import Job
from app.models.resume import Resume
from app.models.user import User
from app.schemas.ai import (
    GeneratedDocumentResponse,
    GenerationRequest,
    InterviewPreparationRequest,
    InterviewPreparationResponse,
    InterviewQuestion,
)
from app.services.ai_generation import (
    generate_cover_letter_with_ai,
    generate_interview_with_ai,
    generate_resume_with_ai,
)
from app.services.document_renderer import render_cover_letter, render_resume
from app.services.job_analysis import analyze_job_description

router = APIRouter(prefix="/ai", tags=["AI generation"])
logger = logging.getLogger(__name__)


async def _source(resume_id: int, job_id: int, session: AsyncSession, user: User) -> tuple[Resume, Job, dict]:
    resume = await session.scalar(select(Resume).where(Resume.id == resume_id, Resume.owner_id == user.id))
    job = await session.scalar(select(Job).where(Job.id == job_id, Job.owner_id == user.id))
    if resume is None:
        raise HTTPException(status_code=404, detail="Resume not found")
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    analysis = analyze_job_description(job.description, title=job.title, company=job.company, location=job.location)
    return resume, job, analysis


async def _create_document(kind: str, request: GenerationRequest, session: AsyncSession, user: User) -> GeneratedDocumentResponse:
    resume, job, analysis = await _source(request.resume_id, request.job_id, session, user)
    if kind == "resume":
        content, provider = await run_in_threadpool(generate_resume_with_ai, resume.extracted_text, analysis)
        rendered = render_resume(content, request.format)
        policy = str(content.get("source_policy", "Resume content is grounded in source resume text."))
        basename = "tailored_resume"
    else:
        content, provider = await run_in_threadpool(generate_cover_letter_with_ai, resume.extracted_text, analysis)
        rendered = render_cover_letter(content, request.format, f"Cover Letter — {job.title}")
        policy = "Claims use extracted resume evidence; review and personalize before sending."
        basename = "cover_letter"
    data, content_type, extension = rendered
    settings.generated_document_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{basename}_{uuid4().hex[:12]}.{extension}"
    path = settings.generated_document_dir / filename
    path.write_bytes(data)
    record = GeneratedDocument(
        resume_id=resume.id,
        job_id=job.id,
        document_type=kind,
        filename=filename,
        content_type=content_type,
        storage_path=str(path.resolve()),
        provider=provider,
    )
    try:
        session.add(record)
        await session.commit()
        await session.refresh(record)
    except Exception:
        await session.rollback()
        path.unlink(missing_ok=True)
        raise
    return GeneratedDocumentResponse(
        document_id=record.id,
        filename=filename,
        format=extension,
        provider=provider,
        download_url=f"/api/ai/download/{record.id}",
        source_policy=policy,
    )


@router.post("/generate-resume", response_model=GeneratedDocumentResponse, status_code=201)
async def generate_resume(request: GenerationRequest, session: AsyncSession = Depends(get_db_session), user: User = Depends(get_current_user)):
    return await _create_document("resume", request, session, user)


@router.post("/generate-cover-letter", response_model=GeneratedDocumentResponse, status_code=201)
async def generate_cover_letter(request: GenerationRequest, session: AsyncSession = Depends(get_db_session), user: User = Depends(get_current_user)):
    return await _create_document("cover_letter", request, session, user)


@router.get("/download/{document_id}")
async def download_document(document_id: int, session: AsyncSession = Depends(get_db_session), user: User = Depends(get_current_user)):
    record = await session.scalar(
        select(GeneratedDocument).join(Resume, GeneratedDocument.resume_id == Resume.id)
        .join(Job, GeneratedDocument.job_id == Job.id)
        .where(GeneratedDocument.id == document_id, Resume.owner_id == user.id, Job.owner_id == user.id)
    )
    if record is None:
        raise HTTPException(status_code=404, detail="Generated document not found")
    path = Path(record.storage_path).resolve()
    root = settings.generated_document_dir.resolve()
    if root not in path.parents or not path.is_file():
        logger.error("Generated document path is missing or outside configured storage: id=%s", record.id)
        raise HTTPException(status_code=404, detail="Generated document file is unavailable")
    return FileResponse(path, media_type=record.content_type, filename=record.filename)


@router.post("/interview-preparation", response_model=InterviewPreparationResponse, status_code=201)
async def interview_preparation(
    request: InterviewPreparationRequest,
    session: AsyncSession = Depends(get_db_session),
    user: User = Depends(get_current_user),
):
    resume, job, analysis = await _source(request.resume_id, request.job_id, session, user)
    questions, provider = await run_in_threadpool(
        generate_interview_with_ai, resume.extracted_text, analysis, request.count
    )
    for item in questions:
        evidence_text = item.get("resume_evidence", "")
        evidence = [line.strip() for line in evidence_text.split("|") if line.strip()]
        if evidence_text.startswith("No matching") or evidence_text == "Use your own motivation and examples.":
            evidence = []
        item["sample_answer"] = "Use this documented example: " + evidence[0] if evidence else "No matching resume evidence was detected. Describe your actual exposure honestly and avoid implying experience you do not have."
        item["explanation"] = "Answer with a real example; include scope and results only when you can verify them."
        item["resume_evidence"] = evidence
    saved = InterviewPreparation(resume_id=resume.id, job_id=job.id, questions=questions, provider=provider)
    session.add(saved)
    await session.commit()
    await session.refresh(saved)
    return InterviewPreparationResponse(
        preparation_id=saved.id,
        resume_id=resume.id,
        job_id=job.id,
        provider=provider,
        questions=[InterviewQuestion(**item) for item in questions],
    )


@router.get("/interview-preparation/{preparation_id}", response_model=InterviewPreparationResponse)
async def get_interview_preparation(preparation_id: int, session: AsyncSession = Depends(get_db_session), user: User = Depends(get_current_user)):
    saved = await session.scalar(
        select(InterviewPreparation).join(Resume, InterviewPreparation.resume_id == Resume.id)
        .join(Job, InterviewPreparation.job_id == Job.id)
        .where(InterviewPreparation.id == preparation_id, Resume.owner_id == user.id, Job.owner_id == user.id)
    )
    if saved is None:
        raise HTTPException(status_code=404, detail="Interview preparation not found")
    return InterviewPreparationResponse(
        preparation_id=saved.id,
        resume_id=saved.resume_id,
        job_id=saved.job_id,
        provider=saved.provider,
        questions=[InterviewQuestion(**item) for item in saved.questions],
    )
