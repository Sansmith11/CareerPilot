# CareerPilot
CareerPilot is a career search and application platform. Development is divided into phases so each layer remains runnable as it grows. **Phases 1–12 are implemented:** resume/job analysis, transparent matching, checkpointed LangGraph workflows, resume-grounded retrieval, MCP tools, source-grounded career document generation, authentication, a React client, production deployment, and CI/CD image publishing.

## Architecture

The backend is a modular monolith. FastAPI owns the HTTP boundary; Pydantic Settings loads configuration; SQLAlchemy's async engine manages PostgreSQL connections; API routes are separated from database plumbing. Later phases add authentication, the React client, and production job-provider integrations without moving database credentials or AI keys into the browser.

```text
Browser / API client
        |
   FastAPI app (backend/app/main.py)
        |-- API routes (backend/app/api/routes/)
        |-- settings (backend/app/config.py)
        `-- async SQLAlchemy sessions (backend/app/db/)
                         |
                    PostgreSQL
```

The selected stack follows the requested design: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 async APIs, PostgreSQL via asyncpg, and Alembic migrations. LangGraph, LLM, vector storage, Redis, and frontend dependencies are added in their implementation phases.

## Requirements

- Python 3.11 or 3.12
- PostgreSQL 15+ (or Docker Desktop with Compose)
- Git
- Windows PowerShell, macOS, or Linux shell

## Local setup

From the repository root:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r backend/requirements-dev.txt
Copy-Item .env.example .env
```

Edit `.env` if your PostgreSQL credentials or port differ. Create a local PostgreSQL database named `careerpilot`, apply its schema migration, then start the API:

```powershell
alembic -c backend/alembic.ini upgrade head
python -m uvicorn app.main:app --reload --app-dir backend
```

On macOS/Linux, activate with `source .venv/bin/activate`; copy `.env.example` to `.env` with `cp .env.example .env`.

### Start API and PostgreSQL with Docker

```sh
docker compose up --build
```

Compose starts PostgreSQL, waits for its health check, applies migrations, then starts the API. The API is available at `http://localhost:8000`; interactive OpenAPI docs are at `http://localhost:8000/docs`.

## Resume upload (Phase 2)

Upload a text-based PDF or DOCX (up to 10 MB) using `POST /api/resume/upload` as multipart form field `file`. The response includes a resume ID and extracted skills, education, experience, projects, certifications, and word count. Read full extracted text from `GET /api/resume/{id}`, list metadata from `GET /api/resume`, re-run analysis with `POST /api/analysis/resume?resume_id={id}`, and delete with `DELETE /api/resume/{id}`. Original files are stored under `UPLOAD_DIR` (default `uploads/`); extracted content and analysis are in PostgreSQL. Scanned image-only PDFs require OCR, which is not included. Extraction uses a curated skills vocabulary and section headings, so it may miss unusual formatting or terminology.

Run parser tests with `python -m pytest backend/tests`.

## Job description analysis and matching (Phase 3)

Submit JSON to `POST /api/analysis/job-description` with `description` and optional `title`, `company`, `location`, and `source_url`. It saves the role and returns its ID, required/preferred skill extraction, experience and education signals, responsibilities, and keywords. List roles with `GET /api/jobs` or read one with `GET /api/jobs/{id}`. Compare a saved resume and role via `POST /api/analysis/match` with `{"resume_id": 1, "job_id": 1}`. The persisted report includes matching/missing skills and a score breakdown.

The alignment score is 60% detected required-skill coverage, 25% required-skill mentions in the resume's experience section, and 15% mentions in its projects section. It is a text-overlap estimate, not an employer ATS score or hiring probability. The response includes this method and its limitations. When a job description lacks a clear requirements heading, detected non-preferred skills are treated as inferred requirements and marked as such.

## Agent workflow (Phase 4)

Run `POST /api/agents/run` with a short request and relevant saved IDs. For a resume/job match, send `{"request":"Match my resume to this job","resume_id":1,"job_id":1}`. The supervisor plans only the needed nodes; the graph runs resume analysis, job analysis, and matching, then returns ordered execution history. A skill gap request uses both IDs and adds a learning roadmap. `GET /api/agents/status/{thread_id}` returns checkpointed status and results.

