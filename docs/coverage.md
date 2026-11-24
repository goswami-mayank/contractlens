# Implementation coverage and verification limits

The platform integrates the core definition-of-done journey: login/registration, upload, extraction, clauses, deterministic risk and missing-protection checks, cross-clause interaction, comparisons, obligations, source-backed Q&A, separate human decisions, audit events, reports and real database metrics. It runs locally with PostgreSQL, FastAPI, Jinja2 and vanilla JavaScript. Demo artifacts are fictional and their findings are derived by the same analysis pipeline.

| Area | Implemented | Further work / qualification |
|---|---|---|
| Ingestion | PDF, DOCX, TXT, XLSX; versions/checksums/validation | Legacy DOC requires external conversion; no antivirus connector |
| OCR | GPT-5-mini per low-text PDF page; visible original preview | OCR output needs verification; no guaranteed character accuracy or OCR confidence estimate |
| Metadata | Explicit field patterns with evidence and NOT_FOUND | English-oriented patterns do not cover all natural-language date/entity forms |
| Clauses | 50-category configurable code taxonomy, exact offsets/pages | Complex unnumbered layouts/tables need semantic extraction improvements |
| Risk | Deterministic patterns, capped factor score, optional validated AI findings | Not an exhaustive legal risk detector; policy/score configuration is narrower than the enterprise blueprint |
| Conflicts | Payment, liability, ownership, law, renewal/termination and retention interactions | Scope-sensitive reasoning still needs reviewer or semantic analysis |
| Policies | Versioned organizational checklist, contract-type/data context | Jurisdiction labels are context; no verified statutory rules or jurisdiction-dependent legal engine |
| Comparison | Structural alignment, exact changes, changed numeric terms | No automatic preferred-position ranking, cross-document amendment precedence or rendered redline export |
| Q&A | Authorized evidence search, optional AI synthesis, persisted conversations | UI history browsing and complex portfolio aggregate questions remain API/product extensions |
| Obligations | Express commitment/notice patterns, owners/status/date editing | No notification delivery or scheduled monitor; non-renewal relative dates remain conditional |
| Review | Separate decisions/comments/severity, escalation, reopen/approval gate | No reviewer assignment, SLA engine, email approval or electronic signature |
| Analytics | Live inventory, values by currency, risk, departments, types, expirations/statuses | No currency conversion or invented financial exposure; review-duration analytics need assignment events |
| Security | Tenant-filtered queries, role gates, CSRF, session invalidation, escaping, private files, immutable audit trigger | No RLS, SSO/MFA/reset flows, per-contract matters, malware scanner or application encryption |
| Retrieval | PostgreSQL full-text/lexical matching; optional JSON-vector fusion | No pgvector index; bounded local candidate ranking requires scaling work |
| Jobs | Single background worker, status/history/snapshots, restart/retry/idempotency | No distributed claims, true graph-checkpoint resume or multi-worker guarantees |
| Production | Migrations, environment setup, native PostgreSQL, documentation | Broader end-to-end/load testing and a deployment security review are outstanding |

All 25 scenarios have concrete synthetic contracts and traceable review paths. Scenario specificity is strongest for deterministic payment/liability/law/retention conflicts, renewal, broad indemnity, subcontracting and prompt-injection detection. Qualitative drafting issues rely on configured pattern coverage and optional AI review; scenario labels are not a guarantee that every issue will be detected. The system does not claim that a missing extractor result proves contractual absence or legal noncompliance.

Live OCR integration and evidence-backed answer synthesis were tested with synthetic source material. The automated suite has 37 tests passing on both SQLite and isolated PostgreSQL schemas. Live HTTP checks passed for all 14 workspace pages, contract detail, 12 report format combinations and six PDF/DOCX scenario downloads. Playwright Chromium subsequently verified demo login, five screenshot views, version comparison, mobile navigation and absence of JavaScript errors. Captures are in `docs/screenshots`; this is focused browser verification rather than exhaustive end-to-end coverage.
