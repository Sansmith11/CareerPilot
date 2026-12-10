"""Business implementations for the CareerPilot MCP tool surface."""

import asyncio
from datetime import date
from typing import Any

from sqlalchemy import select

from app.agents.job_search import JobSearchAgent
from app.db.session import SessionFactory
from app.models.application import Application
from app.models.job import Job
from app.models.resume import Resume
from app.services.ai_generation import generate_cover_letter_with_ai, generate_interview_with_ai, generate_resume_with_ai
from app.services.job_analysis import analyze_job_description as _analyze_job_description
from app.services.job_analysis import calculate_resume_match
from app.services.resume_parser import analyze_resume as _analyze_resume
from app.agents.skill_gap import SkillGapAgent

APPLICATION_STATUSES = {"Saved", "Applied", "Assessment", "Interview", "Selected", "Rejected"}


async def _resume_and_text(resume_id: int, owner_user_id: int) -> tuple[Resume, str]:
    async with SessionFactory() as session:
        resume = await session.scalar(select(Resume).where(Resume.id == resume_id, Resume.owner_id == owner_user_id))
        if resume is None:
            raise ValueError(f"Resume {resume_id} was not found")
        return resume, resume.extracted_text


async def _job_data(job_id: int, owner_user_id: int) -> dict[str, Any]:
    async with SessionFactory() as session:
        job = await session.scalar(select(Job).where(Job.id == job_id, Job.owner_id == owner_user_id))
        if job is None:
            raise ValueError(f"Job {job_id} was not found")
        return {
            "id": job.id,
            "title": job.title,
            "company": job.company,
            "location": job.location,
            "description": job.description,
            "source_url": job.source_url,
            "analysis": dict(job.analysis or {}),
        }


async def _resume_job_profile(resume_id: int, job_id: int, owner_user_id: int) -> tuple[str, dict[str, Any], dict[str, Any]]:
    _, resume_text = await _resume_and_text(resume_id, owner_user_id)
    job = await _job_data(job_id, owner_user_id)
    resume_analysis = _analyze_resume(resume_text)
    job_analysis = _analyze_job_description(
        job["description"], title=job["title"], company=job["company"], location=job["location"]
    )
    return resume_text, resume_analysis, job_analysis


async def search_jobs(query: str, owner_user_id: int, resume_id: int | None = None) -> list[dict[str, Any]]:
    """Rank up to 20 roles already saved in CareerPilot; this tool does not scrape job boards."""
    if not query.strip() and resume_id is None:
        raise ValueError("Provide a search query or a resume_id")
    resume_skills: list[str] = []
    if resume_id is not None:
        _, text = await _resume_and_text(resume_id, owner_user_id)
        resume_skills = _analyze_resume(text)["skills"]
    async with SessionFactory() as session:
        rows = await session.scalars(select(Job).where(Job.owner_id == owner_user_id).order_by(Job.created_at.desc()).limit(500))
        jobs = [
            {"id": job.id, "title": job.title, "company": job.company, "location": job.location, "analysis": job.analysis}
            for job in rows
        ]
    return JobSearchAgent().run(jobs, query, resume_skills)


async def analyze_resume(resume_id: int, owner_user_id: int) -> dict[str, Any]:
    """Extract skills, education, projects, experience, and certifications from a stored resume."""
    _, text = await _resume_and_text(resume_id, owner_user_id)
    return _analyze_resume(text)


async def analyze_job_description(
    description: str | None = None,
    job_id: int | None = None,
    title: str = "Untitled role",
    company: str | None = None,
    location: str | None = None,
    owner_user_id: int | None = None,
) -> dict[str, Any]:
    """Extract job requirements from description text or an existing saved job ID."""
    if (description is None) == (job_id is None):
        raise ValueError("Provide exactly one of description or job_id")
    if job_id is not None:
        if owner_user_id is None:
            raise ValueError("owner_user_id is required when analyzing a saved job")
        job = await _job_data(job_id, owner_user_id)
        description, title, company, location = job["description"], job["title"], job["company"], job["location"]
    assert description is not None
    if len(description.strip()) < 30:
        raise ValueError("Job description must contain at least 30 non-whitespace characters")
    return _analyze_job_description(description, title=title, company=company, location=location)


