"""Saved job descriptions and resume-to-job matching endpoints."""

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db_session
from app.auth import get_current_user
from app.config import settings
from app.models.job import Job, JobMatch
from app.models.resume import Resume
from app.models.generated_document import GeneratedDocument
from app.models.user import User
from app.schemas.job import JobAnalysis, JobDescriptionInput, JobRead, JobUpdate, MatchInput, MatchReport
from app.services.job_analysis import analyze_job_description, calculate_resume_match
from app.services.resume_parser import analyze_resume

router = APIRouter(tags=["jobs", "analysis"])


@router.post("/analysis/job-description", response_model=JobAnalysis, status_code=status.HTTP_201_CREATED)
async def analyze_and_save_job_description(
    payload: JobDescriptionInput, session: AsyncSession = Depends(get_db_session), user: User = Depends(get_current_user)
) -> dict[str, object]:
    """Extract structured requirements, save the job description, and return its ID."""
    source_url = str(payload.source_url) if payload.source_url else None
    analysis = analyze_job_description(
        payload.description,
        title=payload.title.strip() or "Untitled role",
        company=payload.company,
        location=payload.location,
    )
    job = Job(
        owner_id=user.id,
        title=analysis["title"],
        company=payload.company,
        location=payload.location,
        source_url=source_url,
        description=payload.description.strip(),
        analysis=analysis,
    )
    session.add(job)
    await session.flush()
    analysis["job_id"] = job.id
    job.analysis = analysis
    await session.commit()
    await session.refresh(job)
    return {**analysis, "job_id": job.id}


@router.get("/jobs", response_model=list[JobRead])
async def list_jobs(session: AsyncSession = Depends(get_db_session), user: User = Depends(get_current_user)) -> list[Job]:
    result = await session.scalars(select(Job).where(Job.owner_id == user.id).order_by(Job.created_at.desc()))
    return list(result)


@router.get("/jobs/{job_id}", response_model=JobRead)
async def get_job(job_id: int, session: AsyncSession = Depends(get_db_session), user: User = Depends(get_current_user)) -> Job:
    job = await session.scalar(select(Job).where(Job.id == job_id, Job.owner_id == user.id))
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@router.patch("/jobs/{job_id}", response_model=JobRead)
async def update_job(
    job_id: int, payload: JobUpdate,
    session: AsyncSession = Depends(get_db_session), user: User = Depends(get_current_user),
) -> Job:
    job = await session.scalar(select(Job).where(Job.id == job_id, Job.owner_id == user.id))
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    for key, value in payload.model_dump(exclude_unset=True).items():
        if key == "source_url" and value is not None:
            value = str(value)
        setattr(job, key, value)
    job.analysis = analyze_job_description(
        job.description, title=job.title, company=job.company, location=job.location
    )
    await session.commit()
    await session.refresh(job)
    return job


@router.delete("/jobs/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_job(
    job_id: int, session: AsyncSession = Depends(get_db_session), user: User = Depends(get_current_user)
) -> Response:
    job = await session.scalar(select(Job).where(Job.id == job_id, Job.owner_id == user.id))
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    records = await session.scalars(select(GeneratedDocument).where(GeneratedDocument.job_id == job.id))
    root = settings.generated_document_dir.resolve()
    paths = [path for record in records if root in (path := Path(record.storage_path).resolve()).parents]
    await session.delete(job)
    await session.commit()
    for path in paths:
        path.unlink(missing_ok=True)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/analysis/match", response_model=MatchReport, status_code=status.HTTP_200_OK)
async def match_resume_to_job(
    payload: MatchInput, session: AsyncSession = Depends(get_db_session), user: User = Depends(get_current_user)
) -> dict[str, object]:
    """Calculate and persist a transparent resume-to-job comparison."""
    resume = await session.scalar(select(Resume).where(Resume.id == payload.resume_id, Resume.owner_id == user.id))
    if resume is None:
        raise HTTPException(status_code=404, detail="Resume not found")
    job = await session.scalar(select(Job).where(Job.id == payload.job_id, Job.owner_id == user.id))
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")

    current_resume_analysis = analyze_resume(resume.extracted_text)
    current_job_analysis = analyze_job_description(
        job.description, title=job.title, company=job.company, location=job.location
    )
    report = calculate_resume_match(resume.extracted_text, current_resume_analysis, current_job_analysis)
    match = await session.scalar(
        select(JobMatch).where(JobMatch.resume_id == resume.id, JobMatch.job_id == job.id)
    )
    if match is None:
        match = JobMatch(
            resume_id=resume.id,
            job_id=job.id,
            match_score=report["match_score"],
            matching_skills=report["matching_skills"],
            missing_skills=report["missing_skills"],
            report=report,
        )
        session.add(match)
    else:
        match.match_score = report["match_score"]
        match.matching_skills = report["matching_skills"]
        match.missing_skills = report["missing_skills"]
        match.report = report
    await session.commit()
    await session.refresh(match)
    return {
        "id": match.id,
        "resume_id": match.resume_id,
        "job_id": match.job_id,
        "match_score": match.match_score,
        "matching_skills": match.matching_skills,
        "missing_skills": match.missing_skills,
        "breakdown": report["breakdown"],
        "methodology": report["methodology"],
        "limitations": report["limitations"],
        "created_at": match.created_at,
    }