Set `require_plan_approval` to `true` to pause after the supervisor proposes a plan. Resume the same run with its `thread_id` and `resume_approved: true` or `false`; checkpoints are stored in PostgreSQL using LangGraph's Postgres saver. Agent operations retry transient errors twice and record attempts; missing records fail without retry. Job search currently ranks roles already saved in CareerPilot; it does not fetch external postings.

## Resume RAG (Phase 5)

Index an uploaded resume with `POST /api/rag/ingest` and `{"resume_id":1}`. CareerPilot splits the extracted text into overlapping chunks, embeds them locally with the configured Hugging Face sentence-transformer, and saves vectors in persistent Chroma storage. Ask a question using `POST /api/rag/query` with `resume_id`, `question`, and optional `top_k` (1–10). Results include source chunk IDs, excerpts, and relevance scores; retrieval always filters to the requested resume. Set `GOOGLE_API_KEY` to enable grounded Gemini responses. Without a key, the endpoint returns the retrieved evidence without generating claims. Deleting a resume also deletes its vector chunks.

Evaluate retrieval with `POST /api/rag/evaluate`; supply question samples and expected source IDs from known relevant chunks. The response includes hit rate@k, mean recall@k, and mean reciprocal rank. The first use downloads the embedding model to the local Hugging Face cache; configure `EMBEDDING_DEVICE` to `cuda` when a compatible GPU is available. Chroma files live under `VECTOR_STORE_DIR`.

## MCP tools (Phase 6)

The standalone MCP server is `backend/app/mcp/server.py`. Run it locally over stdio with `python -m app.mcp.server`, or use Streamable HTTP with `python -m app.mcp.server --transport streamable-http --host 127.0.0.1 --port 8001`. Docker Compose runs it as an internal `mcp` service. Set `MCP_SERVER_URL` to connect the API's MCP client over HTTP; leave it blank to let the API spawn an isolated stdio server process for each tool call.

The server exposes `search_jobs`, `analyze_resume`, `analyze_job_description`, `calculate_resume_match`, `identify_skill_gaps`, `generate_resume`, `generate_cover_letter`, `generate_interview_questions`, `save_job_application`, and `get_application_status`. LangGraph discovers and invokes the tools through `backend/app/mcp/client.py`. Application tracking requires `approval_confirmed: true` and only writes a tracker entry; it never submits an application externally. Run `alembic -c backend/alembic.ini upgrade head` to add the applications table.

Tools that access a saved user's resume or jobs now require an `owner_user_id`; the authenticated API agent workflow supplies the signed-in account ID. Keep the Streamable HTTP MCP service on its private Compose network.

Run the focused checks with `python -m pytest backend/tests`.

## Career document generation (Phase 7)

Generate a tailored resume with `POST /api/ai/generate-resume` or a cover letter with `POST /api/ai/generate-cover-letter`; both accept `{"resume_id":1,"job_id":1,"format":"pdf"}` (`docx` is also supported). The response provides a `document_id`, provider, source policy, and download URL such as `GET /api/ai/download/1`. Generated files are stored under `GENERATED_DOCUMENT_DIR` and mounted persistently in Compose.

Create interview practice with `POST /api/ai/interview-preparation` and `{"resume_id":1,"job_id":1,"count":8}`. The response includes question difficulty, answer guidance, relevant resume evidence, and a factual sample-answer scaffold; retrieve a saved set later with `GET /api/ai/interview-preparation/{id}`. When `GOOGLE_API_KEY` is configured, Gemini (`CAREER_GENERATION_MODEL`) can draft the resume summary and interview questions using structured output. Unsupported resume summary terms or metrics are rejected in favor of the deterministic version. Cover letter claims remain based on extracted resume evidence. Without a key or if generation fails validation, the API still returns a deterministic draft. Review all generated content before use.

Apply schema changes with `alembic -c backend/alembic.ini upgrade head`; Phase 7 adds `generated_documents` and `interview_preparations`.

## Authentication and REST APIs (Phase 8)

Apply migrations through revision `0006_users_and_ownership`. Register with `POST /api/auth/register` and `{"email":"you@example.com","password":"at-least-12-characters"}`. Login with `POST /api/auth/token` using form fields `username` (your email) and `password`; send the returned bearer token as `Authorization: Bearer <access_token>`. `GET /api/auth/me` returns the authenticated account. Configure a unique `JWT_SECRET_KEY` of at least 32 characters before login; Compose requires this value.