async def calculate_resume_match_tool(resume_id: int, job_id: int, owner_user_id: int) -> dict[str, Any]:
    """Compare a stored resume with a saved job and return the transparent alignment report."""
    resume_text, resume_analysis, job_analysis = await _resume_job_profile(resume_id, job_id, owner_user_id)
    return {
        "resume_id": resume_id,
        "job_id": job_id,
        **calculate_resume_match(resume_text, resume_analysis, job_analysis),
    }


async def identify_skill_gaps(resume_id: int, job_id: int, owner_user_id: int) -> dict[str, Any]:
    """Find missing required skills and prepare a prioritized learning roadmap."""
    _, resume_analysis, job_analysis = await _resume_job_profile(resume_id, job_id, owner_user_id)
    match = calculate_resume_match("", resume_analysis, job_analysis)
    return SkillGapAgent().run(job_analysis, match)


async def generate_resume(resume_id: int, job_id: int, owner_user_id: int) -> dict[str, Any]:
    """Return a truthful, role-reordered resume draft using only extracted source facts."""
    resume_text, _, job_analysis = await _resume_job_profile(resume_id, job_id, owner_user_id)
    content, provider = await asyncio.to_thread(generate_resume_with_ai, resume_text, job_analysis)
    return {**content, "provider": provider}


async def generate_cover_letter(resume_id: int, job_id: int, owner_user_id: int) -> dict[str, Any]:
    """Draft a personalized cover letter from the saved role and resume evidence."""
    resume_text, _, job_analysis = await _resume_job_profile(resume_id, job_id, owner_user_id)
    content, provider = await asyncio.to_thread(generate_cover_letter_with_ai, resume_text, job_analysis)
    return {**content, "provider": provider}


async def generate_interview_questions_tool(
    resume_id: int, job_id: int, owner_user_id: int, count: int = 8
) -> dict[str, Any]:
    """Generate role-based practice prompts with difficulty and evidence-aware answer guidance."""
    if not 1 <= count <= 20:
        raise ValueError("count must be between 1 and 20")
    resume_text, _, job_analysis = await _resume_job_profile(resume_id, job_id, owner_user_id)
    questions, provider = await asyncio.to_thread(generate_interview_with_ai, resume_text, job_analysis, count)
    return {"provider": provider, "questions": questions}


async def save_job_application(
    job_id: int,
    approval_confirmed: bool,
    owner_user_id: int | None = None,
    status: str = "Saved",
    notes: str = "",
) -> dict[str, Any]:
    """Record a tracker entry after explicit approval; never submits an external application."""
    if not approval_confirmed:
        raise ValueError("Explicit user approval is required to create an application tracker entry")
    if owner_user_id is None:
        raise ValueError("owner_user_id is required to access a saved job")
    if status not in APPLICATION_STATUSES:
        raise ValueError(f"status must be one of: {', '.join(sorted(APPLICATION_STATUSES))}")
    if len(notes) > 4000:
        raise ValueError("notes cannot exceed 4,000 characters")
    async with SessionFactory() as session:
        job = await session.scalar(select(Job).where(Job.id == job_id, Job.owner_id == owner_user_id))
        if job is None:
            raise ValueError(f"Job {job_id} was not found")
        record = Application(
            job_id=job.id,
            status=status,
            applied_date=date.today() if status != "Saved" else None,
            notes=notes.strip(),
        )
        session.add(record)
        await session.commit()
        await session.refresh(record)
        return {
            "application_id": record.id,
            "job_id": record.job_id,
            "job_title": job.title,
            "company": job.company,
            "status": record.status,
            "applied_date": record.applied_date.isoformat() if record.applied_date else None,
            "notes": record.notes,
            "external_submission": False,
        }


async def get_application_status(application_id: int, owner_user_id: int) -> dict[str, Any]:
    """Read the tracker status and notes for a saved application record."""
    async with SessionFactory() as session:
        record = await session.scalar(
            select(Application).join(Job, Application.job_id == Job.id)
            .where(Application.id == application_id, Job.owner_id == owner_user_id)
        )
        if record is None:
            raise ValueError(f"Application {application_id} was not found")
        job = await session.get(Job, record.job_id)
        return {
            "application_id": record.id,
            "job_id": record.job_id,
            "job_title": job.title if job else None,
            "company": job.company if job else None,
            "status": record.status,
            "applied_date": record.applied_date.isoformat() if record.applied_date else None,
            "notes": record.notes,
        }
