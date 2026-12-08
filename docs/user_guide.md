# Use ContractLens step by step

This guide follows one example: upload a supplier agreement, check its findings, record review decisions, then track its obligations. For installation, see [setup](setup.md). For all guides, see the [documentation guide](README.md).

```mermaid
flowchart TD
    Login[Sign in to your workspace] --> Upload[Upload the agreement]
    Upload --> Process[Wait for processing]
    Process --> Source[Check source pages and metadata]
    Source --> Risks[Review findings]
    Risks --> Decisions[Record decisions]
    Decisions --> Obligations[Track obligations]
    Obligations --> Export[Export reports]
```

## 1. Open your workspace

Open the hosted app at **https://contractlens.fastapicloud.dev**, or **http://127.0.0.1:8000** if you are running it locally. Sign in or create a private organization workspace. A new workspace starts empty.

The demo is available only when demo seeding is enabled. It contains fictional contracts for practice. Keep demo seeding disabled in production.

## 2. Upload the agreement

1. Choose **Upload documents**.
2. Choose or drop up to ten PDF, DOCX, TXT or XLSX files.
3. Select the owning department.
4. Enable semantic review if you want AI to inspect selected clauses and the server has model access configured.
5. Submit the files and watch their processing status.

Convert legacy DOC files before uploading. Scanned PDFs can use OCR when native text extraction finds too little text. OCR requires provider access and a vision-capable model. It uses the server's shared model unless an OCR override is configured.

If processing fails, read the status and retry after the cause is fixed. A completed upload still needs a source and evidence check.

## 3. Check the source and extracted details

Open the contract and use the document tab to view source pages. PDF previews come from the original file. Other formats show extracted logical sections or worksheets.

1. Expand the clause inspector.
2. Search for a clause, such as payment or termination.
3. Follow its source link to the supporting page.
4. Check OCR text against the original page image where OCR was used.
5. Open **Metadata** and inspect extracted values and their evidence.

For example, check whether an amount is the initial contract value, a maximum including extensions, or an insurance limit. A missing extraction result does not prove the agreement has no such term.

You can edit the title, department, classification and workflow status. A manual classification override survives later analysis.

## 4. Review findings and record decisions

Open **Risk findings**. Each finding can show source quotes, related conflicts, score factors, proposed mitigation and review status. Missing-clause findings come from internal policy checks; they do not invent a source quote for absent text.

```mermaid
flowchart TD
    Finding[Open a finding] --> Source[Read its evidence in context]
    Source --> Decide[Choose a review decision and add a note]
    Decide --> Save[Save decision and audit event]
    Save --> Pending{Any pending or escalated findings?}
    Pending -->|Yes| Continue[Continue review or reopen a finding]
    Continue --> Finding
    Pending -->|No| Approval[Contract review can pass the approval gate]
```

A reviewer can accept, reject, escalate, mark not applicable or reopen a finding. The decision is stored separately, so the original severity remains visible even when the reviewer chooses a different classification.

Approval is blocked while pending or escalated findings remain. Internal review approval does not sign or amend the agreement. AI findings and suggested mitigations need human legal review.

## 5. Add a revision and compare changes

Use **Versions & analysis** to inspect originals and processing steps. Its upload link lets you attach a new file as the next version of the same contract. You can also supply the contract ID when uploading one file as a new version.

```mermaid
flowchart LR
    Original[Existing agreement] --> Revision[Upload the next version]
    Revision --> Compare[Choose two versions in Compare contracts]
    Compare --> Changes[Read clause, word and number changes]
    Changes --> Review[Review the commercial effect]
```

You can compare two versions or separate agreements in your organization. The comparison shows before/after text, additions, deletions and changed numbers. Its commercial prompts help direct review; they are not final legal conclusions.

## 6. Track obligations

In **Obligations**, assign an owner, record a verified due date and update the status.

For example, a notice deadline may depend on the expiry date. A relative deadline remains conditional until its trigger is known. Check dates again when an amendment or termination changes the trigger. The app does not send scheduled obligation notifications.

## 7. Ask questions with source evidence

Use **AI assistant** for a question about one agreement or your authorized portfolio. For example: "What notice is required to end this agreement?"

Default results quote matching provisions. Optional AI explanation uses only retrieved evidence and checks exact quotes. If supporting evidence cannot be found, the answer says so. Read the cited source before acting.

The current UI starts a new conversation after reload. Stored conversation history is available through the API.

## 8. Export and administer

Export portfolio, risk and obligation reports as PDF, CSV, XLSX or DOCX. Contract reports include metadata and source-backed findings. Spreadsheet exports escape values that could otherwise be treated as formulas.

Legal or organization administrators can create new versions of the expected-clause policy. Organization administrators can add members and assign roles. Jurisdiction profiles provide context; they do not supply a verified legal compliance engine.

When demo data is enabled, the Demo Center provides 25 synthetic scenarios, PDF/DOCX samples and links to stored agreements. For a version comparison scenario, use the agreement's version history. Generated samples are explicitly marked as simulated contracts, not legal agreements.

See [coverage and limits](coverage.md) before relying on a feature for a new workflow.
