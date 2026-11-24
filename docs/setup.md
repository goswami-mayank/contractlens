# ContractLens AI

A locally running contract review workspace built with FastAPI, SQLAlchemy, Jinja2 and vanilla JavaScript. Native PostgreSQL is supported and configured in this checkout. No Docker, Redis or frontend build step is required.

## Open the application

Run from this directory:

```powershell
.venv\Scripts\python run.py
```

Open **http://127.0.0.1:8000** and choose **Explore demo workspace**. The first startup generates 100 clearly marked fictional contracts, 20 revised versions and 20 stored comparison cases. To handle confidential documents, create a separate private workspace using **Create a workspace** on the login screen. The development demo is a shared synthetic workspace.

Your existing `.env` is preserved. Application code loads credentials internally at runtime; settings responses never include API keys or model values. OCR uses **`gpt-5-mini`**, independently of the analysis model configured by `OPENAI_MODEL`.

## Install on another machine

Python **3.12+ is the deployment target**. This workstation has Python 3.11.9; the implementation intentionally remains compatible with it and has been tested on that version.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.lock.txt
```

Create environment configuration using `.env.example` as a reference. Do not overwrite an existing `.env` containing credentials. Set `APP_SECRET_KEY`, your database configuration, `OPENAI_API_KEY` and `OPENAI_MODEL`. OCR model defaults to `gpt-5-mini` and can be configured using `OCR_MODEL`.

For an installed native PostgreSQL server, set `DATABASE_URL` to a SQLAlchemy `postgresql+psycopg://` connection URL, or use the separate `DATABASE_*` settings. For an isolated development cluster:

```powershell
.venv\Scripts\python -m scripts.setup_postgres
.venv\Scripts\python -m alembic upgrade head
.venv\Scripts\python run.py
```

The setup helper discovers `initdb` on PATH or the installation at `C:\PostgreSQL\18\bin`, creates **only** `data/postgres`, binds loopback port **55432**, uses SCRAM authentication and generates a private runtime password. It does not modify the machine’s existing PostgreSQL cluster. `run.py` starts this project-owned cluster when necessary. Database selection precedence: explicit URL, separate configured database credentials, project-local cluster, then SQLite for development only. Production refuses the SQLite fallback.

## What works

- Session authentication, Argon2 passwords, CSRF tokens, login throttling, session invalidation, organization-scoped data access and role checks.
- PDF, DOCX, TXT and XLSX upload; content validation, size/expansion limits, private storage, checksums, duplicate identification, versions and background jobs.
- Native PDF extraction, logical DOCX/TXT sections, spreadsheet schedules, and GPT-5-mini transcription for scanned PDF pages. Real PDF source images can be inspected next to extracted clauses. OCR evidence is explicitly marked for verification.
- Exact clause text, source pages and offsets; explicit-pattern metadata with `NOT_FOUND` results instead of guessed values.
- Deterministic risks, type/context-sensitive completeness policies, paired cross-clause findings, obligation extraction and renewal notices derived only from known triggers.
- A LangGraph analysis pipeline with persisted execution snapshots, optional structured OpenAI semantic review and exact quote validation. Re-analysis preserves original findings and human decisions.
- Structural clause comparison, additions/deletions/modifications, word-level changes and changed-number detection for versions or separate agreements.
- Tenant-filtered evidence Q&A, optional evidence-validated AI synthesis, conversation APIs, PostgreSQL full-text matching and optional embedding fusion.
- Reviewer decisions, severity overrides, comments, escalation, reopen and contract approval gates. Original classifications remain separate from reviewer classifications.
- Database-backed portfolio metrics and analytics, risk register, clause explorer, obligations, audit history, 25 downloadable demo scenario documents, PDF/DOCX/CSV/XLSX reports, policy versioning and member creation.
- Alembic migration, PostgreSQL full-text index and a database trigger preventing audit event updates/deletes.

## Using AI

Native text extraction and deterministic analysis work without an API call. Scanned PDFs require an available OpenAI key and access to `gpt-5-mini`. Only pages with insufficient native text are sent for OCR. Failed or truncated transcription is reported as a processing failure.

Select **Add OpenAI semantic review** at upload, or **Include AI review** before re-analysis, to submit clause batches using the configured analysis model. The assistant’s **Add AI interpretation** option uses the same analysis model. AI synthesis failures retain source-search results; semantic analysis failures retain deterministic findings and record the failure in analysis history. A successful native-text pipeline is not represented as a successful LLM call.

`VECTOR_SEARCH_ENABLED=true` with `OPENAI_EMBEDDING_MODEL` enables embedding indexing during analysis and rank fusion during retrieval. The portable implementation stores vectors as relational JSON and computes cosine similarity for up to 5,000 authorized indexed clauses. It does not claim pgvector acceleration. Lexical retrieval works independently.

## Verification

```powershell
.venv\Scripts\python -m pytest
$env:CL_TEST_DATABASE='postgres'
.venv\Scripts\python -m pytest
Remove-Item Env:CL_TEST_DATABASE
```

Tests create disposable databases or uniquely named PostgreSQL test schemas and do not use the user’s documents. Coverage includes invalid/encrypted/corrupted/scanned files, source offsets across pages, conditional timing, review history, comparison, checksum duplicates, exports, tenant isolation, CSRF, logout replay, role restrictions, HTML/SQL injection, formula injection and audit immutability.

All 37 tests pass on SQLite and isolated PostgreSQL schemas. Live GPT-5-mini OCR and evidence-backed AI synthesis were verified with synthetic material. Live HTTP checks covered 14 workspace pages, contract detail, report formats and scenario downloads. Playwright Chromium now verifies demo login, five screenshot views, version comparison, mobile navigation and absence of JavaScript errors. See the root README for screenshots and reproduction commands.

## Deployment and limits

See [architecture](architecture.md), [security](security.md), [user guide](user_guide.md) and [implementation coverage](coverage.md).

This is an integrated local application, **not a claim of production certification or completion of every enterprise requirement in the master brief**. The initial deterministic extractor is English/pattern based, classification can be overridden, and DOCX has logical sections rather than rendered page numbers. Complex legal structures require reviewer verification. AI interpretations are not legal advice. No statutory compliance claims are made; policies are explicitly internal organizational policies.

For deployment, use managed PostgreSQL backups, HTTPS, a strong session key, explicit retention/storage controls and `APP_ENV=production`, `SEED_DEMO=false`. Apply migrations before startup. Operate **one application worker** with the current in-process job runner; a durable multi-worker job-claiming service, malware scanner, SSO/MFA, granular per-contract access, notifications, verified legal-policy content and further load/browser testing remain enterprise follow-ups.
