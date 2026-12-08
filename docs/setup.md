# Set up and run ContractLens

This guide runs the app locally with Supabase, then explains optional migration, testing and deployment. Start from the repository root in PowerShell. See the [documentation guide](README.md) for other guides.

```mermaid
flowchart TD
    Python[Install Python and dependencies] --> Config[Create local configuration]
    Config --> Supabase[Add Supabase credentials and Vault secret]
    Supabase --> Setup[Apply migrations and verify private storage]
    Setup --> Run[Start the app]
    Run --> Workspace[Create a workspace and upload a test agreement]
```

## 1. Install Python and dependencies

Use Python **3.11 or 3.12**, as declared in `pyproject.toml`.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
```

Use the virtual environment commands below so you do not need to activate it separately.

## 2. Create the local configuration file

Create `.env` only if it does not already exist:

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

Keep existing values. Add the following settings using your own project details. These are placeholders, not working credentials.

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

| Setting | What to provide |
| --- | --- |
| `SUPABASE_DATABASE_URL` | PostgreSQL connection URI from Supabase **Connect** |
| `SUPABASE_URL` | Your Supabase project URL |
| `SUPABASE_SECRET_KEY` | Server-side key used for private Storage access |
| `SUPABASE_STORAGE_BUCKET` | Private bucket name; the default is shown above |
| `OPENAI_MODEL_NAME` | Shared model for analysis, metadata, Q&A and OCR |

Use the PostgreSQL owner URI for initial setup. Encode special characters in the password portion of the URI. An API key cannot replace the database password. The session pooler on port 5432 supports IPv4; the transaction pooler on port 6543 is also supported. Prepared statements are disabled by the app. Supabase connections require TLS. Do not add Prisma's `pgbouncer=true` setting to a psycopg URI.

Keep credentials in `.env` or server environment settings. Never put them in browser code or Git. The app connects to the configured Supabase project; it does not start a local database.

## 3. Store the OpenAI key in Vault

In your Supabase project's Vault, save the OpenAI API key with the exact name **`OPENAI_API_KEY`**. The model name stays in `.env` because it is ordinary configuration.

```mermaid
flowchart LR
    Key[OpenAI key stored in Vault] --> Server[Backend reads named secret at startup]
    Server --> Memory[Key stays in server memory]
    Memory --> Provider[Configured OpenAI requests]
```

The PostgreSQL extension is called `supabase_vault`. Migration `0002` installs it; there is no Python package of that name to install. The server reads the named entry from `vault.decrypted_secrets`. A missing secret or denied access stops startup.

Analysis, metadata extraction, Q&A and OCR share `OPENAI_MODEL_NAME`. Leave `OCR_MODEL` blank to inherit it, or choose a separate vision-capable OCR model. The older `OPENAI_MODEL` alias is still supported.

Using an environment API key requires explicitly setting `OPENAI_KEY_SOURCE=env` and providing `OPENAI_API_KEY` on the server. Vault remains the default.

## 4. Initialize the intended Supabase project

Run this when setting up the project or applying migrations. It changes the database and may create the storage bucket; it is not a routine read-only check.

```powershell
.\.venv\Scripts\python.exe -m scripts.setup_supabase
```

The command:

1. Applies Alembic migrations.
2. Installs the Vault extension through the migration.
3. Creates or verifies the private document bucket.
4. Checks access to the named OpenAI secret without displaying it.

It does not overwrite a Vault secret or silently turn an existing public bucket into a private one.

Migration `0002` enables row-level security (RLS) without browser policies on the application tables and migration version table. The backend owner bypasses RLS; FastAPI checks organization and role access. A separate runtime database role needs deliberately configured backend privileges, RLS bypass and access to the named Vault secret. Keep those credentials on the server. Supabase Auth, browser publishable keys and JWKS URLs are not needed for this login flow.

## 5. Start the app and create a workspace

```powershell
.\.venv\Scripts\python.exe run.py
```

Open **http://127.0.0.1:8000**. Create a workspace or sign in with an existing migrated account. Signup stores a normalized email and an Argon2 password hash in PostgreSQL. Login verifies that hash and creates the app's signed session.

Follow the [user guide](user_guide.md) for your first upload. Stop the server with `Ctrl+C`.

Demo seeding is disabled by default. Set `SEED_DEMO=true` only if you want the shared fictional development portfolio. Keep it disabled in production. Originals stay in private Supabase Storage, so a server restart does not need a local file cache.

## 6. Optional: move an older local installation

Skip this section for a new workspace. Use it only when an older local installation is the intended data source.

```mermaid
flowchart TD
    Stop[Stop application writes] --> Check[Run migration checks without copying]
    Check --> Clean{Files, checksums and IDs valid?}
    Clean -->|No| Fix[Resolve reported conflicts]
    Fix --> Check
    Clean -->|Yes| Apply[Run again with --apply]
    Apply --> Storage[Upload preserved originals]
    Storage --> Rows[Commit database rows in one transaction]
