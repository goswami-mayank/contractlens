# How ContractLens works

Start with the [documentation guide](README.md) for the reading order. This page explains what happens behind the screens in the [user guide](user_guide.md).

## 1. See the main parts

FastAPI handles browser requests. Jinja2 builds the pages, and vanilla JavaScript calls the APIs. Chart.js is stored with the app, so charts do not need an external script service.

```mermaid
flowchart TD
    Browser[Browser] --> App[FastAPI: login, permissions, pages and APIs]
    App --> DB[Supabase PostgreSQL: records and evidence]
    App --> Storage[Private Supabase Storage: original files]
    Vault[Supabase Vault: OpenAI key] --> App
    App --> Worker[Background document worker]
    Worker --> DB
    Worker --> Storage
    Worker --> AI[OpenAI: configured AI and OCR tasks]
```

The browser accesses data through FastAPI. Database passwords, storage credentials and the OpenAI key stay on the server.

| File or folder | Responsibility |
| --- | --- |
| `app/main.py` | Routes, pages, startup checks and middleware |
| `app/config.py` | Settings and shared model configuration |
| `app/database.py` | Tables, relationships and database sessions |
| `app/security.py` | Passwords, sessions, roles and login throttling |
| `app/cloud.py`, `app/storage.py` | Vault access and private file storage |
| `app/services.py` | Uploads, processing jobs and comparisons |
| `app/processing.py`, `app/ocr.py` | Text extraction and scanned-page reading |
| `app/money.py`, `app/semantic_metadata.py` | Monetary values and their source evidence |
| `app/intelligence.py`, `app/context.py` | Risk analysis and limits on AI input |
| `app/retrieval.py`, `app/qa.py` | Search and source-backed answers |
| `app/templates/`, `app/static/` | HTML, CSS and JavaScript; no frontend build step |

## 2. Start the application

`run.py` starts Uvicorn with `app.main:app`. The server checks its dependencies before accepting work.

```mermaid
flowchart TD
    Start[Load server settings] --> DB[Check database and migration version]
    DB --> Storage[Check private document storage]
    Storage --> Vault[Read the named OpenAI key from Vault]
    Vault --> Ready[Serve application requests]
    DB --> Failure[Stop startup if a required check fails]
    Storage --> Failure
    Vault --> Failure
```

`SUPABASE_DATABASE_URL` takes priority over generic database settings. Supabase connections use TLS. Prepared statements are disabled to support the transaction pooler. There is no automatic local database fallback. SQLite and local files are only for isolated tests.

Vault is the default key source. The backend reads the named secret into memory. Using an environment key instead requires `OPENAI_KEY_SOURCE=env`.

## 3. Turn an upload into reviewable evidence

For example, a user uploads a supplier agreement. The app keeps the original file and builds searchable clauses and findings from it.

```mermaid
flowchart TD
    Upload[Upload a document] --> Validate[Check permission, type and size]
    Validate --> Save[Hash file and save an immutable version]
    Save --> Queue[Queue processing]
    Queue --> Extract[Extract pages and text]
    Extract --> Clauses[Split text into clauses]
    Clauses --> Metadata[Extract dates, parties and amounts]
    Metadata --> Analyze[Run risk and obligation checks]
    Analyze --> Evidence[Validate and save evidence]
    Evidence --> Review[Show results for human review]
    Extract --> Failed[Show processing failure and allow retry]
    Analyze --> Failed
```

Files get server-generated storage names. Hash checks are scoped to the organization, and versions have unique version numbers. Downloads, previews and processing read preserved objects from private storage without needing a local file cache.

| Format | How the source is referenced |
| --- | --- |
| PDF | Physical page numbers; low-text pages can use OCR |
| DOCX | Logical sections from paragraphs and tables |
| TXT | Logical sections, including form-feed breaks |
| XLSX | Worksheet references |
| Legacy DOC | Rejected with instructions to convert first |

OCR reads an image of a low-text PDF page through the OpenAI Responses API. It uses `OPENAI_MODEL_NAME`, unless `OCR_MODEL` overrides it. The model must support vision. OCR text remains marked for checking against the original image.

One background executor processes jobs. Failed jobs can be retried, and interrupted processing is requeued after a restart. Recovery reruns safe analysis steps using preserved extraction; it does not resume at an exact LangGraph checkpoint. Keep one application worker and at most one hosting replica.

