# CareerPilot Architecture

## Phase 1 boundaries

- `backend/app/main.py` creates the FastAPI app, lifespan, CORS middleware, and route registration.
- `backend/app/config.py` provides cached, typed environment settings.
- `backend/app/api/routes/health.py` exposes process health and database readiness.
- `backend/app/db/base.py` defines the ORM base for future models.
- `backend/app/db/session.py` owns the async engine and yields request-scoped sessions.
- `backend/app/models/resume.py` persists uploaded file metadata, extracted text, and structured analysis.
- `backend/app/services/resume_parser.py` validates and extracts PDF/DOCX content and identifies known skills and labeled sections.
- `backend/app/api/routes/resumes.py` implements upload, list, detail, re-analysis, and delete endpoints.
- `backend/app/services/job_analysis.py` extracts job requirements and computes documented, weighted skill/experience/project text overlap.
- `backend/app/api/routes/jobs.py` saves analyzed job descriptions and persists match reports.
- `backend/app/models/job.py` defines jobs and unique resume/job match records.
- `backend/app/graph/state.py`, `nodes.py`, and `workflow.py` define shared state, agent adapters, retries, conditional routing, and resumable checkpoints.
- `backend/app/agents/` contains the supervisor, resume/JD/matching, saved-job search, and skill-gap agents.
- The FastAPI lifespan initializes LangGraph's PostgreSQL checkpointer; each run uses a thread ID and stores execution history and outputs.
- `backend/app/rag/` chunks resume text, embeds it with a local sentence-transformer, indexes it in persistent Chroma, retrieves by `resume_id`, and generates source-attributed answers when Gemini is configured.
- The retrieval evaluation helper reports hit rate@k, recall@k, and mean reciprocal rank against expected chunk IDs.
- `backend/app/mcp/server.py` is the independent official MCP Python SDK server; `tools.py` validates and executes career operations, and `client.py` discovers tools before invocation.
- LangGraph nodes call resume, job, match, skill-gap, and search tools through MCP; the MCP server owns their database access.
- Application tracking writes only after explicit approval and never submits externally.
- PostgreSQL is the system of record. SQLAlchemy uses asyncpg and verifies stale connections with `pool_pre_ping`.

The service is a modular monolith initially: it keeps deployment simple while providing explicit seams for agent, RAG, MCP, and API modules. The API does not connect to PostgreSQL during import, so docs and process health can start independently; `/api/health/ready` performs a live query.

## Planned integration points

Later work adds permitted external job provider integrations, stronger AI generation, authentication, and broader application APIs. Workflows can be tested without external job providers.
