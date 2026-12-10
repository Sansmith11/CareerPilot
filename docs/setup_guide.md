# Setup and Troubleshooting

## Local Python setup

1. Install Python 3.11 or 3.12 and PostgreSQL 15+.
2. Create and activate a virtual environment from the repository root.
3. Install `backend/requirements-dev.txt` and copy `.env.example` to `.env`.
4. Generate a unique signing secret with `python -c "import secrets; print(secrets.token_urlsafe(48))"` and set it as `JWT_SECRET_KEY` in `.env`.
5. Create a PostgreSQL database and set `DATABASE_URL` to a `postgresql+asyncpg://` URL.
6. Apply `alembic -c backend/alembic.ini upgrade head`.
7. Run `python -m uvicorn app.main:app --reload --app-dir backend`.

The API listens on port 8000. Visit `/docs`, `/api/health`, and `/api/health/ready` to inspect it.

Except for health checks, sign-up, and login, API routes require a bearer access token. Create an account at `/api/auth/register`, obtain a token from `/api/auth/token` using form fields `username` (email) and `password`, then authorize requests with `Authorization: Bearer <token>`. Run migration `0006_users_and_ownership` before creating accounts or using protected data routes.

To run the web interface, open a second terminal, change to `frontend/`, run `npm install` and `npm run dev`, then visit `http://localhost:5173`. Set `VITE_API_BASE_URL` in `frontend/.env` when the API is hosted somewhere else.

For the full verification suite, install `backend/requirements-dev.txt`, then run `python -m pytest --cov=app --cov-report=term-missing`, `ruff check backend/app backend/tests`, `bandit -r backend/app --severity-level medium --confidence-level medium`, and `pip-audit -r backend/requirements.txt`. In `frontend/`, run `npm audit --audit-level=high` and `npm run build`. GitHub Actions runs the same checks for changes pushed to the repository.

Resume uploads accept PDF and DOCX files up to 10 MB. Set `UPLOAD_DIR` to change where original files are stored. Scanned PDFs need OCR, which is not part of this phase.

For job analysis, send a description to `POST /api/analysis/job-description`, then pass the returned `job_id` with a saved `resume_id` to `POST /api/analysis/match`. Match scores are heuristic text-overlap reports, not ATS scores.

Agent workflows use PostgreSQL for durable LangGraph checkpoints. Install the updated requirements and run migrations before starting the API. Start with `POST /api/agents/run`; read checkpointed state with `GET /api/agents/status/{thread_id}`. To test a plan interrupt, set `require_plan_approval` and resume with the returned thread ID plus `resume_approved`.

RAG dependencies include Chroma and Sentence Transformers. The embedding model is downloaded lazily the first time a resume is indexed; the vector store is persisted under `VECTOR_STORE_DIR` (Compose mounts `./vector_store`). Indexing and query endpoints run embedding and vector operations outside the async event loop. Gemini answer generation is optional; set `GOOGLE_API_KEY` in `.env` for grounded generated answers. Retrieval and cited evidence work without it.

The MCP server is a separate process. The API client defaults to launching it over stdio, so local development needs no second terminal. To connect another MCP host, run `python -m app.mcp.server` for stdio or use the Streamable HTTP command in the README. `MCP_SERVER_URL` switches the API client to that HTTP endpoint. Docker Compose connects the API to the private MCP service at `http://mcp:8001/mcp`.

## Docker setup

Run `docker compose up --build` from the repository root. Stop it with Ctrl+C; use `docker compose down` to stop containers. The named `postgres_data` volume keeps the local database between runs. `docker compose down -v` removes that volume and its data.

For production, follow the Phase 11 instructions in the README. It uses `docker-compose.prod.yml`, `.env.production`, Caddy-managed HTTPS in front of the NGINX frontend, persistent volumes, service health checks, and Prometheus. DNS must point to the host and ports 80/443 must be reachable for automatic certificates. Prometheus stays bound to loopback. The backup and isolated restore-check scripts are documented there; back up before deploying schema changes.

## Common issues

- **Database connection refused:** confirm PostgreSQL is running, the database exists, and the host/port/user/password in `DATABASE_URL` are correct. In Compose, the API connects to host `db`, not `localhost`.
- **Readiness returns 503:** inspect the API traceback and PostgreSQL logs (`docker compose logs db`). Process health at `/api/health` does not require the database.
- **PowerShell blocks activation:** run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` in that terminal, then activate the venv again.
- **Port already in use:** stop the other process or change the host-side port mapping in `docker-compose.yml`.

Do not use development credentials or the example JWT secret outside a local machine.
