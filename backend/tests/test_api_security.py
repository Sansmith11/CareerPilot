"""Authenticated API and cross-account isolation integration checks."""

import asyncio

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.auth import verify_password
from app.config import settings
from app.db.base import Base
from app.db.session import get_db_session
from app.main import app
from app.models.application import Application
from app.models.generated_document import GeneratedDocument, InterviewPreparation
from app.models.job import Job
from app.models.resume import Resume
from app.models.user import User


@pytest.fixture
def isolated_api(monkeypatch):
    async def run():
        engine = create_async_engine(
            "sqlite+aiosqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        factory = async_sessionmaker(engine, expire_on_commit=False)

        async def override_session():
            async with factory() as session:
                yield session

        app.dependency_overrides[get_db_session] = override_session
        monkeypatch.setattr(settings, "jwt_secret_key", SecretStr("test-only-key-with-more-than-32-characters"))
        try:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                yield client, factory
        finally:
            app.dependency_overrides.pop(get_db_session, None)
            await engine.dispose()

    return run


def test_authentication_and_cross_account_resource_isolation(isolated_api):
    async def scenario():
        async for client, factory in isolated_api():
            assert (await client.get("/api/resume")).status_code == 401

            first = await client.post("/api/auth/register", json={"email": "First@Example.com", "password": "a-secure-password-123"})
            second = await client.post("/api/auth/register", json={"email": "second@example.com", "password": "another-secure-password-123"})
            assert first.status_code == 201
            assert first.json()["email"] == "first@example.com"
            assert "password_hash" not in first.json()
            assert second.status_code == 201
            async with factory() as session:
                stored_user = await session.scalar(select(User).where(User.email == "first@example.com"))
                assert stored_user.password_hash != "a-secure-password-123"
                assert verify_password("a-secure-password-123", stored_user.password_hash)
            duplicate = await client.post("/api/auth/register", json={"email": "first@example.com", "password": "a-secure-password-123"})
            assert duplicate.status_code == 409

            login = await client.post("/api/auth/token", data={"username": "first@example.com", "password": "wrong-password"})
            assert login.status_code == 401
            login = await client.post("/api/auth/token", data={"username": "first@example.com", "password": "a-secure-password-123"})
            assert login.status_code == 200
            first_token = login.json()["access_token"]
            login = await client.post("/api/auth/token", data={"username": "second@example.com", "password": "another-secure-password-123"})
            assert login.status_code == 200
            second_token = login.json()["access_token"]

            me = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {first_token}"})
            assert me.status_code == 200 and me.json()["email"] == "first@example.com"
            assert (await client.get("/api/jobs", headers={"Authorization": "Bearer malformed"})).status_code == 401

            async with factory() as session:
                owner = await session.scalar(select(User).where(User.email == "first@example.com"))
                resume = Resume(
                    owner_id=owner.id, filename="source.pdf", content_type="application/pdf", storage_path="unused.pdf",
                    extracted_text="Python developer with five years building services.", analysis={"skills": ["Python"]},
                )
                job = Job(
                    owner_id=owner.id, title="Backend Engineer", company="Example Co", location="Remote",
                    description="Build reliable backend services with Python and PostgreSQL for our product team.", analysis={},
                )
                session.add_all([resume, job])
                await session.flush()
                application = Application(job_id=job.id, status="Saved", notes="Private tracker note")
                document = GeneratedDocument(
                    resume_id=resume.id, job_id=job.id, document_type="resume", filename="private.pdf",
                    content_type="application/pdf", storage_path="private.pdf", provider="deterministic",
                )
                prep = InterviewPreparation(resume_id=resume.id, job_id=job.id, questions=[], provider="deterministic")
                session.add_all([application, document, prep])
                await session.commit()
                resume_id, job_id = resume.id, job.id
                application_id, document_id, prep_id = application.id, document.id, prep.id

            own_headers = {"Authorization": f"Bearer {first_token}"}
            other_headers = {"Authorization": f"Bearer {second_token}"}
            assert (await client.get(f"/api/resume/{resume_id}", headers=own_headers)).status_code == 200
            assert (await client.get(f"/api/jobs/{job_id}", headers=own_headers)).status_code == 200
            assert (await client.get("/api/resume", headers=other_headers)).json() == []
            assert (await client.get("/api/jobs", headers=other_headers)).json() == []
            assert (await client.get(f"/api/resume/{resume_id}", headers=other_headers)).status_code == 404
            assert (await client.get(f"/api/jobs/{job_id}", headers=other_headers)).status_code == 404
            assert (await client.get(f"/api/applications/{application_id}", headers=other_headers)).status_code == 404
            assert (await client.get(f"/api/ai/download/{document_id}", headers=other_headers)).status_code == 404
            assert (await client.get(f"/api/ai/interview-preparation/{prep_id}", headers=other_headers)).status_code == 404
            assert (await client.post("/api/rag/ingest", headers=other_headers, json={"resume_id": resume_id})).status_code == 404
            break

    asyncio.run(scenario())


def test_cors_allows_the_development_frontend(isolated_api):
    async def scenario():
        async for client, _ in isolated_api():
            response = await client.options(
                "/api/auth/me",
                headers={
                    "Origin": "http://localhost:5173",
                    "Access-Control-Request-Method": "GET",
                    "Access-Control-Request-Headers": "authorization",
                },
            )
            assert response.status_code == 200
            assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
            break

    asyncio.run(scenario())
