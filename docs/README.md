# ContractLens documentation

ContractLens helps you upload agreements, read source-backed findings, compare versions and track obligations. Use these guides in order for a first walkthrough, or jump to the task you need.

```mermaid
flowchart TD
    Start[Start here] --> Setup[1. Set up and run the app]
    Setup --> User[2. Upload and review an agreement]
    User --> Architecture[3. Understand how processing works]
    Architecture --> Security[4. Understand data protection]
    Security --> Limits[5. Check features and limits]
```

| Step | Guide | What you will learn |
| --- | --- | --- |
| 1 | [Setup](setup.md) | Install, configure Supabase, start locally, test and deploy |
| 2 | [User guide](user_guide.md) | Follow a supplier agreement from upload through review and reporting |
| 3 | [Architecture](architecture.md) | Follow requests, document processing, AI evidence and stored history |
| 4 | [Security](security.md) | Understand login, permissions, private files and deployment responsibilities |
| 5 | [Coverage and limits](coverage.md) | Check supported features, missing capabilities and verification scope |

If the app is already running and you only need to review an agreement, start with the **user guide**. If you are maintaining the code, read **architecture** and **security** before making changes.

## Follow one agreement through the app

For example, your team receives a new supplier agreement:

1. Upload the file to your organization's workspace.
2. Wait for text extraction and analysis.
3. Check dates, amounts and findings against the original pages.
4. Record review decisions separately from the original findings.
5. Upload a revision and compare what changed.
6. Assign obligation owners, verify due dates and export a report.

AI interpretations and OCR text need human checking. The app supports review; internal approval does not sign or amend the agreement.

## Useful terms

| Term | Plain meaning |
| --- | --- |
| Workspace / organization | The group whose members can access its contracts |
| Clause | A section of an agreement dealing with a particular topic |
| Finding | An issue or missing protection flagged for review |
| Evidence | The source quote and page supporting an extracted value or finding |
| OCR | Reading text from an image, such as a scanned PDF page |
| Semantic review | AI interpretation of selected contract excerpts |
| Obligation | A commitment or notice requirement that someone needs to track |
| Version | A preserved upload of an agreement or its revision |
| Vault | Supabase's server-side store for secrets such as the OpenAI key |
| RLS | Database row-level security; the backend still checks organization and role access |

Return to the [project overview](../README.md) for the quick start and screenshots. Mermaid diagrams render in Markdown viewers that support Mermaid, including GitHub.
