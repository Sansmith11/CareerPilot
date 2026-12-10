"""Health and readiness endpoints."""

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.db.session import engine

router = APIRouter(tags=["health"])


@router.get("/health", summary="Check API process health")
async def health() -> dict[str, str]:
    """Return success when the API process is accepting requests."""
    return {"status": "ok"}


@router.get("/health/ready", summary="Check API and database readiness")
async def readiness() -> dict[str, str]:
    """Return success only when PostgreSQL can execute a query."""
    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is unavailable",
        ) from exc
    return {"status": "ready", "database": "ok"}