## 4. Build findings without losing the source

The app first classifies and splits text using code rules. LangGraph coordinates checks for risks, missing policy clauses, obligations, interactions between clauses, optional AI review and evidence validation.

```mermaid
flowchart TD
    Clauses[Extracted clauses] --> Rules[Rule and policy checks]
    Clauses --> AI[Optional AI review of selected excerpts]
    Rules --> Validate[Check clause references and exact quotes]
    AI --> Validate
    Validate --> Findings[Save findings and run history]
    Findings --> Human[Reviewer records a separate decision]
```

AI output must follow a structured schema. Unsupported clause IDs or quotes are rejected. This checks the evidence, but a reviewer still needs to judge the interpretation. Run status, execution snapshots and prompt/schema versions are stored in PostgreSQL.

Financial extraction scans every page locally. It separates initial-term totals, maximums including extensions, recurring fees and insurance limits. It excludes explicit template pages and keeps conflicting totals available for review. The AI fallback can select an existing amount candidate; it cannot create a new amount. Inferred dollar-currency context is labelled separately. Evidence keeps the source amount and cents.

The app limits how much document text each AI task receives:

| Task | Default input limit |
| --- | --- |
| Financial metadata fallback | Up to two packets sharing 12,000 characters; configurable with `SEMANTIC_METADATA_MAX_CHARS` |
| Semantic risk review | Up to two topic-balanced packets sharing 24,000 document characters |
| Q&A | Up to 12,000 characters of relevant source excerpts |

Financial packets refine selected evidence, remove repeated page headings and record token usage. Clear totals need no AI call. Set `SEMANTIC_METADATA_ENABLED=false` to disable the financial fallback. These bounded reviews do not provide exhaustive AI coverage of every clause.

Findings are append-only and deduplicated by source, title and clause. A new policy can add findings during re-analysis; earlier findings remain visible. Reviewers can mark superseded findings not applicable. Human decisions never overwrite the original severity.

### How the risk score is calculated

Each finding gets a severity weight plus factors such as exposure, ambiguity and missing protection.

| Severity | Weight |
| --- | --- |
| Critical | 35 |
| High | 23 |
| Medium | 12 |
| Low | 4 |
| Informational | 0 |

The contract score adds the four largest finding factor totals, then caps the result at 100. It helps prioritize review; it is not a probability of legal harm. AI interpretation and human severity remain separate from this calculation.

## 5. Find answers and compare versions

```mermaid
flowchart TD
    Question[User asks a question] --> Scope[Select authorized latest-version clauses]
    Scope --> Rank[Rank relevant clauses]
    Rank --> Excerpts[Choose bounded source excerpts]
    Excerpts --> Answer[Build evidence answer and optional AI explanation]
    Answer --> Check[Validate quoted evidence before returning]
```

Search uses PostgreSQL full-text matching and expanded keyword matching without AI. Optional embedding search ranks authorized vectors and combines rankings using reciprocal-rank fusion. Current candidate limits are 1,000 lexical rows and 5,000 embedding rows. Larger deployments need search indexing and pagination improvements; there is no pgvector index today.

Comparison checks organization access, aligns clauses by category and text similarity, and shows word and number changes. It handles added and removed clauses. Risk impact text is a review prompt, not a final legal assessment. Contracts from separate organizations cannot be compared.

## 6. Keep records and history

PostgreSQL stores organizations, users, contracts, document versions, pages, clauses, findings, obligations, review decisions, analysis runs, execution logs, comparisons, audit logs, policies, chats and embeddings. Tables use UUIDs, foreign keys, timestamps, indexes and version constraints.

Some blueprint concepts share tables: review tasks use finding statuses; missing protections and conflicts are finding types; versions are document rows; roles live on users; metadata evidence uses structured JSON. The app does not implement all 39 proposed blueprint tables separately.

Migration `0002` installs the Vault extension and enables row-level security (RLS) without browser policies. The backend uses the owner or a deliberately configured backend role with suitable privileges and RLS bypass. FastAPI still checks organization and role access. A PostgreSQL trigger blocks audit-row changes.

Session tokens are created only on application routes. Static assets do not create session cookies, so parallel asset requests cannot overwrite login or logout cookie changes.

Continue with [security](security.md) for protections and [coverage](coverage.md) for current limits.
