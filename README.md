# ContractLens AI

A local contract intelligence app for uploading agreements, exploring clauses, reviewing risks, comparing versions, and tracking obligations. Includes 100 fictional demo contracts.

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

Set `OPENAI_API_KEY` and `OPENAI_MODEL` in `.env` for AI features. Scanned-PDF OCR uses **gpt-5-mini**. Native text extraction and demo exploration work without an API call.

```powershell
python run.py
```

Open **http://127.0.0.1:8000** and select **Explore demo workspace**, or create a private workspace. Stop the app with `Ctrl+C`.

The app uses configured PostgreSQL, an existing project-local PostgreSQL cluster, or SQLite for development. For native PostgreSQL setup and migrations, see [setup instructions](docs/setup.md).

## Tech stack

| Layer | Technology |
| --- | --- |
| Runtime & API | Python 3.11+ (3.12+ recommended), FastAPI, Uvicorn, Pydantic |
| Interface | Jinja2, HTML, CSS, vanilla JavaScript, Chart.js |
| Database | PostgreSQL, SQLAlchemy, psycopg, Alembic; SQLite development fallback |
| AI & OCR | OpenAI, LangChain, LangGraph; gpt-5-mini OCR |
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

The screenshot script checks demo login, comparison, mobile navigation, and browser JavaScript errors. API and security tests run separately with pytest.

Source folders are kept in their original layout. `.env`, `.venv`, local databases, uploads, logs, and caches are excluded from Git. See [architecture](docs/architecture.md), [security](docs/security.md), and [implementation limits](docs/coverage.md). AI interpretations require human legal review.
