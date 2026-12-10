"""Resume upload, retrieval, analysis, and deletion endpoints."""

import logging
import re
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.auth import get_current_user
from app.db.session import get_db_session
from app.models.resume import Resume
from app.models.user import User
from app.models.generated_document import GeneratedDocument
from app.rag.retriever import delete_resume_vectors
from app.schemas.resume import ResumeAnalysis, ResumeDetail, ResumeRead
from app.services.resume_parser import analyze_resume, extract_resume_text

logger = logging.getLogger(__name__)
router = APIRouter(tags=["resumes"])
ALLOWED_EXTENSIONS = {".pdf": "application/pdf", ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}


async def _find_resume(resume_id: int, session: AsyncSession, user: User) -> Resume:
    resume = await session.scalar(select(Resume).where(Resume.id == resume_id, Resume.owner_id == user.id))
    if resume is None:
        raise HTTPException(status_code=404, detail="Resume not found")
    return resume


@router.post("/resume/upload", response_model=ResumeRead, status_code=status.HTTP_201_CREATED)
async def upload_resume(
    file: UploadFile = File(...), session: AsyncSession = Depends(get_db_session),
    user: User = Depends(get_current_user),
) -> Resume:
    """Validate, extract, analyze, and persist a PDF or DOCX resume."""
    safe_name = Path(file.filename or "resume").name
    suffix = Path(safe_name).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=415, detail="Only PDF and DOCX resumes are supported")
    if file.content_type not in {ALLOWED_EXTENSIONS[suffix], "application/octet-stream"}:
        raise HTTPException(status_code=415, detail="Uploaded content type does not match the file extension")

    data = await file.read(settings.max_resume_size_bytes + 1)
    await file.close()
    if not data:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")
    if len(data) > settings.max_resume_size_bytes:
        raise HTTPException(status_code=413, detail="Resume exceeds the 10 MB upload limit")
    try:
        extracted = await run_in_threadpool(extract_resume_text, safe_name, data)
    except Exception as exc:
        # Parser exceptions (malformed or unsupported documents) become safe client errors.
        logger.info("Resume parsing failed for %s: %s", suffix, type(exc).__name__)
        raise HTTPException(
            status_code=422,
            detail="Resume could not be parsed. Check that the file is valid, text-based, and not password-protected.",
        ) from exc

    analysis = analyze_resume(extracted)
    file_id = uuid4().hex
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    stored_path = settings.upload_dir / f"{file_id}{suffix}"
    await run_in_threadpool(stored_path.write_bytes, data)
    record = Resume(
        owner_id=user.id,
        filename=re.sub(r"[^A-Za-z0-9._ -]", "_", safe_name)[:255],
        content_type=ALLOWED_EXTENSIONS[suffix],
        storage_path=str(stored_path),
        extracted_text=extracted,
        analysis=analysis,
    )
    try:
        session.add(record)
        await session.commit()
        await session.refresh(record)
    except Exception:
        await session.rollback()
        stored_path.unlink(missing_ok=True)
        raise
    return record


@router.get("/resume", response_model=list[ResumeRead])
async def list_resumes(session: AsyncSession = Depends(get_db_session), user: User = Depends(get_current_user)) -> list[Resume]:
    result = await session.scalars(select(Resume).where(Resume.owner_id == user.id).order_by(Resume.uploaded_at.desc()))
    return list(result)


@router.get("/resume/{resume_id}", response_model=ResumeDetail)
async def get_resume(resume_id: int, session: AsyncSession = Depends(get_db_session), user: User = Depends(get_current_user)) -> Resume:
    return await _find_resume(resume_id, session, user)


@router.post("/analysis/resume", response_model=ResumeAnalysis)
async def analyze_stored_resume(
    resume_id: int, session: AsyncSession = Depends(get_db_session), user: User = Depends(get_current_user)
) -> dict[str, object]:
    """Re-run structured extraction for a stored resume."""
    resume = await _find_resume(resume_id, session, user)
    resume.analysis = analyze_resume(resume.extracted_text)
    await session.commit()
    return resume.analysis


@router.delete("/resume/{resume_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_resume(resume_id: int, session: AsyncSession = Depends(get_db_session), user: User = Depends(get_current_user)) -> None:
    resume = await _find_resume(resume_id, session, user)
    if settings.vector_store_dir.exists():
        try:
            await run_in_threadpool(delete_resume_vectors, resume.id)
        except Exception as exc:
            logger.exception("Could not remove vector chunks for resume %s", resume.id)
            raise HTTPException(status_code=503, detail="Resume vectors could not be removed; resume was retained.") from exc
    documents = await session.scalars(select(GeneratedDocument).where(GeneratedDocument.resume_id == resume.id))
    generated_root = settings.generated_document_dir.resolve()
    generated_paths = [
        path for item in documents
        if generated_root in (path := Path(item.storage_path).resolve()).parents
    ]
    await session.delete(resume)
    await session.commit()
    Path(resume.storage_path).unlink(missing_ok=True)
    for generated_path in generated_paths:
        generated_path.unlink(missing_ok=True)