Resume, job, RAG, generation, interview-preparation, agent-workflow, and application-tracker routes require authentication and scope records to the signed-in owner. Jobs support list/read/create/update/delete. Applications support create/list/read/update/delete at `/api/applications`. Health endpoints remain public. Existing pre-Phase-8 resumes and jobs have no known owner; their ownership columns remain empty, so authenticated APIs keep them private until an administrator assigns them or they are uploaded again. API passwords are stored as Argon2 hashes and access tokens expire according to `ACCESS_TOKEN_EXPIRE_MINUTES`.

## React web app (Phase 9)

The React + TypeScript client is in `frontend/`. Start PostgreSQL and the API, then run `npm install` and `npm run dev` from that directory. Copy `.env.example` to `.env` if the API is not at `http://localhost:8000/api`; set `VITE_API_BASE_URL` to its base URL. Open `http://localhost:5173`, create an account, and use the workspace to upload resumes, save and compare jobs, track applications, download resume/cover-letter PDFs, prepare interview questions, and run a career check-in. Run `npm run build` to create the production assets in `frontend/dist/`.

## Automated testing and security (Phase 10)

Run backend tests with coverage using `python -m pytest --cov=app --cov-report=term-missing` from the repository root. The security checks are `ruff check backend/app backend/tests`, `bandit -r backend/app --severity-level medium --confidence-level medium`, and `pip-audit -r backend/requirements.txt`. From `frontend/`, run `npm audit --audit-level=high` and `npm run build`. The GitHub Actions workflow runs these checks on pushes and pull requests. API security tests use an isolated in-memory SQLite database and verify bearer authentication, password login, CORS, and cross-account access controls.

## Production deployment and monitoring (Phase 11)

The production stack is separate from the local development Compose file. It serves the compiled React app and API through NGINX, with Caddy handling public HTTP-to-HTTPS ingress and automatic certificate renewal. Only Caddy publishes public ports; PostgreSQL and MCP stay private, Prometheus stays on loopback, and persistent named volumes hold application data. Request metrics use route templates (rather than per-user IDs) to keep label cardinality bounded. Production API docs are disabled; JSON logs include request IDs and timing. Container image tags are pinned to specific releases and should be deliberately reviewed and updated.

1. Copy `.env.production.example` to `.env.production` and set unique secrets. Generate them with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Set `POSTGRES_PASSWORD` and the password portion of `DATABASE_URL` to the same URL-safe value; set `SITE_DOMAIN` to your public DNS name and `CORS_ORIGINS` to `https://` plus that name.
2. Point the DNS A/AAAA records for `SITE_DOMAIN` at the deployment host and allow inbound TCP ports 80 and 443 (plus UDP 443 for HTTP/3) through the host firewall. Caddy obtains and renews HTTPS certificates automatically. Prometheus is bound to loopback port 9090 for local operator access or SSH tunneling. Do not put another public proxy in front unless it forwards requests and TLS settings correctly.
3. Start the stack from the repository root:

   ```sh
   docker compose --env-file .env.production -f docker-compose.prod.yml up -d --build
   ```

   The API container applies Alembic migrations before serving traffic. Check the site at `https://<SITE_DOMAIN>/healthz`, API readiness at `https://<SITE_DOMAIN>/api/health/ready`, and Prometheus at `http://127.0.0.1:9090`.
4. Inspect service state and logs with `docker compose --env-file .env.production -f docker-compose.prod.yml ps` and `docker compose --env-file .env.production -f docker-compose.prod.yml logs -f api`.

PostgreSQL data, uploaded resumes, generated documents, vectors, Prometheus data, and Caddy certificates persist in named volumes. Create a timestamped database and files backup with `python scripts/backup_production.py`; copy the resulting `backups/` directory to encrypted storage outside the host. Periodically validate a backup in an isolated Compose project with `python scripts/restore_check.py backups/<timestamp>`. The restore check creates separate volumes and does not touch the live deployment. After inspecting the restored data, remove only the isolated check project using the cleanup command printed by the script. Keep TLS ingress and host firewall rules limited to required ports.

## CI/CD release pipeline (Phase 12)

GitHub Actions runs backend tests/security checks, production Compose validation, and the locked frontend audit/build on pushes and pull requests. After all checks pass, pushes to the repository's default branch and version tags such as `v1.2.3` build and publish multi-platform API and web images to GHCR. The image names are `ghcr.io/<owner>/<repository>-api` and `ghcr.io/<owner>/<repository>-web`; each workflow run publishes a `sha-<commit>` tag, default-branch builds publish `latest`, and version tags publish the matching release tag. Publishing uses the repository's `GITHUB_TOKEN`; enable Actions and package write permissions for the workflow. The workflow does not deploy to a server.

