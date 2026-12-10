"""FastAPI application entry point."""

import logging
import time
from uuid import uuid4
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import Counter, Histogram, make_asgi_app

from app.api.routes.health import router as health_router
from app.api.routes.jobs import router as jobs_router
from app.api.routes.rag import router as rag_router
from app.api.routes.resumes import router as resume_router
from app.api.routes.agents import router as agents_router
from app.api.routes.ai import router as ai_router
from app.api.routes.auth import router as auth_router
from app.api.routes.applications import router as applications_router
from app.config import settings
from app.db.session import engine
from app.logging_setup import configure_logging

configure_logging(settings.log_level, settings.environment == "production")
logger = logging.getLogger(__name__)

HTTP_REQUESTS = Counter(
    "careerpilot_http_requests_total", "HTTP requests handled", ["method", "route", "status"]
)
HTTP_DURATION = Histogram(
    "careerpilot_http_request_duration_seconds",
    "HTTP request duration in seconds",
    ["method", "route"],
)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Initialize and release shared backend resources."""
    logger.info("Starting %s in %s mode", settings.app_name, settings.environment)
    from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

    checkpoint_url = settings.database_url.replace("postgresql+asyncpg://", "postgresql://", 1)
    async with AsyncPostgresSaver.from_conn_string(checkpoint_url) as checkpointer:
        await checkpointer.setup()
        from app.graph.workflow import build_workflow

        app.state.agent_graph = build_workflow(checkpointer)
        logger.info("Persistent LangGraph checkpoint store is ready")
        try:
            yield
        finally:
            await engine.dispose()
            logger.info("Database engine disposed")


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="CareerPilot career search and application API",
    lifespan=lifespan,
    docs_url=None if settings.environment == "production" else "/docs",
    redoc_url=None if settings.environment == "production" else "/redoc",
    openapi_url=None if settings.environment == "production" else "/openapi.json",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)
app.include_router(health_router, prefix=settings.api_v1_prefix)
app.include_router(resume_router, prefix=settings.api_v1_prefix)
app.include_router(jobs_router, prefix=settings.api_v1_prefix)
app.include_router(agents_router, prefix=settings.api_v1_prefix)
app.include_router(rag_router, prefix=settings.api_v1_prefix)
app.include_router(ai_router, prefix=settings.api_v1_prefix)
app.include_router(auth_router, prefix=settings.api_v1_prefix)
app.include_router(applications_router, prefix=settings.api_v1_prefix)
app.mount("/metrics", make_asgi_app())


@app.middleware("http")
async def observe_requests(request: Request, call_next):
    """Record low-cardinality metrics and a request ID for each HTTP request."""
    started = time.perf_counter()
    request_id = str(uuid4())
    response = None
    try:
        response = await call_next(request)
        return response
    finally:
        route = getattr(request.scope.get("route"), "path", "unmatched")
        status_code = response.status_code if response is not None else 500
        duration = time.perf_counter() - started
        HTTP_REQUESTS.labels(request.method, route, str(status_code)).inc()
        HTTP_DURATION.labels(request.method, route).observe(duration)
        if response is not None:
            response.headers["X-Request-ID"] = request_id
        if route != "/metrics":
            logger.info(
                "http_request",
                extra={"request_id": request_id, "method": request.method,
                       "route": route, "status_code": status_code,
                       "duration_seconds": round(duration, 6)},
            )


@app.get("/", include_in_schema=False)
async def root() -> dict[str, str | None]:
    """Provide a small discoverability response for the API root."""
    return {
        "name": settings.app_name,
        "docs": None if settings.environment == "production" else "/docs",
        "health": "/api/health",
    }
