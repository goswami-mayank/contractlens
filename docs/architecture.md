# Architecture

## Runtime

`main.py` exposes the FastAPI ASGI app; `run.py` launches Uvicorn against the configured Supabase PostgreSQL database. Jinja2 renders the UI. Vanilla JavaScript calls versioned APIs with CSRF headers. Chart.js is vendored locally (4.4.8); no CDN dependency is required at runtime.

`app/config.py` loads environment settings without printing them. `app/database.py` defines normalized entities, tenant ownership and database selection. API queries apply organization scope before loading contract content. Uploaded files use generated object names in a private Supabase Storage bucket, accessed only by authorized backend routes. Processing, downloads and previews read the preserved objects without relying on local disk. `app/services.py` implements orchestration, background jobs, evidence storage and comparison.

## Document lifecycle

Upload content is bounded and validated before storage. Files are SHA-256 hashed within the tenant, assigned a version, stored with a server-generated name and queued. A single background executor extracts pages, segments clauses, extracts metadata, runs intelligence and persists evidence. Failed jobs are visible and retryable. Interrupted processing states are requeued after application restart. Do not run multiple Uvicorn workers with this local executor.

PDF extraction preserves physical page references. Low-text pages are rasterized and transcribed using the configured shared `OPENAI_MODEL_NAME` (or explicit `OCR_MODEL` override) through the Responses API. OCR results are not guaranteed verbatim ground truth and remain marked for verification against the original page image. DOCX paragraphs/tables and TXT form-feed sections use logical numbering; XLSX uses worksheet references. Legacy DOC is explicitly rejected with conversion instructions rather than silently parsed.

## Intelligence

The workflow classifies and segments deterministically, then uses LangGraph nodes for rule risks, policy completeness, obligation extraction, cross-clause interaction, optional semantic analysis and evidence validation. Execution snapshots, prompt/schema versions and run status are stored in PostgreSQL. These application snapshots provide execution history; they are not a distributed LangGraph checkpointer. Crash recovery restarts idempotent analysis using preserved extraction.

Semantic output is validated with Pydantic and rejected when its clause ID or exact quote is unsupported. Score factors are deterministic and shown separately from AI interpretation and human severity. Score = min(100, sum of the four largest finding factor totals). Severity weights are Critical 35, High 23, Medium 12, Low 4, Informational 0; additional factors include exposure, ambiguity and missing protection. The score is a prioritization heuristic, never a legal probability.

Financial metadata scans every page locally and ranks amounts by contractual role rather than size. Explicit template pages are excluded. Maximums including extensions are distinguished from initial-term amounts, recurring fees and insurance limits; conflicting explicit totals remain reviewable. Structured semantic fallback selects an existing source candidate ID and cannot invent amounts. It uses at most two progressively refined packets with a shared 12,000-character document budget, deduplicated page headings and recorded token usage. Clear source totals need no AI call. Dollar-currency context inference is labelled separately. Semantic risk review selects topic-diverse excerpts and referenced clauses from the whole document, with at most 24,000 document characters over two packets; Q&A limits excerpts to 12,000 characters. These are scoped reviews, not exhaustive semantic coverage.

Analysis is append-only for findings, deduplicated by source/title/clause. Human decisions have separate rows and never replace original severity. A changed policy produces additional findings on re-analysis; prior findings remain reviewable and must be marked not applicable where superseded.

## Retrieval and comparison

Authorized latest-version clauses are filtered in SQL before relevance ranking. PostgreSQL full-text matching and token-expanded lexical matching work without AI. Optional embedding ranking uses authorized vectors only and reciprocal-rank fusion. Current lexical candidate and embedding limits are 1,000 and 5,000 rows; a large deployment needs indexed rank/pagination tuning and optional pgvector acceleration.

Comparison aligns category-matched clauses by text similarity before computing word differences. It handles added/deleted clauses and explicitly flags changed numbers. Risk impact is a cautious review prompt, not an invented legal assessment. Documents from separate tenants cannot be compared.

## Persistence

Supabase PostgreSQL is accessed directly through psycopg and SQLAlchemy, with required TLS and prepared statements disabled for transaction-pooler compatibility. `SUPABASE_DATABASE_URL` takes precedence over generic database configuration. There is no automatic local database fallback. Alembic migration 0002 installs the `supabase_vault` PostgreSQL extension and enables RLS without browser policies on application tables. Backend access uses the database owner or a deliberately provisioned backend role with appropriate RLS bypass; all tenant checks remain in FastAPI. Browser publishable keys are not used for data or authentication.

At startup the server verifies migrations and private storage, then reads the named OpenAI secret from `vault.decrypted_secrets` into process memory. Vault errors stop startup; environment fallback requires explicit `OPENAI_KEY_SOURCE=env`. Existing AI integrations share that in-memory value. New session tokens are created only for application routes; static asset responses never mint session cookies, preventing a parallel asset response from overwriting login/logout rotation.

Entities: organizations, users, contracts, contract_documents, document_pages, clauses, risk_findings (typed risk/conflict/missing), obligations, review_decisions, analysis_runs, agent_execution_logs, contract_comparisons, audit_logs, risk_policies, chat_sessions, chat_messages and document_embeddings. UUID identifiers, foreign keys, version constraints, timestamps and indexes are defined centrally.

Some entities from the requested 39-table blueprint are deliberately consolidated: review tasks are finding statuses; missing findings/conflicts are typed findings; contract versions are immutable document version rows; organization membership roles are on users; metadata evidence is structured JSON. The system does not claim all 39 proposed tables exist. PostgreSQL audit mutation is blocked by a trigger. Application-level role/tenant authorization must not be replaced by direct unrestricted database access.
