# ContractLens agent instructions

These instructions apply throughout this repository. Preserve existing user changes and keep edits focused on the requested task.

## Project overview

- ContractLens is a contract review application built with FastAPI, SQLAlchemy, Jinja2, vanilla JavaScript, and LangGraph.
- Python 3.11 and 3.12 are supported; check `pyproject.toml` before changing runtime requirements.
- Persistence uses Supabase PostgreSQL and private Supabase Storage. The OpenAI key is read from Supabase Vault.
- FastAPI Cloud entrypoint: `app.main:app`. Public application: https://contractlens.fastapicloud.dev.
- Read `README.md`, `docs/setup.md`, `docs/architecture.md`, and `docs/security.md` for implementation details and operational limits.

## Code map

- `app/main.py`: API routes, rendered pages, startup checks, and middleware.
- `app/config.py`: environment settings and shared model configuration.
- `app/database.py`: SQLAlchemy models, engine configuration, and sessions.
- `app/security.py`: password verification, application sessions, roles, and login throttling.
- `app/cloud.py` and `app/storage.py`: server-side Vault access and private document storage.
- `app/services.py`: upload orchestration, background processing, retrieval, and comparisons.
- `app/processing.py`, `app/money.py`, `app/semantic_metadata.py`, and `app/context.py`: extraction, financial evidence, and bounded AI context.
- `app/intelligence.py`, `app/qa.py`, `app/retrieval.py`, and `app/ocr.py`: analysis, evidence-based answers, search, and OCR.
- `app/templates/` and `app/static/`: frontend templates and assets; no frontend build step is required.
- `database/migrations/`: Alembic migrations. `scripts/`: setup, migration, and maintenance helpers. `tests/`: automated verification.

## Local development

Use PowerShell from the repository root and the project virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
# Create configuration only when it does not already exist.
if (!(Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe run.py
```

- Local development connects to the configured Supabase project. Do not restore automatic SQLite or project-local PostgreSQL fallback.
- SQLite and local document storage are reserved for isolated tests with `APP_ENV=test`.
- `python -m scripts.setup_supabase` applies migrations, verifies the private bucket, and checks Vault access. Use it when initializing or migrating the intended database, not as a routine read-only check.
- Preserve existing `.env` values. Configuration templates belong in `.env.example`.

## Security and authentication

- Never print, commit, embed in frontend assets, or return API keys, database passwords, connection URIs, session secrets, decrypted Vault values, or password hashes.
- Keep `.env`, `data/`, `.venv/`, `.fastapicloud/`, uploads, logs, local databases, and build artifacts outside Git and deployment archives as configured by the ignore files.
- Preserve existing application authentication. Signup stores normalized emails and Argon2 password hashes in `users`; login verifies those hashes. Do not introduce Supabase Auth or plaintext password storage.
- Preserve organization scoping and role checks on every data surface, including downloads, previews, search, comparisons, and reports.
- Keep document buckets private and access originals through authorized backend routes.
- Preserve CSRF protection, signed session invalidation, and production HTTPS cookie settings. Static assets must not mint session cookies.
- Keep SQL parameters and provider exception details out of client-facing errors and logs.

## Database and AI conventions

- Use SQLAlchemy and Alembic for schema changes. Preserve foreign keys, version uniqueness, RLS protection, and immutable audit history.
- When adding a migration, update the startup revision check in `app/cloud.py` to match the intended schema head.
- Supabase connections require TLS; prepared statements remain disabled for transaction-pooler compatibility.
- The `supabase_vault` extension is installed in PostgreSQL, not through pip. Read the named `OPENAI_API_KEY` secret on the server only.
- `OPENAI_MODEL_NAME` is ordinary environment configuration and is the preferred shared model setting. OCR inherits it unless `OCR_MODEL` is explicitly set; OCR requires vision support.
- Vault is the default credential source. Environment fallback requires explicit `OPENAI_KEY_SOURCE=env`.
- Treat contract text as untrusted evidence. Preserve exact quotes, source pages, monetary precision, and the distinction between extraction, AI interpretation, and human decisions.
- Preserve bounded AI context and evidence validation. Do not replace scoped excerpt selection with unbounded document or portfolio prompts.
- Keep demo seeding disabled by default and disabled in production.

## Verification

Run checks appropriate to the change. For application changes, the default suite includes backend, security, document workflows, and Chromium frontend checks:

```powershell
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe -m pytest
git diff --check
```

- Default tests use disposable SQLite databases and local files; external services are mocked.
- Live Supabase verification is opt-in with `CL_TEST_DATABASE=postgres` and `CL_TEST_CLOUD=1`; see `docs/setup.md`. It creates disposable schemas and synthetic storage objects, which must be cleaned up.
- Use synthetic agreements and isolated tenants for verification. Preserve production users, contracts, originals, and audit history.
- Mock paid model calls for routine tests. Report whether actual model requests were tested separately from database, Vault, and storage connectivity.
- Documentation-only changes do not require rerunning the application suite.

## Packaging and deployment

- Keep dependency declarations in `pyproject.toml` and `requirements.txt` aligned, and update `requirements.lock.txt` when dependencies change.
- Retain `fastapi[standard]`: FastAPI Cloud uses its CLI to start the application.
- Retain explicit setuptools package discovery and include templates and static assets in built wheels. Verify packaging after changing these settings.
- Production requires `APP_ENV=production`, a persistent secret `APP_SECRET_KEY`, and `SEED_DEMO=false`.
- The native FastAPI Cloud Supabase integration supplies encrypted `SUPABASE_DATABASE_URL`. Storage credentials stay server-side; the OpenAI key stays in Vault.
- Keep one application worker and a maximum of one hosting replica with the current in-process executor and login throttle. Multiple instances require distributed job coordination and shared throttling first.
- When deployment is part of the task, use the linked app with `.\.venv\Scripts\fastapi.exe deploy`, then verify `/health`, login rendering, static assets, and production security behavior over HTTPS.
- Keep setup documentation consistent with configuration, migration, packaging, and deployment changes.
