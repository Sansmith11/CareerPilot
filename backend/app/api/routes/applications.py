"""Authenticated CRUD for a user's saved job application tracker."""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user
from app.db.session import get_db_session
from app.models.application import Application
from app.models.job import Job
from app.models.user import User
from app.schemas.application import ApplicationCreate, ApplicationRead, ApplicationUpdate

router = APIRouter(prefix="/applications", tags=["applications"])


async def _owned_application(application_id: int, user: User, session: AsyncSession) -> Application:
    row = await session.scalar(
        select(Application).join(Job, Application.job_id == Job.id)
        .where(Application.id == application_id, Job.owner_id == user.id)
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Application not found")
    return row


@router.post("", response_model=ApplicationRead, status_code=status.HTTP_201_CREATED)
async def create_application(
    payload: ApplicationCreate,
    session: AsyncSession = Depends(get_db_session),
    user: User = Depends(get_current_user),
) -> Application:
    job = await session.scalar(select(Job).where(Job.id == payload.job_id, Job.owner_id == user.id))
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    applied_date = payload.applied_date
    if payload.status != "Saved" and applied_date is None:
        applied_date = date.today()
    row = Application(job_id=job.id, status=payload.status, applied_date=applied_date, notes=payload.notes.strip())
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return row


@router.get("", response_model=list[ApplicationRead])
async def list_applications(
    session: AsyncSession = Depends(get_db_session), user: User = Depends(get_current_user)
) -> list[Application]:
    rows = await session.scalars(
        select(Application).join(Job, Application.job_id == Job.id)
        .where(Job.owner_id == user.id).order_by(Application.created_at.desc())
    )
    return list(rows)


@router.get("/{application_id}", response_model=ApplicationRead)
async def get_application(
    application_id: int, session: AsyncSession = Depends(get_db_session), user: User = Depends(get_current_user)
) -> Application:
    return await _owned_application(application_id, user, session)


@router.patch("/{application_id}", response_model=ApplicationRead)
async def update_application(
    application_id: int,
    payload: ApplicationUpdate,
    session: AsyncSession = Depends(get_db_session),
    user: User = Depends(get_current_user),
) -> Application:
    row = await _owned_application(application_id, user, session)
    changes = payload.model_dump(exclude_unset=True)
    for key, value in changes.items():
        if key == "notes" and value is not None:
            value = value.strip()
        setattr(row, key, value)
    if "status" in changes and row.status != "Saved" and row.applied_date is None and "applied_date" not in changes:
        row.applied_date = date.today()
    await session.commit()
    await session.refresh(row)
    return row


@router.delete("/{application_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_application(
    application_id: int, session: AsyncSession = Depends(get_db_session), user: User = Depends(get_current_user)
) -> Response:
    row = await _owned_application(application_id, user, session)
    await session.delete(row)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
