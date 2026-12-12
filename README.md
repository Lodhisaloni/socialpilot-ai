# SocialPilot AI

AI-assisted social media content creation, approval, scheduling and publishing workflow. This repository includes a React + TypeScript frontend, FastAPI backend, PostgreSQL database, Redis/Celery background worker, OpenAI integration, and a clearly labelled mock publishing provider.

> **Publishing mode:** The included provider is a mock provider. It records a successful simulated publication with a `MOCK-...` provider ID; it does not post to Facebook or Instagram. Real Meta Graph API integration requires a Meta developer app, business permissions, OAuth token handling, platform review and media publishing implementation.

## Features

- Email/password registration and JWT authentication.
- AI caption, hashtag and CTA generation. Uses OpenAI when `OPENAI_API_KEY` is configured; otherwise uses a clearly identified local demo generator.
- Prompt constraints plus a lightweight unsupported-claim phrase validator. This is a review aid, not a guarantee of factual correctness.
- Editable drafts; changes reset approval.
- Explicit approve/reject actions and approval event history.
- Approval gate enforced by the API before immediate or scheduled publishing.
- Celery + Redis worker, scheduled-post dispatcher, retries and stable idempotency keys.
- Dashboard counters and post/job status history.
- Docker Compose environment with PostgreSQL, Redis, API, worker and frontend.
- Pytest checks for health and approval gate.

## Run with Docker

1. Install Docker Desktop / Docker Engine and Docker Compose.
2. Copy `.env.example` to `.env`.
3. Set a strong `POSTGRES_PASSWORD` and `SECRET_KEY`. Add an OpenAI API key for live AI generation.
4. Start the stack:

   ```bash
   docker compose up --build
   ```

5. Open the frontend at <http://localhost:3000>.
6. Register an account from the sign-in screen. The suggested demo account is not pre-created; register it first.
7. API docs are at <http://localhost:8000/docs>.

The first frontend build bakes `VITE_API_URL` into the static bundle. If deploying, set it to the public backend URL before building the frontend. Set `CORS_ORIGINS` to the exact deployed frontend origin(s), comma-separated, before production use.

## Run locally without Docker

### Backend

```bash
cd backend
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

The backend defaults to SQLite for local development. For background jobs and scheduling, run Redis and a worker in another terminal:

```bash
celery -A app.worker.celery worker -B --loglevel=INFO
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173>. Set `VITE_API_URL=http://localhost:8000` if needed.

## Environment variables

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | SQLAlchemy database connection string |
| `REDIS_URL` | Redis broker/backend for Celery |
| `SECRET_KEY` | JWT signing secret; use a long random value |
| `OPENAI_API_KEY` | Optional OpenAI API key; empty selects local demo generator |
| `AI_MODEL` | OpenAI model name (default `gpt-4o-mini`) |
| `MOCK_PUBLISH` | Reserved provider-mode flag; current implementation is mock-only |
| `CORS_ORIGINS` | Comma-separated allowed frontend origins for the API |
| `VITE_API_URL` | Public API base URL compiled into frontend |

## Main API routes

- `POST /api/auth/register`, `POST /api/auth/login`
- `POST /api/posts/generate`, `GET /api/posts`
- `PATCH /api/posts/{id}`
- `POST /api/posts/{id}/approve`, `/reject`, `/publish`, `/schedule`
- `GET /api/posts/{id}/history`
- `GET /api/dashboard`
- `GET /api/health`

Interactive API documentation: `/docs`.

## Status lifecycle

`Draft -> Approved -> Queued -> Processing -> Published`

Scheduled posts use `Scheduled` until the Celery beat dispatcher finds them due. Rejected posts use `Rejected`. Failures use `Failed` and retain an error message and retry count. A changed draft must be approved again.

## Reliability notes / production hardening

- Publishing is approval-gated server-side; UI controls are not the security boundary.
- Stable per-post idempotency keys and a published-state check prevent ordinary duplicate dispatches. For a real provider, pass the same key to the provider when supported and persist provider responses transactionally.
- Celery retries exceptions up to three times. Operational retry policies, dead-letter handling, alerting and rate limits should be added for production.
- For production, add Alembic migrations, HTTPS, refresh-token/session revocation, rate limiting, structured logs, secret management, CORS allowlisting, account/team roles, Meta OAuth token encryption, and provider-specific media validation.
- The current claim checker is intentionally conservative and phrase-based. Human review remains mandatory.

## Tests

```bash
cd backend
pytest -q
```

## Deployment and submission checklist

1. Push this repository to GitHub.
2. Deploy PostgreSQL and Redis, then deploy the backend API and Celery worker/beat.
3. Deploy the frontend with `VITE_API_URL` set to the public backend URL.
4. Configure backend CORS for the exact frontend origin and set production secrets.
5. Register a demo user and verify generation, edit, approval, schedule, worker publication and dashboard counters.
6. Record a short demo showing the complete workflow and visibly labelled mock provider.

A live public URL and demo login are environment-specific and are not included in this source bundle; they must be created after deploying to hosting accounts you control.
