# Project Milestones Log

The build diary: what was built, why, and every real bug hit along the way.

---

## Milestone 1 — Architecture & Project Scaffolding
FastAPI app factory, typed Pydantic config, structured JSON logging, multi-stage
Dockerfile, docker-compose with Postgres+Redis. Key bugs: config `.env` path
resolution depended on invocation directory (fixed by anchoring to `__file__`);
Docker port collisions with other running containers (fixed via configurable
host ports); a stale local file caused a "fix" to silently not apply (lesson:
verify a fix landed on disk before assuming a retry will behave differently).

## Milestone 2 — Database Design
6 models + 2 association tables (User, Job, Resume, Application, Score, Skill).
UUID primary keys, Single Table Inheritance for User roles, Application/Score
as first-class entities (not bare join tables), normalized Skill table instead
of JSON arrays. Built a portable `GUID` type and `JSON().with_variant(JSONB())`
so unit tests run against fast SQLite while production uses real Postgres
types. Key bugs: Windows/WSL2 port mismatch running Alembic outside Docker
(fixed by always running Alembic inside the container); bind-mount permission
denial writing migration files (`chmod -R a+rwX`); Alembic's autogenerate
doesn't emit import statements for custom types (fixed permanently via the
`script.py.mako` template).

## Milestone 3 — Authentication & RBAC
bcrypt password hashing, stateless JWT tokens, `get_current_user` +
`require_role()` dependency-based RBAC, framework-agnostic service layer.
Never reveals whether "email not found" vs "wrong password" (user enumeration
defense). Key bug: FastAPI's `TestClient` dispatches requests to a worker
thread; SQLAlchemy's default SQLite pooling hands out a different connection
per thread, so the connection that created tables and the connection the
endpoint queried were different, isolated in-memory databases. Fixed with
`poolclass=StaticPool`.

## Milestone 4 — Resume Upload & Parsing Pipeline
`StorageBackend` ABC + local implementation (S3-swappable later),
`pdfplumber`/`python-docx` extraction, text cleaning. Parsing failures degrade
gracefully (resume still saved, `parsed_text=None`) rather than failing the
upload. Key bugs: a lost Alembic migration file after a `git reset --hard`
recovery (root cause: revision file never committed) — restored via a
hand-written no-op placeholder migration matching the DB's recorded revision;
GitHub blocking PAT pushes to `.github/workflows/` without the `workflow`
scope (resolved by removing the unused placeholder rather than widening token
permissions).

## Milestone 5 — NER, Skill & Experience Extraction
182 curated skills (sourced from Microsoft's open-source
`SkillsExtractorCognitiveSearch` dataset, properly attributed), spaCy
`PhraseMatcher` gazetteer matching (blank pipeline — no full model download
needed for phrase matching), regex-based experience extraction, keyword-based
education level extraction. Idempotent seed script kept separate from
migrations. Key bug: Postgres auto-creates enum types as a side effect of
`CREATE TABLE` but NOT `ALTER TABLE ADD COLUMN` — Alembic's autogenerate
emitted `add_column` for a new enum without the corresponding `CREATE TYPE`,
producing `UndefinedObject: type "education_level" does not exist`. Fixed by
explicitly calling `sa.Enum(...).create(op.get_bind(), checkfirst=True)`
before the column is added, and added a permanent reminder to the migration
template.

---

## Milestone 6 — Embeddings & FAISS Semantic Search

**Goal:** Compare resumes and job descriptions by semantic meaning, not
just keyword overlap — recruiters submit a job description and get back
the most relevant resumes ranked by similarity.

