# Architecture

## Runtime

`main.py` exposes the FastAPI ASGI app; `run.py` launches Uvicorn and can start the isolated project-owned PostgreSQL cluster. Jinja2 renders the UI. Vanilla JavaScript calls versioned APIs with CSRF headers. Chart.js is vendored locally (4.4.8); no CDN dependency is required at runtime.

`app/config.py` loads environment settings without printing them. `app/database.py` defines normalized entities, tenant ownership and database selection. API queries apply organization scope before loading contract content. Uploaded files use generated filenames outside the static directory. `app/services.py` implements orchestration, background jobs, evidence storage and comparison.

## Document lifecycle

Upload content is bounded and validated before storage. Files are SHA-256 hashed within the tenant, assigned a version, stored with a server-generated name and queued. A single background executor extracts pages, segments clauses, extracts metadata, runs intelligence and persists evidence. Failed jobs are visible and retryable. Interrupted processing states are requeued after application restart. Do not run multiple Uvicorn workers with this local executor.

PDF extraction preserves physical page references. Low-text pages are rasterized and transcribed using GPT-5-mini through the Responses API. OCR results are not guaranteed verbatim ground truth and remain marked for verification against the original page image. DOCX paragraphs/tables and TXT form-feed sections use logical numbering; XLSX uses worksheet references. Legacy DOC is explicitly rejected with conversion instructions rather than silently parsed.

## Intelligence

The workflow classifies and segments deterministically, then uses LangGraph nodes for rule risks, policy completeness, obligation extraction, cross-clause interaction, optional semantic analysis and evidence validation. Execution snapshots, prompt/schema versions and run status are stored in PostgreSQL. These application snapshots provide execution history; they are not a distributed LangGraph checkpointer. Crash recovery restarts idempotent analysis using preserved extraction.

Semantic output is validated with Pydantic and rejected when its clause ID or exact quote is unsupported. Score factors are deterministic and shown separately from AI interpretation and human severity. Score = min(100, sum of the four largest finding factor totals). Severity weights are Critical 35, High 23, Medium 12, Low 4, Informational 0; additional factors include exposure, ambiguity and missing protection. The score is a prioritization heuristic, never a legal probability.

Analysis is append-only for findings, deduplicated by source/title/clause. Human decisions have separate rows and never replace original severity. A changed policy produces additional findings on re-analysis; prior findings remain reviewable and must be marked not applicable where superseded.

## Retrieval and comparison

Authorized latest-version clauses are filtered in SQL before relevance ranking. PostgreSQL full-text matching and token-expanded lexical matching work without AI. Optional embedding ranking uses authorized vectors only and reciprocal-rank fusion. Current lexical candidate and embedding limits are 1,000 and 5,000 rows; a large deployment needs indexed rank/pagination tuning and optional pgvector acceleration.

Comparison aligns category-matched clauses by text similarity before computing word differences. It handles added/deleted clauses and explicitly flags changed numbers. Risk impact is a cautious review prompt, not an invented legal assessment. Documents from separate tenants cannot be compared.

## Persistence

Entities: organizations, users, contracts, contract_documents, document_pages, clauses, risk_findings (typed risk/conflict/missing), obligations, review_decisions, analysis_runs, agent_execution_logs, contract_comparisons, audit_logs, risk_policies, chat_sessions, chat_messages and document_embeddings. UUID identifiers, foreign keys, version constraints, timestamps and indexes are defined centrally.

Some entities from the requested 39-table blueprint are deliberately consolidated: review tasks are finding statuses; missing findings/conflicts are typed findings; contract versions are immutable document version rows; organization membership roles are on users; metadata evidence is structured JSON. The system does not claim all 39 proposed tables exist. PostgreSQL audit mutation is blocked by a trigger. Application-level role/tenant authorization must not be replaced by direct unrestricted database access.
