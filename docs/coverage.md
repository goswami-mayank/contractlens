# Features, limits and verification

Use this page to understand what ContractLens supports and what still needs human review or further development. Start with the [user guide](user_guide.md) for the normal workflow, or the [documentation guide](README.md) for all guides.

## 1. Understand the supported journey

```mermaid
flowchart TD
    Login[Register or sign in] --> Upload[Upload an agreement]
    Upload --> Extract[Extract pages, clauses and metadata]
    Extract --> Analyze[Find risks, missing protections and obligations]
    Analyze --> Review[Check evidence and record human decisions]
    Review --> Compare[Compare revisions when needed]
    Compare --> Track[Track obligations and export reports]
```

These steps use stored database records and preserved originals. Demo contracts are fictional, but their findings use the same analysis pipeline.

## 2. Check document and analysis limits

| Area | Available now | Limit to keep in mind |
| --- | --- | --- |
| Upload | PDF, DOCX, TXT and XLSX; file checks, hashes and versions | Convert legacy DOC first; no antivirus connector |
| OCR | Reads low-text PDF pages with the configured shared model or OCR override | Requires vision support and provider access; text must be checked against the original; no guaranteed accuracy or confidence estimate |
| Metadata | Pattern-based fields with evidence, financial amount roles and bounded AI fallback | English-oriented patterns do not cover every date or entity format; a missing result does not prove a term is absent |
| Clauses | Configurable taxonomy of 50 categories, source offsets and pages | Complex unnumbered layouts and tables need better semantic extraction |
| Risk | Rule checks, capped factor score and optional AI findings with validated evidence | Does not detect every legal risk; policy and score controls are narrower than the enterprise blueprint |
| Conflicts | Checks interactions involving payment, liability, ownership, law, renewal/termination and retention | Meaning can depend on scope and context; reviewer or AI analysis may still be needed |
| Policies | Versioned organization checklists with contract-type and data context | Jurisdiction labels provide context; no verified statutory or jurisdiction-specific legal engine |

For example, a supplier agreement may contain both a payment cap and an insurance limit. Extraction tries to keep their roles separate. A reviewer should still inspect the cited text before treating either amount as the contract value.

## 3. Check workflow and platform limits

| Area | Available now | Further work |
| --- | --- | --- |
| Comparison | Aligns clauses and shows exact text and numeric changes | No preferred-position ranking, amendment-precedence engine or rendered redline export |
| Q&A | Authorized source search, optional AI explanation and stored conversations | UI history browsing and complex portfolio aggregate questions need extensions |
| Obligations | Commitment/notice patterns; editable owners, status and dates | No notification delivery or scheduled monitor; relative deadlines stay conditional |
| Review | Separate decisions, comments and severity; escalation, reopening and approval gate | No reviewer assignment, SLA engine, email approval or electronic signature |
| Analytics | Live inventory, values by currency, risks, departments, types, expirations and statuses | No currency conversion or invented financial exposure; review-duration metrics need assignment events |
| Security | Organization/role checks, RLS enabled, CSRF, session invalidation, escaping, private originals and audit trigger | No SSO/MFA/reset flows, per-contract matter access, malware scanner or application-level encryption; backend authorization remains essential |
| Retrieval | PostgreSQL full-text/keyword search and optional embedding ranking | No pgvector index; bounded candidate ranking needs scaling work |
| Jobs | Single background executor, history, snapshots, restart recovery and retries | No distributed job claims, exact graph-checkpoint resume or multi-worker guarantees |
| Deployment | Supabase persistence, migrations, packaging and linked FastAPI Cloud deployment flow | Keep one worker and at most one replica; broader load testing and deployment security review remain necessary |

See [architecture](architecture.md) for implementation details and [security](security.md) for operational protections.

## 4. Use demo scenarios as examples

The Demo Center has 25 synthetic scenarios with traceable review paths. Coverage is strongest for rule-based payment, liability, law and retention conflicts, renewal, broad indemnity, subcontracting and prompt-injection detection.

Qualitative drafting issues depend on configured patterns and optional AI review. A scenario label does not guarantee that every issue is detected. A missing extraction result does not prove contractual absence or legal noncompliance.

## 5. Read verification results with their scope

```mermaid
flowchart TD
    Change[Make a change] --> Isolated[Run relevant isolated tests]
    Isolated --> Browser[Check browser workflows when affected]
    Browser --> Live{Are live service checks needed?}
    Live -->|Yes| Cloud[Opt in to disposable Supabase checks]
    Live -->|No| Report[Record results and remaining limits]
    Cloud --> Report
    Model[If real AI or OCR is tested, record it separately] --> Report
```

| Check | What it can establish | What it does not establish |
| --- | --- | --- |
| Default pytest suite | Backend, security and document behavior with disposable test data and mocked services | Live Supabase connectivity or real model behavior |
| Chromium checks | The browser workflows exercised by those tests | Every browser, screen size or possible user journey |
| Opt-in live Supabase checks | Database, Vault and private storage integration using disposable schemas/objects | Real AI quality or exhaustive production readiness |
| Explicit live AI/OCR checks | Provider behavior for the synthetic inputs actually tested | Guaranteed correctness on other agreements |
| Screenshots | Visual appearance of captured screens; existing captures are in `docs/screenshots` | Current functional correctness or a complete regression pass |

Earlier project notes reported synthetic live OCR/Q&A checks, workspace/report/download HTTP checks and focused Chromium checks. Those are historical observations, not a current test result. Rerun the commands in [setup verification](setup.md#verification) and report the actual result for the change being reviewed. A fixed test count in documentation should not be treated as the current suite size.
