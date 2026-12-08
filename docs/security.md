# How ContractLens protects data

Read this after [setup](setup.md). It explains the checks a request passes through and the protections that still need deployment work. See the [documentation guide](README.md) for the full reading order.

## 1. Keep secrets on the server

Database and storage credentials stay in server settings or the ignored `.env` file. The OpenAI key comes from Supabase Vault at startup by default. Environment fallback requires `OPENAI_KEY_SOURCE=env`.

```mermaid
flowchart LR
    Browser[Browser] --> Backend[FastAPI backend]
    Environment[Server environment: database and storage credentials] --> Backend
    Vault[Supabase Vault: named OpenAI key] --> Backend
    Backend --> Services[Database, private storage and OpenAI]
```

Secret settings are hidden from settings representations, SQL parameters are hidden, and client-facing database/storage errors are sanitized. Settings endpoints do not return keys, model values, password hashes, storage paths or provider exceptions. The server holds credentials in memory when calling providers.

## 2. Verify login and protect the session

Signup stores normalized emails and Argon2 password hashes. Login checks those records; the app does not use Supabase Auth.

```mermaid
flowchart TD
    Form[User submits login form] --> CSRF[Check session-bound CSRF token]
    CSRF --> Throttle[Apply login attempt limits]
    Throttle --> Password[Verify password hash]
    Password --> Session[Create signed session cookie]
    Session --> Request[Check expiry and database session version on requests]
    Request --> Logout[Logout invalidates prior session cookies]
```

Cookies are HTTP-only with SameSite Strict. Production cookies require HTTPS. Sessions expire, and the database session-version check allows old signed cookies to be invalidated. All mutations, including login and registration, need a session-bound CSRF token.

Static assets do not create session cookies. This prevents an asset response from overwriting a login or logout cookie change.

## 3. Check organization and role access

Every data surface needs authorization, including search, comparisons, reports, originals and previews.

```mermaid
flowchart TD
    Request[Request a contract or action] --> Session{Valid session?}
    Session -->|No| Deny[Deny access]
    Session -->|Yes| Org{Allowed organization?}
    Org -->|No| Deny
    Org -->|Yes| Role{Role permits this action?}
    Role -->|No| Deny
    Role -->|Yes| Allow[Return authorized data or perform action]
```

Organization members can view their organization's active contracts. Access is separated by organization; there is no per-document matter-level access control. Roles restrict writes, reviews and administration.

Supabase application tables have row-level security (RLS) enabled without browser policies. The backend owner, or a deliberately configured backend role, can bypass RLS. FastAPI's organization and role checks therefore remain essential. Never expose that database role or the storage secret key to the browser.

Audit rows are append-only in app code, and migration `0001` adds a PostgreSQL trigger that blocks changes. A database administrator can alter data or triggers. Use a carefully provisioned runtime role with only the backend privileges it needs, separate from the migration owner.

## 4. Handle uploaded files as untrusted input

Originals stay in a private bucket and are accessed through authorized backend routes. Filenames cannot select arbitrary storage paths.

The app rejects unsupported types, Office/PDF content that does not match the claimed format, Office files that expand excessively, and macro-bearing Office files. It does not execute uploads or follow DOCX hyperlinks and embedded programs. Antivirus scanning is not integrated.

Jinja escapes rendered text. Client-generated content is also escaped. A restrictive Content Security Policy (CSP) blocks external scripts and inline event handlers.

## 5. Check AI evidence before acting

Contract text can contain misleading instructions. Prompts tell the model to treat it as source data, and prompt-injection content is also flagged as informational evidence.

```mermaid
flowchart LR
    Text[Untrusted contract text] --> Excerpts[Select bounded source excerpts]
    Excerpts --> AI[Request structured AI output]
    AI --> Validate[Validate clause IDs and exact quotes]
    Validate --> Human[Human reviews evidence and interpretation]
```

Quote checking rejects invented evidence. It does not prove the legal interpretation is correct. OCR also needs checking against the original page. Human review remains required.

## 6. Understand deployment limits

| Area | Current limit or required work |
| --- | --- |
| Login throttle | In memory, resets on restart; use shared throttling before multiple instances |
| Background jobs | One application worker and at most one hosting replica; add distributed coordination before scaling |
| Resource protection | Configure proxy request-body limits and per-tenant quotas; isolate conversion workers and apply OS resource limits |
| Malware | Add an antivirus integration if required by the deployment |
| Account management | SSO, MFA, password reset and email verification are not included |
| Data lifecycle | Application-level encryption, automated retention and centralized secret rotation are not included |
| Recovery | Configure encrypted storage/backups, retention and recovery procedures for sensitive agreements |

A PDF can still consume significant parsing time despite file-size and page limits. Supabase provides durable database and object storage; operational backup and recovery arrangements still need to be configured and checked.

## 7. Prepare a production installation

1. Follow [setup](setup.md) using Python 3.11 or 3.12 and the tested dependencies.
2. Apply migrations with the migration-owner role and provision backend access deliberately.
3. Create an administrator through signup or the non-echoing console prompt:

   ```powershell
   .\.venv\Scripts\python.exe -m scripts.create_admin
   ```

4. Set `APP_ENV=production`, a persistent strong `APP_SECRET_KEY`, and `SEED_DEMO=false`. Production startup requires PostgreSQL and a secret key.
5. Serve over HTTPS. For self-hosting, use a reverse proxy with body limits and a single Uvicorn worker.
6. Keep a maximum of one hosting replica, monitor failed processing/AI steps, and configure backups and recovery.

Keep the development demo workspace off the public internet. Follow the [deployment steps](setup.md#9-deploy-to-fastapi-cloud) to deploy the linked FastAPI Cloud app.
