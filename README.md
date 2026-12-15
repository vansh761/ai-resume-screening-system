# AI Resume Screening System

[![CI](https://github.com/vansh761/ai-resume-screening-system/actions/workflows/ci.yml/badge.svg)](https://github.com/vansh761/ai-resume-screening-system/actions/workflows/ci.yml)

A recruitment backend that parses resumes, extracts structured data, ranks candidates against job postings with a score a recruiter can audit factor by factor, and surfaces patterns across applicants. Built to production-style standards: layered architecture, background processing, migrations, rate limiting and CI.

> **Status:** the backend is complete through Milestone 13 of 16, analytics and exports included. The React frontend is still to come; see the [roadmap](#roadmap).

## What it does today

- **Accounts and roles:** signup and login with bcrypt-hashed passwords and JWTs; recruiter and candidate roles enforced on every route
- **Resume intake:** PDF and DOCX upload with file-signature checks; processing runs in a background worker, and the API reports `pending`, `completed` or `failed`
- **Structured extraction:** skills (matched against a seeded vocabulary of 182 skills), years of experience, and highest education level, all deterministic and explainable
- **Semantic search:** each resume and job gets a 384-dimension embedding; a recruiter pastes a job description and gets the closest resumes through a FAISS index
- **Explainable scoring:** every application gets eight separate factor scores, and the weights and inputs are stored with the score
- **Applicant analysis:** k-means clusters labelled by their members' common skills, near-duplicate resume detection, and "candidates similar to this one"
- **LLM insights (Gemini):** a resume summary, resume improvement suggestions, and interview questions tailored to a resume and job pair; results are cached so each is generated once
- **API hardening:** pagination on every list endpoint, Redis-backed rate limiting, and strict upload and input validation
- **Analytics and exports:** dashboard statistics for recruiters (cached in Redis), an Excel file of ranked applicants, and a PDF scorecard that shows each factor's score, weight and contribution

## How a resume is processed

1. `POST /resumes/upload` validates the file, stores it, creates the resume as `PENDING`, and queues a Celery task
2. A worker extracts text (pdfplumber for PDF, python-docx for DOCX) and cleans it
3. Skills are matched with a spaCy phrase matcher; experience and education come from rules
4. The worker stores a MiniLM embedding and marks the resume `COMPLETED`, or `FAILED` if the file can't be read
5. Only `COMPLETED` resumes can be scored, searched or summarized

## Scoring

| Factor | Weight | Based on |
|---|---|---|
| Skills match | 0.30 | required skills count 70%, preferred 30% |
| Semantic similarity | 0.20 | cosine similarity of resume and job embeddings |
| Experience | 0.15 | years found in the resume vs. the job's minimum |
| Education | 0.10 | highest level found vs. the job's minimum |
| ATS compatibility | 0.10 | heuristic: section headers, contact details, length |
| Resume quality | 0.10 | heuristic: structure and length |
| Certifications | 0.025 | keyword count (placeholder) |
| Projects | 0.025 | keyword count (placeholder) |

Missing data earns nothing: if a job requires 3 years and none could be extracted, that factor scores 0, not 100. The heuristic and placeholder factors carry low weight on purpose.

## Architecture

```mermaid
flowchart LR
  Client["Client (Swagger UI today)"]
  API["FastAPI API"]
  DB[("PostgreSQL")]
  Redis[("Redis")]
  Worker["Celery worker"]
  Files["File storage (local, swappable)"]
  Gemini["Gemini API"]

  Client -->|"REST /api/v1"| API
  API --> DB
  API -->|"rate limits, task queue"| Redis
  API --> Files
  API -->|"summaries, questions"| Gemini
  Redis -->|"tasks"| Worker
  Worker --> DB
  Worker --> Files
```

The backend is layered: `api` (HTTP only) calls `services` (business rules, no framework imports), which use `models` and the `ai` modules. Search builds its FAISS index in memory from stored embeddings on each request, so the index can never drift from the database.

## Tech stack

| Area | Tools |
|---|---|
| API | Python 3.11, FastAPI, Pydantic v2 |
| Data | PostgreSQL 16, SQLAlchemy 2, Alembic |
| Background work | Celery, Redis 7 |
| NLP and ML | spaCy, sentence-transformers (all-MiniLM-L6-v2), FAISS, scikit-learn, pdfplumber, python-docx |
| LLM | Google Gemini (free tier) through the google-genai SDK |
| Tooling | Docker Compose, GitHub Actions, pytest, ruff |

## Getting started

```bash
cp .env.example .env     # then set SECRET_KEY and POSTGRES_PASSWORD
docker compose up -d     # API, worker, Postgres and Redis
docker compose exec backend alembic upgrade head
docker compose exec backend python -m app.db.seed
```

- Use plain `docker compose up -d`. `docker compose up -d backend` starts the API without the worker, and uploads would sit in `pending` forever.
- The API is at `http://localhost:8010`; interactive docs are at `http://localhost:8010/api/v1/docs`.
- The first start is slow: the image installs the CPU build of PyTorch and bakes in the embedding model.
- Set `GEMINI_API_KEY` in `.env` to enable the insights endpoints; without it they return 503. Everything else works without it.

## Tests

```bash
docker compose exec backend pytest -m unit
```

CI runs the unit tests with an 85% coverage floor, the integration tests against real Postgres and Redis, and a real Celery round trip. Integration tests need a throwaway database: one of them drops every table on teardown and refuses to run unless the database name ends in `_test`.

```bash
docker compose exec postgres psql -U postgres -c "CREATE DATABASE resume_screening_test;"
docker compose exec -e POSTGRES_DB=resume_screening_test backend pytest -m integration tests/integration
docker compose exec postgres psql -U postgres -c "DROP DATABASE resume_screening_test;"
```

## API overview

All routes are under `/api/v1` (except `GET /health`) and need a bearer token from signup or login.

| Area | Endpoints | Role |
|---|---|---|
| Auth | `POST /auth/signup`, `POST /auth/login` | public (rate limited) |
| Resumes | `POST /resumes/upload`, `GET /resumes/`, `GET /resumes/{id}` | candidate |
| Jobs | `POST /jobs/`, `GET /jobs/`, `GET /jobs/{id}`, `PATCH /jobs/{id}/status` | recruiter writes; candidates see open jobs |
| Applications | `POST /applications/`, `GET /applications/mine`, `GET /applications/for-job/{job_id}` | candidate applies; recruiter sees ranked applicants |
| Search | `POST /search/resumes` | recruiter |
| Analysis | `GET /analysis/jobs/{job_id}/clusters`, `GET /analysis/duplicates`, `GET /analysis/resumes/{id}/similar` | recruiter |
| Insights | `GET /insights/resumes/{id}/summary`, `GET /insights/resumes/{id}/improvements`, `GET /insights/applications/{id}/interview-questions` | candidate / recruiter |
| Analytics | `GET /analytics/overview`, `GET /analytics/jobs/{job_id}` | recruiter |
| Exports | `GET /exports/jobs/{job_id}/applicants.xlsx`, `GET /exports/applications/{id}/scorecard.pdf` | recruiter |

List endpoints return `{items, total, limit, offset}` (default 20 per page, maximum 100).

## Project layout

backend/
  app/
    api/ HTTP layer: routers, auth and rate-limit dependencies
    services/ business logic, framework-agnostic
    ai/ extraction, embeddings, FAISS, scoring, clustering, LLM client
    models/ SQLAlchemy models
    schemas/ Pydantic request and response models
    workers/ Celery app and tasks
    core/ configuration, logging, security
  alembic/ migrations
  scripts/ manual end-to-end and recovery scripts
  tests/ unit and integration tests
docs/ build log and architecture notes
.github/ CI workflow


## Roadmap

| # | Milestone | Status |
|---|---|---|
| 1-13 | Scaffolding, database, auth, parsing, extraction, search, scoring, clustering, LLM insights, background processing, API hardening, CI, analytics and exports | done |
| 14 | Frontend foundation (React, TypeScript, Tailwind, auth, candidate screens) | planned |
| 15 | Recruiter dashboard (charts, ranking table, comparison, resume preview) | planned |
| 16 | Final documentation (architecture diagrams, screenshots, deployment guide) | planned |

## Documentation

- [docs/MILESTONES.md](docs/MILESTONES.md): the build log, with decisions, measurements, and every bug hit and its root cause
- [docs/architecture/README.md](docs/architecture/README.md): data model and pipeline diagrams
