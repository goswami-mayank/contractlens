# Supabase setup and FastAPI Cloud preparation

The app runs locally against Supabase PostgreSQL, a private Supabase Storage bucket, and Supabase Vault. Existing session authentication stays in FastAPI. Supabase Auth and browser database credentials are not used.

## Configure

Install dependencies with Python 3.11+ (3.12+ recommended):

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.lock.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

Set these values in the ignored `.env` file:

```dotenv
SUPABASE_DATABASE_URL=postgresql+psycopg://postgres.PROJECT_REF:ENCODED_PASSWORD@POOLER_HOST:5432/postgres?sslmode=require
SUPABASE_URL=https://PROJECT_REF.supabase.co
SUPABASE_SECRET_KEY=YOUR_SERVER_SECRET_KEY
SUPABASE_STORAGE_BUCKET=contractlens-documents
STORAGE_BACKEND=supabase
OPENAI_KEY_SOURCE=vault
OPENAI_VAULT_SECRET_NAME=OPENAI_API_KEY
OPENAI_MODEL_NAME=YOUR_MODEL
SEED_DEMO=false
```

Copy the exact PostgreSQL URI from Supabase **Connect**. The session pooler (port 5432) works over IPv4. The transaction pooler (port 6543) is also supported; prepared statements are disabled. Percent-encode password characters in the URI. Do not add Prisma-specific `pgbouncer=true` to a psycopg URI. The server enforces TLS for Supabase connections. API keys cannot replace the PostgreSQL password. [Supabase connection documentation](https://supabase.com/docs/guides/database/connecting-to-postgres).

`OPENAI_MODEL_NAME` stays in the environment because it is not a secret. Analysis, metadata extraction, Q&A and OCR use that shared model. Leave `OCR_MODEL` blank to inherit it, or set an explicit vision-capable OCR override. The older `OPENAI_MODEL` alias remains supported.

In Supabase Vault, store the OpenAI API key with the exact name `OPENAI_API_KEY`. The extension is **`supabase_vault`**, installed in PostgreSQL by migration 0002; there is no Python package of that name to install. The backend reads only the named secret from `vault.decrypted_secrets` at startup and keeps its value in memory. A missing secret or permission error stops startup. `OPENAI_KEY_SOURCE=env` explicitly enables using `.env`/environment `OPENAI_API_KEY` instead. [Vault documentation](https://supabase.com/docs/guides/database/vault).

Use the PostgreSQL owner URI for setup. Migration 0002 enables RLS without browser policies on all app tables and the migration version table. The backend owner bypasses RLS; existing FastAPI organization/role checks enforce tenant access. A separate runtime database role must have intentionally configured backend privileges and RLS bypass, including access to the named Vault secret. Never give these credentials to frontend code. Publishable keys and JWKS URLs are not required by this authentication flow.

```powershell
.venv\Scripts\python -m scripts.setup_supabase
.venv\Scripts\python run.py
```

Setup applies Alembic migrations, installs Vault, creates or verifies a **private** document bucket, and verifies access to the OpenAI secret without displaying it. It does not overwrite an existing secret or silently make a public bucket private. Original files are uploaded to that bucket; authorized backend downloads/previews read Supabase objects. A server restart needs no local file cache.

Open **http://127.0.0.1:8000**. Create a workspace or sign in with an existing migrated account. Signup stores a normalized email and Argon2 password hash in `users`, plus the existing profile, organization and role fields. Login checks that hash and establishes the existing signed session. Passwords are never stored as plaintext or returned from APIs. Demo seeding is off by default; `SEED_DEMO=true` explicitly creates the shared fictional portfolio in development.

## Preserve an existing local installation

The migration helper preserves identifiers, organizations, users/password hashes, contract analysis, audit history and original files. It reads the source without modifying it. Stop application writes during migration. The default command checks files, checksums and identifier collisions without copying anything:

```powershell
.venv\Scripts\python -m scripts.migrate_local_data
.venv\Scripts\python -m scripts.migrate_local_data --apply
```

The default source is the old project-owned PostgreSQL cluster. Use `--source sqlite` only when the SQLite installation is the intended source; do not merge both installations blindly. The helper validates every original checksum, uploads immutable objects, and commits relational rows in one transaction. Matching rows/objects can be retried; conflicting identifiers stop the copy. If an interrupted copy uploaded objects before the database transaction committed, retry the same copy to reuse them. The app never starts or chooses either local source during ordinary startup.

## Verification

Install the browser once, then run the isolated tests:

```powershell
.venv\Scripts\python -m playwright install chromium
.venv\Scripts\python -m pytest
```

The default suite uses temporary SQLite databases/files and mocks external services. It includes Chromium signup, login rejection/success, logout, upload, analysis, download, clause review, main pages and mobile navigation. No paid model calls are made.

To verify Supabase PostgreSQL plus a live private-storage/Vault workflow:

```powershell
$env:CL_TEST_DATABASE='postgres'
$env:CL_TEST_CLOUD='1'
.venv\Scripts\python -m pytest
Remove-Item Env:CL_TEST_DATABASE
Remove-Item Env:CL_TEST_CLOUD
```

Database fixtures create unique disposable schemas and drop them afterward. The live integration test uses synthetic TXT/PDF objects and deletes them afterward; it also checks public-table RLS, the audit trigger, Vault retrieval, private object access, PDF previews and reports. Production tenant records are not changed. The optional screenshot script still requires demo seeding.

## FastAPI Cloud deployment

The application is hosted at **https://contractlens.fastapicloud.dev**. The Supabase project is attached through FastAPI Cloud?s native integration, which supplies the encrypted `SUPABASE_DATABASE_URL`. The OpenAI key stays in Supabase Vault; `OPENAI_MODEL_NAME` stays in the cloud environment.

The checked-in `pyproject.toml` declares `app.main:app` as the FastAPI entrypoint and explicitly packages `app`/`scripts` with templates and static assets. Runtime dependencies include `fastapi[standard]` for the cloud launcher. Do not upload `.env`, `data`, `.venv` or test outputs; `.gitignore` excludes them. `.fastapicloudignore` also excludes tests, documentation, source PDFs, and prompt drafts from uploads. The local `.fastapicloud` app link and build artifacts stay out of Git. Supabase holds durable database rows and documents independently of the application filesystem.

Before deployment, apply migrations once using the setup command. Configure these server-side FastAPI Cloud environment variables: `APP_ENV=production`, a strong persistent `APP_SECRET_KEY`, `SEED_DEMO=false`, the three Supabase credentials above, the bucket, and your model settings. Keep `OPENAI_KEY_SOURCE=vault`; the cloud host does not need a second OpenAI key. Production sessions require HTTPS. [Environment variables](https://fastapicloud.com/docs/builds-and-deployments/environment-variables/).

Install the deployment CLI when ready:

```powershell
.venv\Scripts\python -m pip install "fastapi[standard]"
.venv\Scripts\fastapi login
.venv\Scripts\fastapi deploy
```

The current job executor and login throttle require **one application process/instance**. Configure hosting accordingly; before enabling multiple instances/autoscaling, replace the executor with a durable distributed job queue and move throttling to a shared store. The current Hobby deployment uses minimum 0 and maximum 1 replica, so it scales to zero when idle. Distributed job and rate-limit services are not provisioned. [FastAPI entrypoint configuration](https://fastapicloud.com/docs/builds-and-deployments/configuring-fastapi/), [migrations and deployments](https://fastapicloud.com/docs/builds-and-deployments/database-migrations/).