**What we built:**
- `app/ai/embeddings.py` — `all-MiniLM-L6-v2` sentence embeddings, cached model instance
- `app/ai/faiss_index.py` — `IndexFlatIP` similarity search over resume vectors
- `app/services/search_service.py` — orchestrates embedding + index + ranking
- `app/api/v1/endpoints/search.py` — `POST /search/resumes`, recruiter-only
- `Resume.embedding` column (portable JSON, same pattern as `Score.explanation`)
- Wired into `resume_service.upload_resume` — embedding computed once at upload time
- Dockerfile pre-caches the model at build time (no runtime/test-time download)
- Tests: embedding quality (similar text scores higher than dissimilar text,
  against the real model — not mocked), FAISS index math in isolation
  (synthetic vectors), and a full end-to-end search test (upload two very
  different resumes, confirm the relevant one ranks first)

**Key decisions:**
- **`all-MiniLM-L6-v2` over larger models** — 384 dimensions, ~5x faster
  inference, modest quality trade-off that's acceptable for broad thematic
  resume-to-job matching (vs. nuanced literary similarity).
- **FAISS index rebuilt in-memory per search, not persisted/incremental** —
  index construction is near-instant even at thousands of vectors, and
  rebuilding from the DB's current state makes index/database drift
  structurally impossible. The genuinely expensive part (model inference)
  already happened once at upload time; this only does cheap vector math.
  Explicitly stated limitation: this would need to change (persisted,
  incrementally-updated index) at a much larger scale.
- **`IndexFlatIP` (inner product), not `IndexFlatL2`** — embeddings are
  L2-normalized at generation time, so inner product IS cosine similarity;
  avoids a separate normalization step at search time.
- **Embeddings stored as portable JSON, not pgvector** — avoids requiring
  the pgvector Postgres extension for a portfolio project; FAISS (in-memory)
  handles the actual similarity math, so Postgres only needs to durably store
  the raw vector.
- **Search scoped across ALL candidates, unlike resume upload/fetch** —
  a deliberate, stated exception to the "scope to owner" pattern from
  Milestone 4: a recruiter searching for candidates needs visibility across
  the whole pool; that's the point of the feature, not an access-control gap.
- **Model pre-cached in the Docker image at build time** — without this, the
  first API call or test run after a fresh deploy silently triggers an ~80MB
  network download, adding unpredictable latency and a hidden network
  dependency to CI.