For a server using private GHCR packages, authenticate Docker with a read-only package token, set `CAREERPILOT_API_IMAGE` and `CAREERPILOT_WEB_IMAGE` in `.env.production` to a specific `sha-...` or version tag, then run `docker compose --env-file .env.production -f docker-compose.prod.yml pull api web` followed by `docker compose --env-file .env.production -f docker-compose.prod.yml up -d --no-build`. Keep deployment manual until the hosting provider, approval rules, and production credentials are configured.

## VPS deployment workflow (Phase 13)

`.github/workflows/deploy.yml` adds an explicit manual GitHub Actions deployment. It accepts a published release version or `sha-<commit>` image tag, verifies SSH host keys, syncs the production Compose/Caddy/Prometheus configuration, backs up the database and application files on the host, pulls both images, restarts the stack, and checks the HTTPS readiness endpoint. It does not run on ordinary pushes.

To enable it, prepare a VPS with Docker Compose, Python 3, `curl`, an existing CareerPilot deployment directory such as `/opt/careerpilot`, `.env.production`, and GHCR read access. Configure these repository secrets: `DEPLOY_HOST`, `DEPLOY_USER`, `DEPLOY_PATH` (under `/opt` or `/srv`, with no spaces), `DEPLOY_SSH_KEY` (a dedicated deploy key), and `DEPLOY_KNOWN_HOSTS` (the verified host key line). In GitHub, set required reviewers on the `production` environment so a human approves each run. Trigger **Actions → Deploy CareerPilot → Run workflow** with the exact tag to deploy (for example `1.2.3`, without the leading `v`, or `sha-<commit>`). The workflow retains the backup in the host's `backups/` directory; replicate backups off-host separately.

## Render deployment (Phase 14)

The root `render.yaml` Blueprint defines the Render PostgreSQL database, an internal API service, a public NGINX frontend, the private database network policy, generated JWT secret, and a persistent disk for uploaded resumes, generated files, Chroma vectors, and the embedding cache. The frontend proxies `/api` to the private API over Render's private network. The API runs the MCP server over its existing stdio transport, so a separate public service is not needed.

To publish, open the Render Dashboard, create a **New Blueprint Instance**, connect `Sansmith11/CareerPilot`, and select the `main` branch. Review the service plans and disk charges before applying the Blueprint; this setup uses paid compute and persistent storage. Once the services finish deploying, open the `careerpilot-web` service URL and check `/api/health/ready`. Set `GOOGLE_API_KEY` in the API service's Render environment if you want Gemini-powered generation; core matching and deterministic document generation still work without it. Render's paid persistent disks are service-local and constrain scaling/zero-downtime behavior, so back up user files and database data independently.

## Verify the API

With the API running, open `http://localhost:8000/api/health` and expect `{"status":"ok"}`. Open `http://localhost:8000/api/health/ready` and expect `{"status":"ready","database":"ok"}` when PostgreSQL is reachable. The readiness endpoint returns HTTP 503 when the database is unavailable. OpenAPI JSON is served at `/openapi.json`.

Configuration is read from process environment variables and `.env`. The local database URL defaults to `localhost`; Compose supplies the internal `db` hostname. Never commit `.env` or use the Compose development password in a shared environment.

## Progress

- [x] Phase 1: project foundation, FastAPI, settings, PostgreSQL connectivity, local run configuration
- [x] Phase 2: resume upload, PDF/DOCX extraction, structured resume analysis
- [x] Phase 3: job description analysis and transparent matching
- [x] Phase 4: specialized agents and LangGraph workflow
- [x] Phase 5: resume RAG
- [x] Phase 6: MCP server and client
- [x] Phase 7: generation and interview preparation
- [x] Phase 8: authentication and complete REST APIs
- [x] Phase 9: React frontend
- [x] Phase 10: automated testing and security checks
- [x] Phase 11: deployment and monitoring
- [x] Phase 12: CI/CD release pipeline
- [x] Phase 13: VPS deployment workflow
- [x] Phase 14: Render deployment blueprint

See [docs/setup_guide.md](docs/setup_guide.md) for troubleshooting and [docs/architecture.md](docs/architecture.md) for module boundaries.
