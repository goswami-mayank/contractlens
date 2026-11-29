# ContractLens AI

A contract intelligence app backed by Supabase PostgreSQL, private Storage, and Vault for uploading agreements, exploring clauses, reviewing risks, comparing versions, and tracking obligations. Includes 100 fictional demo contracts.

Live application: **https://contractlens.fastapicloud.dev**. Hosting uses the existing Supabase project, private document bucket, and Vault secret.

## Run locally

From the `contractlens` root directory, use PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.lock.txt
```

For a fresh clone, create the environment file without replacing an existing one:

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

Set `SUPABASE_DATABASE_URL`, `SUPABASE_URL`, and `SUPABASE_SECRET_KEY` in `.env`. Store the OpenAI key in Supabase Vault under `OPENAI_API_KEY`, and set `OPENAI_MODEL_NAME` in `.env`. Run `python -m scripts.setup_supabase` once to apply migrations, install `supabase_vault`, and create the private document bucket. The default credential source is Vault; `OPENAI_KEY_SOURCE=env` explicitly selects the environment fallback. Analysis, metadata extraction, Q&A and scanned-PDF OCR share `OPENAI_MODEL_NAME`. Set `OCR_MODEL` only to override the OCR model; OCR needs vision support. The model name is not a secret and stays in the environment. Native text extraction and demo exploration work without an API call.

Financial extraction distinguishes contract totals, maximums, extension terms and sample forms, with exact source evidence and cents. Unclear monetary fields use bounded semantic excerpts instead of full-document prompts. Set `SEMANTIC_METADATA_ENABLED=false` to disable that fallback, or adjust its total input bound with `SEMANTIC_METADATA_MAX_CHARS` (default 12,000). Risk review is capped at two topic-balanced packets; Q&A uses relevant source excerpts.

```powershell
python run.py
```

Open **http://127.0.0.1:8000** and create a private workspace. Signup stores a normalized email and Argon2 password hash in Supabase PostgreSQL; login uses the same records and the existing signed-session authentication. Supabase Auth is not used. Demo seeding is disabled by default; enable `SEED_DEMO=true` only when you want the shared fictional portfolio. Stop the app with `Ctrl+C`.

The app requires an explicit PostgreSQL connection and never starts or selects a project-local database. SQLite and local upload storage are reserved for isolated tests. See [Supabase setup and later FastAPI Cloud deployment](docs/setup.md).

## Tech stack

| Layer | Technology |
| --- | --- |
| Runtime & API | Python 3.11+ (3.12+ recommended), FastAPI, Uvicorn, Pydantic |
| Interface | Jinja2, HTML, CSS, vanilla JavaScript, Chart.js |
| Database | Supabase PostgreSQL, SQLAlchemy, psycopg, Alembic; private Supabase Storage and Vault |
| AI & OCR | OpenAI, LangChain, LangGraph; configurable vision OCR |
| Documents & exports | PyMuPDF, python-docx, openpyxl, ReportLab |
| Testing | pytest, HTTPX, Playwright |

## Screenshots

Captured from the running demo with Playwright Chromium.

### Portfolio dashboard
![Portfolio dashboard](docs/screenshots/dashboard.png)

### Contract library
![Contract library](docs/screenshots/contract-library.png)

### Document and clause review
![Document and clause review](docs/screenshots/contract-review.png)

### Risk register
![Risk register](docs/screenshots/risk-register.png)

### Version comparison
![Version comparison](docs/screenshots/comparison.png)

## Verify

With the app running, capture fresh screenshots:

```powershell
python -m pytest
python -m playwright install chromium
python -m scripts.capture_screenshots
```

The screenshot script requires demo seeding. Pytest also checks browser signup/login/logout, upload, document review, all main screens, and mobile navigation. Live Supabase checks require explicit opt-in; see [verification](docs/setup.md#verification).

Source folders are kept in their original layout. `.env`, `.venv`, local databases, uploads, logs, and caches are excluded from Git. See [architecture](docs/architecture.md), [security](docs/security.md), and [implementation limits](docs/coverage.md). AI interpretations require human legal review.