- **Decoupled from `Job` CRUD (which doesn't exist yet)** — accepts raw job
  description text rather than requiring a `Job` row, so the feature is fully
  usable now and will plug into real job postings in Milestone 7 with no
  changes to the search logic itself.

**Bugs hit & root causes:** *(pending your test run against the real environment)*

**Status:** Pending your `docker compose build` + migration + `pytest -m unit` run.

---

## Milestone 7 — Job CRUD & Explainable Scoring Engine

**Goal:** Recruiters post jobs, candidates apply with a resume, and every application gets a score a recruiter can audit factor by factor.

**What we built:**
- `Job` gained `min_education_level` and `embedding`; endpoints to create, list, fetch and open/close jobs (recruiters see their own jobs; candidates see only OPEN ones)
- `POST /applications/` creates an application and scores it immediately; `GET /applications/for-job/{id}` returns applicants ranked best-fit first
- `app/ai/scoring.py`: eight factors combined with fixed, published weights (skills 0.30, semantic similarity 0.20, experience 0.15, education 0.10, ATS 0.10, resume quality 0.10, certifications 0.025, projects 0.025). Each factor's inputs and the weights themselves are stored in `Score.explanation`

**Key decisions:**
- Honest about factor quality: skills, experience, education and semantic similarity use extracted or computed data; ATS and quality are structural heuristics; certifications and projects are keyword counts with deliberately low weight
- Missing data earns nothing: a job requiring 3 years of experience scores 0 on that factor when none could be extracted (not 100); a job with no requirement scores 100
- Required skills count 70%, preferred skills 30%
- Scoring runs synchronously at apply time (Milestone 10 later added a guard so only fully processed resumes can be scored)
- Someone else's resume or a draft job returns 404, not 403, so existence isn't revealed

**Bugs hit & root causes:**
- The Milestone 7 files had not actually been copied into the project, so the first migration was generated against the old `Job` model and lacked both new columns. Caught by reading the migration before applying it and by running `cat` on the model inside the container. Lesson: verify what the container sees, not what you think you copied.
- The no-op placeholder migration from the Milestone 4/5 recovery worked on the old database but could not survive a fresh one (it would have skipped creating every table). Found by setting the project up from scratch; replaced with one clean baseline migration.
- The Docker build pulled the CUDA build of PyTorch (gigabytes) and timed out. Fixed by installing the CPU-only wheel first.

**Status:** Done, 88 tests passing.

---

## Milestone 8 — Clustering, Duplicate Detection & Similar Candidates

**Goal:** Reuse the stored embeddings to answer three recruiter questions: what groups exist among my applicants, which resumes are duplicates, and who else looks like this candidate.

**What we built:**
- `GET /analysis/jobs/{id}/clusters`: k-means over a job's applicants, labelled by each cluster's three most common skills
- `GET /analysis/duplicates`: pairwise cosine similarity at or above 0.97
- `GET /analysis/resumes/{id}/similar`: FAISS search using the resume's own embedding as the query, excluding itself

**Key decisions:**
- Cluster count is a simple heuristic (one per ~3 applicants, capped at 6) rather than the elbow method or silhouette analysis; at dozens of applicants per job those add complexity without real benefit
- Duplicate detection is O(n²). That is fine for hundreds of resumes and wrong for millions, where locality-sensitive hashing or an approximate nearest-neighbour index would replace it. The 0.97 threshold is high on purpose so two similar backend engineers aren't flagged
- Clusters are scoped to one job's applicants because that is the decision a recruiter actually makes
- Recruiters can query any resume's neighbours (system-wide visibility is the point of these tools), unlike the candidate-scoped resume endpoints

**Bugs hit & root causes:** None worth recording; 102 tests passed on the first run.

**Status:** Done.

---

## Milestone 9 — LLM Insights (Gemini)

**Goal:** Recruiter-facing interview questions and candidate-facing summaries and resume improvement suggestions.

**What we built:**
- `app/ai/llm_client.py`: Gemini via the `google-genai` SDK in JSON mode, one error type (`LLMGenerationError`) for every failure, retry with exponential backoff for 503/429 only
- `app/ai/resume_insights.py`: prompts with fixed output shapes for summary, interview questions (tailored to the resume-job pair) and improvement suggestions
- `GET /insights/resumes/{id}/summary` and `/improvements` (candidate-scoped), `GET /insights/applications/{id}/interview-questions` (scoped to the job's recruiter); 503 when the LLM is unavailable
- Results cached in `Resume.ai_summary`, `Resume.improvement_suggestions` and `Application.interview_questions`

**Key decisions:**
- Hosted free-tier API rather than a small local model: paid APIs were ruled out on cost, and small local models are weak at open-ended generation and add another heavy dependency
- Lazy generation plus caching: at the time of the build the free tier allowed roughly 10 requests per minute and 250 per day, so the LLM is called at most once per item
- `google-genai`, not `google-generativeai` (sunset in November 2025)
- The real-API test sits behind its own pytest marker so it never runs by default or spends quota

**Bugs hit & root causes:**
- Model names are moving targets: `gemini-2.5-flash` returned 404 for new users, `gemini-3.8-flash` returned 503 from heavy demand, and `gemini-3.5-flash-lite` worked. The real-API test caught each one. The model name lives in config, not code
- The 503s motivated the retry logic; it only retries transient errors because retrying a bad key just delays the same failure
- `.env` had been tracked by git since Milestone 1, before `.gitignore` existed. `git log` showed it was only ever committed with placeholder values, never the Gemini key, and it was untracked before the first commit that could have included the key
- Two tests failed because they committed a `Resume` without an owner (NOT NULL constraint). Tests that only build objects in memory never hit database constraints; tests that commit do

**Status:** Done, 109 tests plus the real-API test passing.

---

## Milestone 10 — Background Processing (Celery)

**Goal:** Stop making the person uploading a resume wait for text extraction, NLP and embedding.

**What we built:**
- `POST /resumes/upload` now validates and stores the file, creates the `Resume` as PENDING, commits, then enqueues a Celery task. Clients poll `GET /resumes/{id}` until the status is `completed` or `failed`
- `Resume.processing_status` (PENDING / COMPLETED / FAILED), stored as VARCHAR with `native_enum=False` so the migration avoids the Postgres ALTER TABLE enum problem from Milestone 5. A COMPLETED server default backfills older rows truthfully, since they were processed synchronously
- `app/services/resume_processing_service.py`: the pipeline as a plain function taking a Session, with no Celery in it. `app/workers/tasks.py` is a thin wrapper around it
- `app/workers/celery_app.py`: Redis broker, JSON-only serialization, `acks_late`, `reject_on_worker_lost`, prefetch 1
- 409 guards: applying with, or requesting AI insights for, a resume that is not COMPLETED, so a half-processed resume can never receive a permanent near-zero score or burn LLM quota
- A `worker` service in docker-compose that reuses the API image, plus `scripts/requeue_stale_pending.py` to recover stuck resumes
- 13 new tests (122 total)

**Key decisions:**
- Commit before enqueue, so the worker can see the row
- The pipeline is idempotent because `acks_late` means at-least-once delivery: it skips COMPLETED resumes and clears old `ResumeSkill` rows before re-adding them
- Permanent failures (unreadable file) mark the resume FAILED and do not retry; transient database errors retry with backoff and jitter
- Tests replace `dispatch_resume_processing` with an inline runner instead of using `task_always_eager`: the real task opens its own Postgres session, while tests use an in-memory SQLite session
- 201, not 202, because the Resume resource exists immediately
- LLM insights stay synchronous: they are explicit, on-demand requests where a few seconds is acceptable
- Local file storage works across the API and worker only because both mount `./backend`; production would swap in an S3 backend behind the `StorageBackend` interface

**Measured on a 2-core, 2.8 GB machine:** upload returns in 0.05-0.9s; warm processing takes 2-3s; the first task after a worker restart takes about 28s, of which 23.6s is loading the embedding model; a corrupt file reaches FAILED in under a second; a task enqueued while no worker was running (queue length 1) was processed after the worker started.

**Bugs hit & root causes:**
- All 122 tests passed but the live upload returned 500: `PermissionError: 'uploads'`. The container user cannot create a directory inside the bind mount, and the tests redirect storage to a temp directory, so no test ever touched the real filesystem. Fixed by creating the directory with the right permissions
- uvicorn `--reload` was watching all of `/app`, including a leftover 45,092-file virtualenv on a WSL bind mount. Idle API CPU was about 82%, requests timed out and cold starts took minutes. Deleting the virtualenv and using `--reload-dir app` dropped idle CPU to 1.3%, and the first task fell from 116-194s to 28s
- The same stray virtualenv made the Docker build context 459 MB (17 minutes to transfer) and `COPY . .` had been copying `backend/.env` into the image. Added `backend/.dockerignore`
- Giving the worker its own `build:` block triggered a rebuild that failed on DNS inside WSL. Fixed by reusing the API image with `pull_policy: never`
- `docker compose exec` rejects heredocs unless you pass `-T`; and scripts run as `python scripts/x.py` put `scripts/` on the import path, not `/app`
- One task that a worker had received was never completed and left a resume PENDING for days. The cause was not established; the requeue script recovered it

**Known gaps (deliberate):**
- Stale-PENDING recovery is a manual script. A Celery Beat sweeper or a transactional outbox is the production answer, and this is also the window between the commit and the enqueue if the API dies there
- `concurrency=1`, and each worker process loads its own copy of the model
- No task monitoring such as Flower
- `DEBUG=true` echoes every SQL statement into the API and worker logs

**Status:** Done. 122 tests passing, and the async path verified end to end against real Redis, Postgres and a worker.

---

## Milestone 11 — API Hardening

**Goal:** Make the API safe to put in front of real users: bounded list responses, abuse limits on expensive endpoints, and strict validation at the door.

**What we built:**
- **Pagination** on every list endpoint (resumes, jobs, applications, ranked applicants): `limit`/`offset` with a server-side maximum (default 20, max 100), response `{items, total, limit, offset}`. Every query has a deterministic ORDER BY ending in the primary key, so equal scores or timestamps can't make an item repeat or vanish across pages
- **Rate limiting**: a Redis fixed-window limiter implemented as one Lua script (atomic `INCR` + `PEXPIRE`). Login and signup are limited per client IP (10/minute, 10/hour); resume upload and candidate search per user (10/minute, 30/minute). Blocked requests get `429` with `Retry-After`
- **Upload validation**: client filenames reduced to a bounded basename; file signature checked (PDF marker in the first 1 KB, DOCX zip header) so a renamed text file gets a `400` before anything is stored; uploads read with a size cap
- **Schema limits** on job creation matching the database columns
- Tests: 9 pagination, 6 unit + 4 real-Redis rate limiting, 27 validation/storage. Full suite: 164 unit tests passing

**Key decisions:**
- Offset pagination with a total rather than cursors: a UI needs "page 3 of 12", and at this scale OFFSET costs nothing. Cursor (keyset) pagination is the upgrade for very large tables
- The list response shape changed in place on `/api/v1` (a breaking change). There are no external clients; a public API would introduce `/v2` instead
- Own limiter instead of a library: about 40 lines that can be explained end to end. The Lua script exists because `INCR` then `EXPIRE` as two commands can crash between them and leave a counter with no expiry, blocking a client forever; the script also repairs a counter that lacks a TTL
- Fail-open when Redis is down, with a 1-second socket timeout so that takes effect quickly. A Redis outage shouldn't lock everyone out of login; the cost is that an attacker who can take Redis down loses the protection
- Client IP is `request.client.host`; `X-Forwarded-For` is never read because clients can forge it. Behind a real proxy, configure uvicorn's forwarded-IP trust
- The limiter is a FastAPI dependency whose backing store is injectable, so tests override it with an in-memory fake and never need Redis; the real script is covered by separate integration tests (including 25 concurrent requests against a limit of 5)
- Limiter keys live in Redis DB 1; Celery uses DB 0

**Bugs hit & root causes:**
- `LocalStorageBackend` (written in Milestone 4) contained paths with a string-prefix check, which accepts a sibling directory such as `uploads_evil` for base `uploads`; and the base directory itself passed too. Reproduced with failing tests first (2 failed, 2 passed), then fixed with `Path.is_relative_to`. The Milestone 4 test only covered `../../etc/passwd`
- Several long heredoc pastes silently failed to write files, leaving services updated and endpoints not; the API returned 500 until fixed (`TypeError: missing 1 required positional argument: 'params'`). Writing each file with a small Python script that prints what it wrote ended the problem
- A Milestone 2 integration test fixture calls `Base.metadata.drop_all()` against whatever database the app is configured for, which inside the containers is the live one. It never ran because `-m unit` excludes it. It now refuses to run unless the database name ends in `_test`
- After a `docker compose down` and `up -d backend`, the worker container was not recreated. Uploads were accepted and queued but never processed, and the first diagnosis looked like hanging tasks. Four messages waited in Redis until `up -d worker`, then all four resolved correctly. Starting with plain `docker compose up -d` avoids it

**Known gaps (deliberate):**
- Fixed windows allow a burst at a window boundary (N at the end of one window plus N at the start of the next); a sliding window avoids that at the cost of more memory per key
- No per-account lockout: it would stop a distributed attack on one account but also lets an attacker lock a victim out
- The request body size is capped at the application, but Starlette has already spooled the multipart body by then; capping the body itself belongs at the reverse proxy
- Offset pagination walks past skipped rows on huge tables and can shift items between pages if rows are inserted during paging
- Signature checks verify a file's claimed type, not that it is valid or safe; the parsers still handle bad input and mark the resume FAILED
- No consistent error envelope: our errors are `{"detail": "..."}` and FastAPI's validation errors put a list under `detail` (left as FastAPI's standard behavior)
- Search is not paginated (it returns a ranked top-k, capped at 50)

**Status:** Done. 164 unit tests plus 4 real-Redis integration tests passing; behavior verified live (429 with Retry-After after ten bad logins, HTTP 400 for a renamed text file, queue backlog drained after a worker restart).

---

## Milestone 12 — Continuous Integration (GitHub Actions)

**Goal:** Every push proves the project works on a clean machine: lint, migrations, tests and the Docker image, without relying on this laptop.

**What we built** (`.github/workflows/ci.yml`, `.github/dependabot.yml`, `backend/ruff.toml`):
- **Lint job:** `ruff check app tests scripts` (same pinned version as `requirements.txt`)
- **Test job:** Postgres 16 and Redis 7 service containers; CPU-only PyTorch installed before everything else; pip and embedding-model caches; `alembic upgrade head` on an empty database; `alembic check`, which fails if a model changed without a migration; the 164 unit tests with a coverage report and an 85% floor; then the integration tests against real Postgres and real Redis
- **Docker job:** builds the backend image, imports the app and the Celery task module inside it, and checks that the embedding model is baked in by loading it with the network disabled
- Dependabot keeps the action versions current. The workflow triggers on pushes to `main`, pull requests and manual runs, skips Markdown-only changes, cancels superseded runs, and uses read-only permissions

**Measured (run #2, green):** whole workflow 3m52s; test job 2m15s; unit suite 40s; coverage 90% (1,645 statements, 158 missed); 164 unit tests plus 5 integration tests. The same suite took 2 to 9 minutes locally on the 2-core, 2.8 GB machine

**Key decisions:**
- Action versions (`checkout@v7`, `setup-python@v7`, `cache@v6`) were looked up rather than written from memory: GitHub forced Node 20 actions onto Node 24 in June 2026 and removed Node 20 from runners in September. No third-party actions, to keep version risk low
- CPU torch is pinned to the version in the working Docker image (2.3.1) and installed first, so the runner never downloads the multi-gigabyte CUDA build
- The integration database is named `resume_screening_test` on purpose: the Milestone 2 test drops every table on teardown and now refuses to run on any database not ending in `_test`. CI is the first place that test runs routinely
- No formatter gate: the code was never auto-formatted, so enforcing it would mean one huge unrelated diff. Deliberate, and revisitable
- Ruff ignores F821 only under `app/models/`. SQLAlchemy relationships use string annotations (`Mapped["Job"]`) to avoid circular imports, and ruff can't see that SQLAlchemy resolves them. An undefined name anywhere else still fails the build
- Lint scope excludes `alembic/` (generated migrations, a star import in `env.py`)
- Coverage floor is 85%, set from the measured 90% rather than guessed

**Rehearsal before pushing:** the CI steps were run locally first against a throwaway database: all three migrations apply to an empty database, `alembic check` reports no drift, the 5 integration tests pass, and the installed torch, numpy, spaCy and sentence-transformers versions were read from the working image

**Bugs hit & root causes:**
- Ruff reported 19 findings locally before the first push: 5 genuinely unused imports, and 14 F821 reports on model relationship annotations that aren't bugs. The first CI run (pushed before those were fixed) failed; the follow-up commit removed the imports and added `ruff.toml`, and the next run was green
- `ruff --fix` and `pytest --cov` could not run inside the container: the container user can't write into the bind-mounted folder (`.ruff_cache`, `.coverage`). The same mismatch as the Alembic and `uploads/` cases earlier. The coverage run still printed all 164 passes and then crashed saving its data file

**Known gaps (deliberate):**
- Dependency versions are pinned exactly in `backend/constraints.txt` and used by both the Dockerfile and CI (added after the December 2026 incident described below). It must be regenerated deliberately from a known-good image whenever `requirements.txt` changes
- Test coverage gaps: the real Celery task wrapper is covered by the CI round-trip step (`scripts/celery_roundtrip.py`), not by the unit tests (they use an inline runner); only the summary path of the insights caching is unit-tested, and the seed script has no test
- The real Gemini test (`llm_integration`) never runs in CI, because it needs a secret and spends quota
- This is CI only. Nothing deploys, and the Docker image isn't published anywhere
- CI depends on Hugging Face being reachable when the model cache is cold

**Status:** Done. All three jobs green.


### Addendum (Dec 10-12, 2026): the dependency incident

**What happened.** Adding `openpyxl` for Milestone 13 forced a full rebuild of the image, which re-resolved every unpinned transitive dependency. `kombu` (Celery's messaging library, not pinned) resolved to 5.7.0, which needs redis-py 6.1 or newer, while `requirements.txt` pinned `redis==5.0.8`. Result: the API could not publish tasks (uploads came back with status `failed` immediately) and the worker could not connect (`VersionMismatch: Redis transport requires redis-py versions 6.1.0 or later. You have 5.0.8`).

**Why nothing caught it.** The unit tests replace the Celery dispatch with an inline runner, the integration tests don't use Celery, and the CI runs on the previous commits (green) never published a task. The one place that crossed the real boundary was a manual smoke test.

**How it was found.** The enqueue error handler logs the full traceback and marks the resume FAILED rather than crashing, so the cause was in the API log. A throwaway container (`pip install "redis>=6.1,<7"` plus building kombu's Redis client) confirmed the fix before any rebuild.

**Fix.** `redis>=6.1,<7` (resolved to 6.4.0); `backend/constraints.txt` generated with `pip freeze` from the image that then passed the end-to-end run (132 packages, resolver dry run clean); the Dockerfile and the CI install both use `-c constraints.txt`; and a CI step starts a real worker and runs `scripts/celery_roundtrip.py` (real Redis, real Postgres), which exits non-zero unless a valid resume reaches COMPLETED and a corrupt one reaches FAILED. The script waits for a worker to answer a ping first, because a cold worker on a 2-core machine can take minutes to boot.

**Other things hit.**
- `docker compose up -d` failed to recreate the API container (`tried to kill container, but did not receive an exit event`); removing the stuck container and rerunning fixed it
- The rebuild overwrote the old image tag, so a before/after package diff was impossible. The failing pair was only identifiable from the traceback
- After `docker compose down`, `up -d backend` does not create the worker; use plain `docker compose up -d`
- `DEBUG=true` echoes every SQL statement, which buried the script's own output in thousands of lines

**Verified.** CI run #6 (`35ab7a0`) green in 2m 43s, including the round-trip step; locally the round trip passed with the valid resume completing in 45 s.


---

## Milestone 13 — Analytics & Exports

**Goal:** Give a recruiter the aggregate picture behind a hiring pipeline, and files they can take away: the numbers a dashboard needs, an Excel list of ranked applicants, and a PDF that explains one candidate's score.

**What we built:**
- `GET /analytics/overview` (jobs and applications by status, average score) and `GET /analytics/jobs/{id}` (score histogram and summary, top applicant skills, most common missing required skills, applications per day). Recruiter-only, scoped to the caller's own jobs
- A versioned Redis cache for both (own Redis DB 2, 300 s TTL): invalidated by the endpoints that change the numbers (job created, job status changed, application submitted)
- `GET /exports/jobs/{id}/applicants.xlsx`: ranked applicants with every factor score, matched and missing skills, years, education level, applied date and resume file name, capped at `EXPORT_MAX_ROWS` (5000)
- `GET /exports/applications/{id}/scorecard.pdf`: for each of the eight factors the stored score, the weight stored with that score, their product and a plain-language reason, plus a "basis" column that marks heuristics and keyword counts as such
- Tests: 20 unit and 3 real-Redis tests for analytics and the cache, 25 unit tests for exports. Full unit suite: 209 passing locally

**Key decisions:**
- Plain counts use SQL `GROUP BY`; anything that reads the `explanation` JSON or buckets dates is done in Python, because JSON and date SQL differs between Postgres (production) and SQLite (the unit tests)
- Cache keys carry a per-recruiter version number. Invalidation is one `INCR`: older entries are never read again and expire on their own, and a slow request that started before an invalidation can only write under the old version, so it cannot poison the cache. Version counters never expire, because an expired counter restarting at 0 could make an old entry readable again
- Invalidation lives in the API endpoints, not the services, so services stay free of Redis. Redis being down fails open (compute from Postgres, log a warning, drop the invalidation), like the rate limiter; the TTL bounds how stale an entry can get
- The test suite replaces the cache with an in-memory fake that round-trips values through JSON, so a result that is not JSON-safe fails in a unit test instead of in production
- File builders work on plain dataclasses, not ORM objects, so they are tested without a database
- Spreadsheet safety, checked rather than assumed: openpyxl stores a string starting with `=` as a real formula cell and keeps it through a save and reload; strings starting with `+`, `-` or `@` stay text; a control character raises `IllegalCharacterError`. Every text cell is sanitized anyway (control characters stripped, a leading apostrophe on `=`, `+`, `-`, `@`, tab or CR), because other consumers (CSV re-export, retyping a cell in Excel) treat the other prefixes as formulas. That is the standard OWASP mitigation; it was not tested here
- The PDF never invents numbers: the contribution total is computed from the stored parts and printed next to the stored overall score, and it says "n/a" when an older score has no stored weights
- Download file names are built from IDs only; responses are `no-store` and `nosniff`; both exports share one per-user rate limit (10 per minute)
- The export includes each applicant's email. Only the owner of that job can download it

**Verified:**
- Lint clean; 20 + 3 + 25 new tests passing; 209 unit tests passing
- Live against Postgres, the real worker and Redis: right after a job was created, the overview showed `total_jobs = 1` (the earlier empty overview had been cached, so a real invalidation reached real Redis), and Redis DB 2 held entries under versions 0 and 1 plus the version counter
- Live export check: a resume went through the worker, the candidate applied, the Excel file had one ranked row with the right values and no formula cells, the PDF named the candidate and the factors, another recruiter got 404 for both files, and the candidate got 403

**Unexplained (recorded, not resolved):**
- The full unit suite took 56 minutes 30 seconds once, against 88 seconds the run before. The 25 new tests take 36 seconds on their own, so they are not the cause. This is the second slow outlier (the first was 20 minutes). Candidates are laptop power saving or sleep, and memory pressure; the evidence does not separate them. Use `--durations=5` on the next full run
- One live check died with `Server disconnected without sending a response` while polling, and passed on the immediate rerun. By the time it was investigated the stack had been restarted 50 seconds earlier, so the logs for that moment were gone

**Known gaps (deliberate):**
- The built-in PDF fonts cover Latin-1 only: other scripts print as `?` in the PDF. The Excel file keeps full Unicode. Bundling a Unicode font is the fix
- An escaped spreadsheet cell shows its leading apostrophe
- Exports are capped, not paginated; the file says so when it truncates (note row and `X-Export-Truncated: true`). The file is built in memory inside the request, not in a background job
- Data changed by anything other than the three invalidating endpoints (a script, a worker) appears in analytics only after the TTL. There is no application-status endpoint yet, so nothing invalidates on status changes
- Dates are bucketed in UTC; the average score has no date filter

**Status:** Done. 209 unit tests and the 3 analytics-cache integration tests passed locally, and the live export check passed.