```

```powershell
.\.venv\Scripts\python.exe -m scripts.migrate_local_data
.\.venv\Scripts\python.exe -m scripts.migrate_local_data --apply
```

The first command only checks files, checksums and identifier collisions. The helper reads the source without changing it and preserves IDs, organizations, users/password hashes, analysis, audit history and originals.

The default source is the old project-owned PostgreSQL cluster. Add `--source sqlite` only when that SQLite installation is the intended source. Do not merge both sources blindly.

Matching rows and objects can be retried. Conflicting IDs stop the copy. If a copy stops after uploading objects but before committing rows, retry the same copy to reuse those objects. Ordinary app startup never selects either old local source.

## Verification

### 7. Run isolated tests

Install Chromium once, then run the suite:

```powershell
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe -m pytest
git diff --check
```

Default tests use temporary SQLite databases and local files, with external services mocked. They cover backend/security behavior and browser signup, login, logout, upload, document review, main pages and mobile navigation. They do not make paid model calls.

### 8. Optional: test live Supabase services

These checks create disposable schemas and synthetic storage objects, then clean them up. They do not change production tenant records. Use the intended test configuration.

```powershell
$env:CL_TEST_DATABASE='postgres'
$env:CL_TEST_CLOUD='1'
try {
    .\.venv\Scripts\python.exe -m pytest
} finally {
    Remove-Item Env:CL_TEST_DATABASE
    Remove-Item Env:CL_TEST_CLOUD
}
```

The live checks cover PostgreSQL, RLS, the audit trigger, Vault retrieval, private object access, PDF previews and reports. Passing these checks does not by itself prove that a real model request works. Record actual OCR or AI requests separately when testing them.

The optional `scripts.capture_screenshots` command needs a running app with demo seeding enabled. See [coverage](coverage.md) for verification limits.

## 9. Deploy to FastAPI Cloud

The linked application is **https://contractlens.fastapicloud.dev**. Use the existing app link when deploying.

```mermaid
flowchart TD
    Checks[Run appropriate tests] --> Migrations[Apply migrations to the intended database]
    Migrations --> Config[Set production environment variables]
    Config --> Deploy[Deploy the linked FastAPI Cloud app]
    Deploy --> Verify[Verify health, login, assets and HTTPS security]
```

Before deploying:

1. Apply migrations with the setup command from step 4.
2. Set `APP_ENV=production`, a strong persistent `APP_SECRET_KEY`, and `SEED_DEMO=false`.
3. Configure the Supabase URL, server storage key, bucket and model settings on the server. The native Supabase integration supplies encrypted `SUPABASE_DATABASE_URL`.
4. Keep `OPENAI_KEY_SOURCE=vault`; a second OpenAI key is not needed on the host.
5. Keep one application worker and a maximum of one hosting replica. The current executor and login throttle are local to one process.

The package declares `app.main:app`, includes templates/static assets and retains `fastapi[standard]` for the launcher. Install the tested dependencies from step 1, then use:

```powershell
.\.venv\Scripts\fastapi.exe login
.\.venv\Scripts\fastapi.exe deploy
```

After deployment, verify `/health`, login rendering, static assets and production security behavior over HTTPS. The documented hosting configuration allows scaling to zero with a maximum of one replica. Distributed jobs and shared throttling must be added before enabling multiple instances.

`.gitignore` and `.fastapicloudignore` keep secrets, local data and build/test outputs out of Git or deployment uploads as appropriate. The cloud ignore file also excludes documentation, source PDFs and prompt drafts. The local `.fastapicloud` app link stays out of Git. Database rows and original documents persist in Supabase independently of the app filesystem.

Review [security](security.md) before storing sensitive agreements.
