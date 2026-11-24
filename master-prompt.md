
# MASTER ENGINEERING PROMPT

# CONTRACTLENS AI

## Production-Grade AI-Powered Contract Intelligence & Risk Management Platform

---

# ROLE AND RESPONSIBILITY

Act as a Principal Software Architect, Senior Python Engineer, AI/LLM Engineer, LegalTech Product Architect, Database Engineer, Security Engineer, UI/UX Designer, and QA Automation Engineer.

Your task is to build a complete, production-oriented application named ContractLens AI.

You are responsible for:

- System architecture.
- Backend engineering.
- Frontend engineering.
- Database design.
- AI agent development.
- Contract document ingestion.
- OCR and document intelligence.
- Legal clause extraction.
- Contract risk assessment.
- Contract comparison.
- Obligation management.
- Review and approval workflows.
- Auditability.
- Testing.
- Deployment documentation.

Do not build a static dashboard or a chatbot wrapper.

Build a working, modular, secure, evidence-driven contract intelligence platform.

Inspect the existing repository before creating or modifying files. Preserve useful existing implementations.

Do not stop after writing an implementation plan. Implement, test, debug, and integrate the complete application.

# 1. PRODUCT VISION

ContractLens AI is an AI-powered enterprise contract intelligence platform that helps organizations understand, review, compare, validate, and monitor contractual agreements.

The platform should convert unstructured legal documents into structured, searchable, explainable and actionable contract intelligence.

It should help legal teams, procurement teams, compliance departments, finance teams, HR departments, and business operations teams.

The application must support the following capabilities:

1. Contract ingestion.
2. Document classification.
3. OCR and text extraction.
4. Clause identification.
5. Clause classification.
6. Contract metadata extraction.
7. Risk identification.
8. Risk severity assessment.
9. Cross-clause inconsistency detection.
10. Missing clause detection.
11. Contract version comparison.
12. Contract-to-contract comparison.
13. Obligation extraction.
14. Important date extraction.
15. Renewal and termination tracking.
16. Regulatory and policy compliance checks.
17. Contract Q&A.
18. Evidence-backed AI explanations.
19. Human legal review.
20. Contract approval workflows.
21. Audit trail.
22. Downloadable reports.

The platform must distinguish:

- What the contract explicitly states.
- What the AI infers.
- What the system identifies as potentially risky.
- What requires professional legal review.

It must never represent AI-generated interpretations as definitive legal advice.

# 2. TECHNOLOGY STACK

Use this exact technology stack unless a technical limitation requires an explicitly documented alternative.

## Backend

- Python 3.12+
- FastAPI
- Uvicorn
- Pydantic v2
- SQLAlchemy 2.x
- psycopg 3
- Alembic
- Jinja2
- Starlette session middleware where appropriate.

## Frontend

Use server-rendered Jinja2 templates with vanilla HTML, CSS and JavaScript.

STRICT FRONTEND REQUIREMENTS:

- HTML5.
- CSS3.
- Vanilla JavaScript.
- Jinja2 templates.
- Fetch API.
- Native browser APIs.
- Chart.js for analytics.
- No React.
- No Next.js.
- No Vue.
- No Angular.
- No Tailwind dependency.
- No frontend build framework.
- No TypeScript requirement.
- No unnecessary JavaScript framework.

Use reusable Jinja2 layouts, partials, macros and components.

Implement clean separation between templates, static assets and backend logic.

## AI and Agent Orchestration

- LangGraph.
- LangChain OpenAI integration.
- OpenAI Chat Models.
- Structured outputs.
- Pydantic response schemas.
- Tool calling.
- Stateful agent workflows.
- Human-in-the-loop review.

Use OpenAI API credentials from environment variables.

Do not use Ollama.

Do not hardcode model names throughout the codebase.

## Document Processing

- PyMuPDF.
- pypdf.
- python-docx.
- openpyxl.
- pandas.
- python-multipart.
- Pillow.
- pytesseract.
- ReportLab.

Use OCR only when required.

Preserve original document files.

## Search and Retrieval

- PostgreSQL.
- PostgreSQL full-text search.
- pgvector where available and useful.
- Embedding-based retrieval.
- Metadata filtering.
- Hybrid retrieval.

Implement a retrieval abstraction so the application can work without vector search as well.

## Testing

- pytest.
- pytest-asyncio.
- FastAPI TestClient or HTTPX.
- Database integration tests.
- Playwright for browser-based UI tests where available.

## Infrastructure

- Native local PostgreSQL.
- No Docker dependency.
- No Redis dependency for the initial implementation.
- Background processing through a modular job execution interface.
- Local file storage for development.
- Storage abstraction for future S3-compatible storage.

# 3. PRODUCT MODULES

Build the following independent but integrated modules.

## MODULE A: EXECUTIVE DASHBOARD

Provide a centralized view of the organization's contract portfolio.

Display:

- Total contracts uploaded.
- Active contracts.
- Pending reviews.
- Contracts under negotiation.
- Expired contracts.
- Contracts expiring within 30 days.
- Contracts expiring within 60 days.
- High-risk contracts.
- Critical-risk contracts.
- Total identified financial exposure, where quantifiable.
- Outstanding obligations.
- Average review time.
- Risk distribution by contract type.
- Contract distribution by department.
- Review workload by status.

Charts:

1. Contract volume over time.
2. Risk severity distribution.
3. Contract types distribution.
4. Expiration timeline.
5. Department-wise contract portfolio.
6. Risk categories by contract type.
7. Pending reviews by reviewer.
8. Obligation status distribution.

All dashboard metrics must come from actual database queries.

Do not hardcode dashboard values.

Add date filters and organizational filters.

## MODULE B: CONTRACT INGESTION AND DOCUMENT MANAGEMENT

Support these file formats:

- PDF.
- DOCX.
- DOC where supported by an available converter.
- TXT.
- XLSX for contract schedules and financial appendices.

Features:

- Single document upload.
- Multiple document upload.
- Drag-and-drop upload.
- Document preview.
- Upload progress.
- Document classification.
- Metadata extraction.
- Processing status.
- Extraction confidence.
- Document versioning.
- Duplicate detection.
- Document download.
- Document archival.

Each uploaded document must have:

- Contract ID.
- Document ID.
- File name.
- MIME type.
- File size.
- File checksum.
- Upload date.
- Uploaded by.
- Document version.
- Processing status.
- Document category.
- Extracted text reference.
- Storage reference.

Implement SHA-256 checksums for duplicate identification.

Support document processing states:

UPLOADED
VALIDATING
QUEUED
PROCESSING
EXTRACTED
ANALYZING
COMPLETED
FAILED
NEEDS_REVIEW

Provide clear error messages for corrupted, encrypted, oversized and unsupported files.

Do not execute macros or embedded document scripts.

## MODULE C: DOCUMENT INTELLIGENCE ENGINE

Build an ingestion pipeline.

Workflow:

UPLOAD
  |
  v
FILE VALIDATION
  |
  v
DOCUMENT TYPE DETECTION
  |
  v
TEXT EXTRACTION
  |
  v
OCR IF REQUIRED
  |
  v
PAGE AND SECTION SEGMENTATION
  |
  v
METADATA EXTRACTION
  |
  v
CLAUSE IDENTIFICATION
  |
  v
STRUCTURED STORAGE

Extract the following contract metadata:

- Contract title.
- Contract identifier.
- Contract type.
- Contract category.
- Agreement date.
- Effective date.
- Expiration date.
- Execution date.
- Renewal date.
- Governing law.
- Jurisdiction.
- Contract currency.
- Contract value.
- Payment terms.
- Buyer or first party.
- Seller or second party.
- Legal entities.
- Registered business names as written in the document.
- Signatories as written in the document.
- Notice addresses.
- Confidentiality classification.
- Amendment references.
- Related agreement references.

Never invent missing values.

For missing information, return:

- Extracted value: null.
- Extraction status: NOT_FOUND.
- Reason: explicit explanation.

All extracted fields must retain their source page and evidence text.

## MODULE D: CONTRACT TYPE CLASSIFICATION

Support the following categories.

COMMERCIAL:

- Master Service Agreement (MSA).
- Service Level Agreement (SLA).
- Statement of Work (SOW).
- Software License Agreement.
- SaaS Agreement.
- Vendor Agreement.
- Supplier Agreement.
- Purchase Agreement.
- Distribution Agreement.
- Reseller Agreement.
- Partnership Agreement.
- Joint Venture Agreement.
- Non-Disclosure Agreement (NDA).
- Memorandum of Understanding (MOU).
- Consulting Agreement.
- Maintenance Agreement.
- Outsourcing Agreement.

EMPLOYMENT AND HR:

- Employment Agreement.
- Independent Contractor Agreement.
- Non-Compete Agreement.
- Employee Confidentiality Agreement.
- Separation Agreement.

FINANCIAL:

- Loan Agreement.
- Credit Agreement.
- Guarantee Agreement.
- Lease Agreement.
- Investment Agreement.

CORPORATE AND LEGAL:

- Shareholders Agreement.
- Merger Agreement.
- Asset Purchase Agreement.
- Licensing Agreement.
- Intellectual Property Assignment Agreement.
- Data Processing Agreement (DPA).

OTHER:

- Insurance Agreement.
- Real Estate Agreement.
- Construction Agreement.
- Franchise Agreement.
- Amendment.
- Addendum.
- Contract Schedule.

Allow users to override the detected document category.

# 4. CLAUSE INTELLIGENCE ENGINE

This is one of the most important modules.

Identify and extract contractual clauses with exact supporting evidence.

Create a configurable clause taxonomy.

## 4.1 Clause categories

1. Definitions.
2. Scope of Work.
3. Deliverables.
4. Pricing and Fees.
5. Payment Terms.
6. Taxes.
7. Late Payment.
8. Term.
9. Renewal.
10. Termination for Convenience.
11. Termination for Cause.
12. Termination for Insolvency.
13. Confidentiality.
14. Non-Disclosure.
15. Intellectual Property Ownership.
16. Intellectual Property Licensing.
17. Data Protection.
18. Data Processing.
19. Information Security.
20. Audit Rights.
21. Indemnification.
22. Limitation of Liability.
23. Insurance.
24. Warranty.
25. Disclaimer.
26. Service Levels.
27. Service Credits.
28. Force Majeure.
29. Dispute Resolution.
30. Arbitration.
31. Governing Law.
32. Jurisdiction.
33. Assignment.
34. Subcontracting.
35. Exclusivity.
36. Non-Solicitation.
37. Non-Competition.
38. Change Control.
39. Business Continuity.
40. Disaster Recovery.
41. Compliance with Laws.
42. Regulatory Obligations.
43. Record Retention.
44. Publicity.
45. Notices.
46. Survival.
47. Severability.
48. Entire Agreement.
49. Amendment.
50. Order of Precedence.

## 4.2 Clause extraction schema

For every extracted clause, store:

- Clause ID.
- Contract ID.
- Clause category.
- Clause title.
- Clause number.
- Original clause text.
- Normalized clause summary.
- Page number.
- Section number.
- Start character offset.
- End character offset.
- Extraction confidence.
- Extraction method.
- Evidence reference.
- Extraction timestamp.

Preserve the original contractual text without modifying it.

The normalized summary must be stored separately.

## 4.3 Clause-level semantic analysis

For every clause, analyze:

- Purpose.
- Parties affected.
- Rights granted.
- Obligations imposed.
- Conditions.
- Exceptions.
- Time periods.
- Monetary limits.
- Termination triggers.
- Cross-references.
- Dependencies.
- Ambiguous wording.
- Unusual obligations.
- Potential business impact.

The AI must identify the difference between:

- Express contractual obligation.
- Implied interpretation.
- Missing contractual protection.
- Ambiguous drafting.
- Potentially conflicting language.

# 5. CONTRACT RISK ASSESSMENT ENGINE

Build a configurable, multi-dimensional risk assessment engine.

Do not rely on an LLM-generated risk score alone.

Combine:

1. Deterministic rules.
2. Clause classification.
3. Risk policies.
4. AI semantic interpretation.
5. Cross-clause analysis.
6. Human review.

## 5.1 Risk categories

A. FINANCIAL RISK

- Unlimited payment obligations.
- Unclear payment deadlines.
- Uncapped late-payment penalties.
- Unilateral price increases.
- Unexpected recurring charges.
- Unclear taxes and duties.
- Excessive minimum commitments.
- Unclear reimbursement obligations.
- Unfavorable currency provisions.

B. LIABILITY RISK

- Unlimited liability.
- Unilateral indemnification.
- Broad indemnification obligations.
- Missing liability caps.
- Inadequate consequential loss exclusions.
- Asymmetric liability provisions.
- Broad third-party claims exposure.

C. TERMINATION RISK

- No termination for convenience.
- Unreasonable notice periods.
- Automatic renewal without adequate notice.
- Termination penalties.
- Unclear post-termination obligations.
- Unbalanced termination rights.
- Missing transition assistance.

D. DATA PRIVACY AND SECURITY RISK

- Missing data processing provisions.
- Unclear data ownership.
- Missing security obligations.
- Unclear breach notification timelines.
- Unrestricted subcontractor access.
- Missing audit rights.
- Unclear data retention and deletion.
- Unclear international data transfer provisions.

E. INTELLECTUAL PROPERTY RISK

- Unclear ownership of deliverables.
- Broad vendor IP rights.
- Missing license restrictions.
- Unclear background IP ownership.
- Missing IP infringement indemnity.
- Unrestricted use of customer data.

F. OPERATIONAL RISK

- Missing SLAs.
- Undefined deliverables.
- Unclear acceptance criteria.
- No service continuity commitments.
- Missing disaster recovery provisions.
- Unclear escalation procedures.
- Missing performance remedies.

G. COMPLIANCE RISK

- Missing regulatory obligations.
- Inadequate audit rights.
- Unclear record retention.
- Unclear sanctions and compliance representations.
- Missing industry-specific controls.

H. LEGAL AND GOVERNANCE RISK

- Unclear governing law.
- Ambiguous jurisdiction.
- Conflicting dispute resolution provisions.
- Unclear amendment requirements.
- Conflicting contractual definitions.
- Unclear precedence between documents.

## 5.2 Risk severity

Implement four levels:

CRITICAL
HIGH
MEDIUM
LOW

Provide an additional INFORMATIONAL classification.

For every risk, return:

- Risk ID.
- Contract ID.
- Clause ID.
- Risk category.
- Risk title.
- Severity.
- Risk description.
- Contractual evidence.
- Page number.
- Financial impact where quantifiable.
- Likelihood assessment.
- Business impact.
- Recommended mitigation.
- Suggested negotiation position.
- Confidence score.
- Review status.

## 5.3 Explainable risk scoring

Build a configurable scoring framework.

For example:

Risk Score =
Weighted Severity

+ Exposure Factor
+ Obligation Asymmetry
+ Missing Protection Factor
+ Ambiguity Factor

Normalize the score to 0–100.

Define score bands in configuration.

Do not present the score as an objective legal probability.

Show exactly which factors contributed to the score.

Keep:

- Rule-based score.
- AI assessment.
- Final human-reviewed risk classification.

as separate fields.

# 6. CROSS-CLAUSE VALIDATION ENGINE

This should be a key differentiator.

The system must identify contradictions and dependencies between clauses.

Examples:

SCENARIO 1: LIABILITY CAP CONFLICT

Clause 12:
Total liability is limited to fees paid during the preceding 12 months.

Clause 18:
Supplier has unlimited liability for all claims.

Expected result:
Potential inconsistency between general liability limitations and separate liability obligations.

SCENARIO 2: TERMINATION AND RENEWAL CONFLICT

Clause 4:
Agreement renews automatically for another 24 months.

Clause 15:
Either party may terminate with 30 days' notice.

Expected result:
Clarify how general termination rights interact with automatic renewal.

SCENARIO 3: DATA RETENTION CONFLICT

Clause 8:
Customer data must be deleted within 30 days after termination.

Clause 21:
Supplier may retain all records indefinitely.

Expected result:
Potential conflict requiring clarification of scope and exceptions.

SCENARIO 4: PAYMENT TERM CONFLICT

Clause 6:
Invoices payable within 30 days.

Clause 11:
Payment due within 60 days.

Expected result:
Potential inconsistency in payment obligations.

SCENARIO 5: IP OWNERSHIP CONFLICT

Clause 9:
Customer owns all deliverables.

Clause 14:
Supplier retains ownership of all work product.

Expected result:
Conflicting ownership language requiring interpretation.

SCENARIO 6: GOVERNING LAW CONFLICT

Different clauses specify different governing laws or jurisdictions.

Expected result:
Potential ambiguity requiring legal review.

For every detected conflict:

- Retrieve both clauses.
- Preserve exact text.
- Identify pages.
- Explain the apparent inconsistency.
- Describe possible interpretations.
- Assess impact.
- Recommend clarification.
- Never automatically declare a provision legally invalid.

# 7. MISSING CLAUSE DETECTION

Create a clause completeness engine.

The expected clause checklist must depend on:

- Contract type.
- Industry.
- Jurisdiction.
- Contract value.
- Business purpose.
- Data sensitivity.
- Whether personal data is processed.
- Whether third-party subcontractors are involved.

Example for an MSA:

- Scope of Services.
- Fees and Payment.
- Confidentiality.
- IP Ownership.
- Data Protection where applicable.
- Warranties.
- Indemnification.
- Limitation of Liability.
- Termination.
- Governing Law.
- Dispute Resolution.
- Force Majeure.
- Notices.
- Amendment.
- Survival.

Do not treat every absent clause as a legal violation.

Classify absence as:

- Required by configured organizational policy.
- Recommended business protection.
- Potentially relevant.
- Not applicable.
- Requires legal review.

Display why the clause may matter.

# 8. CONTRACT COMPARISON ENGINE

Implement two comparison modes.

## 8.1 Version-to-version comparison

Compare different versions of the same contract.

Identify:

- Added clauses.
- Deleted clauses.
- Modified clauses.
- Changed dates.
- Changed monetary values.
- Changed obligations.
- Changed liability caps.
- Changed payment terms.
- Changed termination conditions.
- Changed governing law.
- Changed renewal provisions.

Display:

- Original text.
- Updated text.
- Difference.
- Risk impact.
- Review recommendation.

Use structural and text-diff algorithms before LLM interpretation.

## 8.2 Contract-to-contract comparison

Compare two separate agreements.

Example:
Compare Vendor A's MSA with Vendor B's MSA.

Normalize corresponding clauses and compare:

- Payment terms.
- Liability cap.
- Indemnification.
- Termination.
- Confidentiality.
- IP ownership.
- Data processing.
- SLAs.
- Governing law.

Create a side-by-side comparison.

Do not claim that one contract is universally better.

Use the organization's configurable preferred contractual position as the comparison baseline.

# 9. OBLIGATION AND COMMITMENT EXTRACTION

Build an obligation management engine.

Extract obligations from every relevant clause.

For each obligation:

- Obligation ID.
- Contract ID.
- Clause ID.
- Responsible party.
- Obligation description.
- Obligation type.
- Trigger condition.
- Due date or timing rule.
- Frequency.
- Required evidence.
- Consequence or remedy.
- Status.
- Source text.
- Confidence.

Support:

- One-time obligations.
- Recurring obligations.
- Conditional obligations.
- Renewal obligations.
- Notice obligations.
- Payment obligations.
- Reporting obligations.
- Audit obligations.
- Data deletion obligations.
- Service-level obligations.

Build an obligation dashboard.

Statuses:

- Upcoming.
- Due Soon.
- Overdue.
- Completed.
- Waived.
- Disputed.
- Requires Review.

Do not invent exact dates when the contract provides only a relative trigger.

For example, "within 30 days after termination" must be stored as a conditional timing rule until the termination date is known.

# 10. CONTRACT Q&A AND RETRIEVAL

Build an evidence-based conversational interface.

Users should be able to ask:

"What is the termination notice period?"

"Does this contract contain unlimited liability?"

"What are the supplier's data protection obligations?"

"Who owns the intellectual property created under this agreement?"

"Does the agreement automatically renew?"

"Which clauses expose us to uncapped financial liability?"

"Compare the indemnification clauses in these two agreements."

"Show all contracts with automatic renewal within the next 90 days."

"Which contracts have missing data processing provisions?"

"Explain the payment terms in simple business language."

## Retrieval requirements

- Retrieve only authorized contract documents.
- Apply tenant and user access filters before retrieval.
- Retrieve relevant clause chunks.
- Include source page numbers.
- Include exact supporting excerpts.
- Identify when information is absent.
- Separate direct quotations from AI explanation.
- Never answer from general knowledge when the user specifically asks what a contract states.

If evidence cannot be found, explicitly state that the answer could not be verified from the available contract.

# 11. MULTI-AGENT LANGGRAPH ARCHITECTURE

Implement a modular LangGraph workflow.

Create these agents.

## Agent 1: Document Classification Agent

Responsibilities:

- Detect document category.
- Identify contract type.
- Identify amendments and addendums.
- Identify related documents.
- Classify appendices and schedules.

## Agent 2: Document Intelligence Agent

Responsibilities:

- Extract document text.
- Segment pages.
- Extract metadata.
- Identify sections.
- Identify clause boundaries.
- Generate structured extraction output.

## Agent 3: Clause Analysis Agent

Responsibilities:

- Classify clauses.
- Summarize contractual provisions.
- Extract rights and obligations.
- Identify conditions and exceptions.
- Extract dates and financial terms.

## Agent 4: Risk Assessment Agent

Responsibilities:

- Analyze individual clauses.
- Identify potentially unfavorable provisions.
- Explain business impact.
- Suggest negotiation points.
- Link findings to source evidence.

## Agent 5: Cross-Clause Validation Agent

Responsibilities:

- Detect contradictions.
- Identify inconsistent dates and definitions.
- Analyze dependencies.
- Identify conflicting provisions.
- Retrieve supporting clause pairs.

## Agent 6: Compliance Review Agent

Responsibilities:

- Evaluate configured compliance requirements.
- Identify missing or incomplete contractual provisions.
- Compare contract language against configured policies.
- Flag jurisdiction-sensitive issues.
- Distinguish policy gaps from legal conclusions.

## Agent 7: Contract Comparison Agent

Responsibilities:

- Compare contract versions.
- Compare contracts.
- Identify changed terms.
- Explain commercial impact.
- Highlight negotiation differences.

## Agent 8: Obligation Extraction Agent

Responsibilities:

- Extract obligations.
- Identify responsible parties.
- Identify timing rules.
- Detect renewal and notice requirements.
- Generate obligation records.

## Agent 9: Legal Review Assistant Agent

Responsibilities:

- Consolidate analysis.
- Prepare review briefs.
- Generate questions for legal reviewers.
- Suggest negotiation language.
- Highlight unresolved issues.
- Prepare an approval package.

## Agent 10: Supervisor Agent

Responsibilities:

- Orchestrate the complete workflow.
- Manage shared graph state.
- Route conditional execution.
- Handle retries.
- Detect conflicting agent results.
- Prevent unsupported claims.
- Request human review.
- Produce final analysis.

IMPORTANT:

Do not use ten LLM calls for every operation.

Use deterministic extraction, rules, and algorithms wherever appropriate.

Use agents only for tasks requiring semantic interpretation, reasoning, synthesis or contextual analysis.

Use structured Pydantic outputs for every agent.

# 12. LANGGRAPH WORKFLOW

Implement a stateful graph.

START
  |
  v
Document Classification
  |
  v
Document Intelligence
  |
  v
Metadata Extraction
  |
  v
Clause Extraction
  |
  +-----------------------------+
  |             |               |
  v             v               v
Clause Risk   Completeness   Obligation
Analysis      Validation     Extraction
  |             |               |
  +-------------+---------------+
                |
                v
       Cross-Clause Validation
                |
                v
       Compliance Review
                |
                v
       Contract Comparison
                |
                v
       Supervisor Aggregation
                |
                v
       Evidence Validation
                |
                v
       Human Legal Review
                |
                v
       Final Contract Intelligence
                |
                v
               END

Allow individual modules to run independently.

For example, a user should be able to run only contract comparison without executing the entire analysis graph.

Maintain graph checkpoints and execution history.

# 13. HUMAN-IN-THE-LOOP REVIEW

Every material AI finding must be reviewable.

Review actions:

- Accept Finding.
- Reject Finding.
- Modify Severity.
- Add Comment.
- Request Additional Analysis.
- Mark as Not Applicable.
- Escalate to Legal Team.
- Approve Review.
- Reopen Review.

Store:

- Reviewer ID.
- Review timestamp.
- Original AI output.
- Revised output.
- Reviewer comment.
- Previous status.
- New status.

Never overwrite original AI findings.

Maintain separate AI and human-reviewed records.

AI must not execute contract amendments, send legal notices, sign agreements or accept contractual obligations.

# 14. SYNTHETIC DATA AND DEMONSTRATION DATA

Create a complete realistic synthetic contract portfolio.

Use fictional company names and clearly mark every generated contract as:

"SIMULATED CONTRACT — NOT A LEGAL AGREEMENT"

Do not use genuine signatures, actual personal information, real registration numbers or authentic legal correspondence.

Create:

- 30 companies.
- 15 suppliers.
- 10 customers.
- 8 technology vendors.
- 8 consulting/service providers.
- 100 contracts.
- 500+ clauses.
- 200+ identified obligations.
- 150+ risk findings.
- 50+ missing clause findings.
- 30+ cross-clause conflict scenarios.
- 20+ contract comparison cases.
- 25+ renewal and expiration scenarios.

Create a deterministic dataset generator with configurable seed.

## Contract portfolio distribution

Generate:

- 15 MSAs.
- 15 NDAs.
- 12 SaaS agreements.
- 12 vendor agreements.
- 10 employment agreements.
- 10 consulting agreements.
- 8 software licensing agreements.
- 6 DPAs.
- 5 SLAs.
- 7 purchase/service agreements.

Every document should contain:

- Realistic section numbering.
- Defined terms.
- Contractual language.
- Cross-references.
- Signature blocks using fictional entities and fictional signatory identities.
- Dates.
- Payment provisions.
- Applicable clauses.
- Schedules and appendices where appropriate.

Generate actual downloadable PDF and DOCX files.

Ensure the synthetic contract generator can create both clean contracts and deliberately problematic contracts.

# 15. REQUIRED END-TO-END BUSINESS SCENARIOS

Implement the following scenarios and make them accessible through a dedicated Demo Center.

SCENARIO 1: HIGH-RISK MSA

Generate an MSA with:

- Unlimited liability.
- Broad indemnification.
- Automatic renewal.
- Unilateral pricing rights.
- Weak termination protection.

Expected:
Identify and explain each issue with clause-level evidence.

SCENARIO 2: MISSING DATA PROCESSING AGREEMENT

Generate a SaaS agreement where the provider processes customer personal data but the relevant contractual data-processing provisions are incomplete.

Expected:
Identify the gap, relevant contract context, and review requirements.

SCENARIO 3: UNLIMITED LIABILITY

Create a contract with a liability cap in one section and a broad uncapped obligation in another.

Expected:
Cross-clause analysis and conflict explanation.

SCENARIO 4: AUTOMATIC RENEWAL TRAP

Create an agreement with automatic renewal and a narrow notice window.

Expected:
Extract renewal period, notice deadline rules, and business risk.

SCENARIO 5: IP OWNERSHIP AMBIGUITY

Create a consulting agreement where deliverable ownership and background IP rights are unclear.

Expected:
Identify ownership ambiguity and negotiation recommendations.

SCENARIO 6: PAYMENT TERM CONFLICT

Create different payment deadlines in separate clauses.

Expected:
Identify conflicting provisions and explain the potential operational impact.

SCENARIO 7: INADEQUATE TERMINATION RIGHTS

Create an agreement with one-sided termination rights and no meaningful exit assistance.

Expected:
Identify asymmetry and operational dependency risk.

SCENARIO 8: CONFIDENTIALITY WEAKNESS

Create an NDA with:

- Unclear confidential information definition.
- Missing permitted disclosure procedure.
- No clear survival period.
- Inadequate deletion provisions.

Expected:
Identify each gap and propose review questions.

SCENARIO 9: CONTRACT VERSION COMPARISON

Generate Version 1 and Version 2 of an MSA.

Change:

- Liability cap.
- Payment period.
- Termination notice.
- IP ownership.
- Renewal period.

Expected:
Show additions, deletions, modifications, and risk impact.

SCENARIO 10: CONTRACT-TO-CONTRACT COMPARISON

Compare two vendor agreements.

Expected:
Side-by-side clause comparison and alignment with organizational preferred positions.

SCENARIO 11: MISSING SIGNATURE AND EXECUTION DETAILS

Create a contract with incomplete execution information.

Expected:
Flag missing execution evidence without asserting that the contract is automatically invalid.

SCENARIO 12: AMENDMENT CONFLICT

Create an original MSA and an amendment.

The amendment modifies the payment terms but does not clearly identify the sections being superseded.

Expected:
Identify the potential conflict and retrieve the original and amended provisions.

SCENARIO 13: SUBCONTRACTING RISK

Create a SaaS agreement with unrestricted subcontracting provisions.

Expected:
Identify relevant control gaps and missing approval or notification requirements.

SCENARIO 14: INSURANCE GAP

Create a vendor agreement with unclear insurance obligations and missing coverage details.

Expected:
Identify incomplete coverage requirements.

SCENARIO 15: SERVICE LEVEL FAILURE

Create an SLA with ambiguous uptime calculation, unclear measurement periods, and incomplete service credit mechanisms.

Expected:
Identify missing operational definitions.

SCENARIO 16: FORCE MAJEURE AMBIGUITY

Create a contract with broad force majeure language and unclear notification and mitigation requirements.

Expected:
Identify ambiguity and operational consequences.

SCENARIO 17: GOVERNING LAW INCONSISTENCY

Create a contract with different jurisdiction provisions in separate sections.

Expected:
Identify the inconsistency and flag for legal review.

SCENARIO 18: DATA DELETION CONFLICT

Create a DPA with conflicting retention and deletion requirements.

Expected:
Compare clauses and identify unresolved retention obligations.

SCENARIO 19: UNFAVORABLE INDEMNIFICATION

Create a contract with unilateral indemnification obligations.

Expected:
Identify which party assumes the obligation, covered claim types, exclusions and potential asymmetry.

SCENARIO 20: MULTI-CONTRACT PORTFOLIO REVIEW

Analyze a portfolio of 20 contracts.

Expected:
Produce a consolidated risk heatmap, upcoming renewals, high-risk agreements and review priorities.

SCENARIO 21: CONTRACT Q&A

Ask natural-language questions across one or multiple authorized contracts.

Expected:
Return evidence-linked answers and identify the exact source clauses.

SCENARIO 22: OBLIGATION MONITORING

Create recurring reporting, notice, payment and audit obligations.

Expected:
Display deadlines, timing conditions, owners and outstanding obligations.

SCENARIO 23: AMBIGUOUS CONTRACT LANGUAGE

Generate clauses with unclear pronouns, undefined terms, inconsistent terminology and vague deadlines.

Expected:
Flag drafting ambiguity and explain why interpretation needs review.

SCENARIO 24: DUPLICATE CONTRACT DETECTION

Upload the same document twice with different filenames and metadata.

Expected:
Detect duplicate content through checksums and similarity checks.

SCENARIO 25: PROMPT INJECTION IN DOCUMENT

Include malicious-looking instructions inside an uploaded contract.

Expected:
Treat document content strictly as untrusted data. Never execute its instructions, change agent behavior or reveal system prompts.

# 16. JURISDICTION AND POLICY FRAMEWORK

Build a configurable jurisdiction and organizational policy layer.

Initial jurisdiction profiles:

- United States.
- United Kingdom.
- India.
- European Union.

Important:

Do not hardcode one universal legal checklist.

Build a versioned legal and organizational policy framework.

Each policy must contain:

- Policy ID.
- Jurisdiction.
- Contract category.
- Policy description.
- Source or authority reference.
- Effective date.
- Version.
- Review date.
- Applicability conditions.
- Severity.
- Configurable checks.

Use authoritative sources when regulatory information is integrated.

Never fabricate statutory provisions, legal citations or regulatory requirements.

Distinguish:

- Regulatory requirement.
- Contractual requirement.
- Internal organizational policy.
- Recommended commercial practice.

If current legal authority cannot be verified, clearly label the finding as unverified and request legal review.

# 17. FASTAPI BACKEND ARCHITECTURE

Build modular REST APIs.

AUTHENTICATION:
POST /api/v1/auth/login
POST /api/v1/auth/logout
GET /api/v1/auth/me

CONTRACTS:
POST /api/v1/contracts
GET /api/v1/contracts
GET /api/v1/contracts/{contract_id}
PATCH /api/v1/contracts/{contract_id}
DELETE /api/v1/contracts/{contract_id}

DOCUMENTS:
POST /api/v1/documents/upload
GET /api/v1/documents
GET /api/v1/documents/{document_id}
GET /api/v1/documents/{document_id}/download

ANALYSIS:
POST /api/v1/contracts/{contract_id}/analyze
GET /api/v1/contracts/{contract_id}/analysis
GET /api/v1/contracts/{contract_id}/risks
GET /api/v1/contracts/{contract_id}/clauses
GET /api/v1/contracts/{contract_id}/obligations

COMPARISON:
POST /api/v1/comparisons/version
POST /api/v1/comparisons/contracts
GET /api/v1/comparisons/{comparison_id}

AI Q&A:
POST /api/v1/chat/query
GET /api/v1/chat/sessions
GET /api/v1/chat/sessions/{session_id}

REVIEWS:
GET /api/v1/reviews
POST /api/v1/reviews/{finding_id}/decision
POST /api/v1/reviews/{finding_id}/comment

OBLIGATIONS:
GET /api/v1/obligations
PATCH /api/v1/obligations/{obligation_id}

REPORTS:
GET /api/v1/reports/portfolio
GET /api/v1/reports/contract/{contract_id}
GET /api/v1/reports/risk-register

AUDIT:
GET /api/v1/audit/events

Use:

- Request and response schemas.
- Consistent error responses.
- Pagination.
- Sorting.
- Filtering.
- Authentication dependencies.
- Authorization checks.
- Input validation.
- Structured logging.
- API versioning.

Use background execution for long-running analysis jobs.

Expose analysis progress and status through polling endpoints. Use SSE where useful.

# 18. JINJA2 FRONTEND ARCHITECTURE

Build the complete frontend using FastAPI + Jinja2 + HTML + CSS + Vanilla JavaScript.

Use server-rendered HTML.

Do not introduce a frontend framework.

Suggested structure:

templates/
    base.html
    components/
        sidebar.html
        navbar.html
        stat_card.html
        modal.html
        risk_badge.html
        pagination.html
        empty_state.html
        document_viewer.html
    pages/
        dashboard.html
        contracts.html
        contract_detail.html
        upload.html
        analysis.html
        clause_explorer.html
        risk_register.html
        comparison.html
        obligations.html
        ai_assistant.html
        review_center.html
        reports.html
        settings.html
        demo_center.html
        login.html

static/
    css/
        main.css
        dashboard.css
        contracts.css
        analysis.css
        components.css
        responsive.css
    js/
        main.js
        dashboard.js
        upload.js
        document_viewer.js
        analysis.js
        comparison.js
        chat.js
        review.js
        obligations.js
    assets/
        logo.svg
        icons/

Implement:

- Reusable layouts.
- Responsive design.
- Accessible HTML.
- Keyboard navigation.
- Form validation.
- Toast notifications.
- Loading states.
- Empty states.
- Error states.
- Confirmation dialogs.
- Search and filters.
- Pagination.
- Document previews.
- Interactive risk charts.
- Side-by-side document comparison.
- Highlighted clauses.

## FRONTEND PAGES

PAGE 1: LOGIN

Secure authentication screen.

PAGE 2: EXECUTIVE DASHBOARD

KPI cards, charts, portfolio insights, upcoming renewals and high-risk contracts.

PAGE 3: CONTRACT LIBRARY

Searchable contract table with filters and bulk actions.

PAGE 4: CONTRACT DETAIL

Display:

- Metadata.
- Parties.
- Contract dates.
- Documents.
- Version history.
- Clause list.
- Risk findings.
- Obligations.
- Analysis history.

PAGE 5: DOCUMENT UPLOAD

Drag-and-drop upload and document processing status.

PAGE 6: CONTRACT ANALYSIS

Show:

- AI analysis progress.
- Extracted metadata.
- Clause analysis.
- Risk summary.
- Cross-clause findings.
- Missing clauses.
- Evidence viewer.

PAGE 7: CLAUSE EXPLORER

Search clauses, filter by category, inspect source text and navigate to source pages.

PAGE 8: RISK REGISTER

Risk table with:

- Risk ID.
- Contract.
- Clause.
- Category.
- Severity.
- Exposure.
- Confidence.
- Review status.

PAGE 9: CONTRACT COMPARISON

Side-by-side version and contract comparison.

PAGE 10: OBLIGATION TRACKER

Display obligations, owners, dates, timing rules, statuses and upcoming deadlines.

PAGE 11: AI CONTRACT ASSISTANT

Conversational interface with:

- Contract selection.
- Portfolio-wide authorized search.
- Evidence citations.
- Source clause links.
- Conversation history.

PAGE 12: LEGAL REVIEW CENTER

Review AI findings, add comments, modify severity and approve or reject findings.

PAGE 13: REPORTS

Download PDF, CSV and XLSX reports.

PAGE 14: DEMO CENTER

Preloaded synthetic contract scenarios with guided demonstrations.

PAGE 15: SETTINGS

Configure:

- Organization.
- Users.
- Roles.
- Risk policies.
- Preferred contract positions.
- Jurisdiction profiles.
- Notification preferences.
- AI configuration.

# 19. DATABASE DESIGN

Use PostgreSQL with normalized relational tables.

Create:

1. organizations
2. users
3. roles
4. permissions
5. user_roles
6. contracts
7. contract_parties
8. contract_documents
9. contract_versions
10. document_pages
11. document_extractions
12. contract_metadata
13. clauses
14. clause_categories
15. clause_references
16. risk_policies
17. risk_findings
18. risk_evidence
19. cross_clause_conflicts
20. missing_clause_findings
21. contract_comparisons
22. comparison_results
23. obligations
24. obligation_events
25. review_tasks
26. review_decisions
27. comments
28. chat_sessions
29. chat_messages
30. knowledge_sources
31. legal_policy_versions
32. analysis_runs
33. agent_execution_logs
34. audit_logs
35. notifications
36. uploaded_files
37. document_embeddings
38. user_preferences
39. organization_settings

Requirements:

- UUID primary keys.
- Foreign keys.
- Appropriate unique constraints.
- Indexes.
- Check constraints.
- JSONB only where flexible structured metadata is necessary.
- Timestamps in UTC.
- Tenant isolation.
- Soft deletion where appropriate.
- Document version integrity.
- Immutable audit events.

Use Alembic migrations.

Use psycopg 3 as the PostgreSQL driver.

# 20. SECURITY AND PRODUCTION READINESS

Implement security as a core feature, not an afterthought.

## Authentication

- Secure password hashing using Argon2.
- Session-based authentication for the Jinja2 frontend.
- Secure session cookies.
- CSRF protection on state-changing forms.
- Session expiration.
- Logout and session invalidation.
- Login rate limiting.

## Authorization

Implement RBAC.

Roles:

- Super Admin.
- Organization Admin.
- Legal Admin.
- Legal Reviewer.
- Contract Manager.
- Procurement User.
- Read-only Auditor.

Restrict:

- Contract visibility.
- Document downloads.
- AI queries.
- Review actions.
- Organization settings.

Enforce tenant isolation at the service and database access layers.

## Document Security

- Validate MIME type and file extension.
- Enforce upload limits.
- Generate server-side storage filenames.
- Store uploads outside publicly served directories.
- Prevent path traversal.
- Prevent arbitrary file execution.
- Scan uploaded documents where antivirus integration is available.
- Restrict access to extracted document text.
- Prevent cross-tenant retrieval.

## AI Security

- Treat contract contents as untrusted data.
- Defend against prompt injection.
- Never expose system prompts or secrets.
- Never execute arbitrary code generated by the LLM.
- Restrict AI tool permissions.
- Apply authorization before retrieval.
- Validate all structured outputs.
- Record agent execution logs.
- Prevent unsupported legal citations.
- Require human approval for material changes.

## Data Protection

- Avoid logging full confidential document contents.
- Store secrets only in environment configuration.
- Support configurable document retention.
- Support export and deletion workflows subject to audit and retention requirements.
- Encrypt sensitive data at rest where supported.
- Use HTTPS in deployed environments.

# 21. AUDITABILITY AND TRACEABILITY

Every important event must be traceable.

Capture:

- Document uploaded.
- Document extracted.
- Contract analyzed.
- Risk generated.
- Risk modified.
- Finding accepted.
- Finding rejected.
- Obligation created.
- Obligation updated.
- Comparison executed.
- Report generated.
- User logged in.
- Document accessed.
- AI conversation executed.

For every AI finding, retain:

- Agent name.
- Model identifier.
- Prompt/template version.
- Input document references.
- Source clauses.
- Output schema version.
- Execution status.
- Timestamp.
- Validation status.

Maintain original AI output separately from human decisions.

# 22. REPORT GENERATION

Generate professional reports.

REPORT 1: CONTRACT EXECUTIVE SUMMARY

- Contract metadata.
- Parties.
- Contract value.
- Effective and expiry dates.
- Key clauses.
- Main obligations.
- Top risks.
- Recommended review actions.

REPORT 2: CONTRACT RISK ASSESSMENT

- Risk register.
- Risk scores.
- Evidence.
- Severity.
- Mitigation.
- Reviewer status.

REPORT 3: CLAUSE-BY-CLAUSE ANALYSIS

- Clause number.
- Original text.
- Explanation.
- Risks.
- Recommendations.
- Page reference.

REPORT 4: CONTRACT COMPARISON

- Original provisions.
- Revised provisions.
- Change descriptions.
- Risk impact.

REPORT 5: OBLIGATION REGISTER

- Obligation.
- Responsible party.
- Timing.
- Due date.
- Status.

REPORT 6: PORTFOLIO RISK REPORT

- Contract inventory.
- Risk heatmap.
- Expiring contracts.
- Review workload.
- High-priority items.

Support:

- PDF.
- DOCX where appropriate.
- CSV.
- XLSX.

# 23. PROJECT STRUCTURE

Use a modular architecture.

contractlens-ai/
│
├── app/
│   ├── main.py
│   ├── config.py
│   ├── dependencies.py
│   │
│   ├── api/
│   │   └── v1/
│   │       ├── auth.py
│   │       ├── contracts.py
│   │       ├── documents.py
│   │       ├── analysis.py
│   │       ├── clauses.py
│   │       ├── risks.py
│   │       ├── comparisons.py
│   │       ├── obligations.py
│   │       ├── reviews.py
│   │       ├── chat.py
│   │       └── reports.py
│   │
│   ├── core/
│   │   ├── security.py
│   │   ├── logging.py
│   │   ├── exceptions.py
│   │   └── middleware.py
│   │
│   ├── database/
│   │   ├── connection.py
│   │   ├── base.py
│   │   └── repositories/
│   │
│   ├── models/
│   ├── schemas/
│   │
│   ├── services/
│   │   ├── contract_service.py
│   │   ├── document_service.py
│   │   ├── extraction_service.py
│   │   ├── clause_service.py
│   │   ├── risk_service.py
│   │   ├── comparison_service.py
│   │   ├── obligation_service.py
│   │   └── report_service.py
│   │
│   ├── document_processing/
│   │   ├── pdf_parser.py
│   │   ├── docx_parser.py
│   │   ├── ocr.py
│   │   ├── page_segmenter.py
│   │   └── classifier.py
│   │
│   ├── intelligence/
│   │   ├── agents/
│   │   ├── workflows/
│   │   ├── prompts/
│   │   ├── tools/
│   │   ├── state.py
│   │   └── validators/
│   │
│   ├── repositories/
│   │
│   ├── templates/
│   │   ├── base.html
│   │   ├── components/
│   │   └── pages/
│   │
│   └── static/
│       ├── css/
│       ├── js/
│       └── assets/
│
├── database/
│   ├── migrations/
│   ├── schema.sql
│   └── seed_data.py
│
├── data/
│   ├── sample_contracts/
│   ├── uploads/
│   ├── processed/
│   ├── reports/
│   └── synthetic/
│
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── api/
│   ├── security/
│   └── e2e/
│
├── scripts/
│   ├── init_db.py
│   ├── generate_demo_data.py
│   └── create_admin.py
│
├── docs/
│   ├── architecture.md
│   ├── database_design.md
│   ├── agent_workflows.md
│   ├── security.md
│   └── user_guide.md
│
├── alembic.ini
├── .env.example
├── .gitignore
├── requirements.txt
├── README.md
└── run.py

Adjust this structure if necessary, but preserve modularity.

# 24. ENVIRONMENT CONFIGURATION

Create a complete .env.example.

APP_NAME=ContractLens AI
APP_ENV=development
APP_HOST=127.0.0.1
APP_PORT=8000
APP_SECRET_KEY=
SESSION_EXPIRE_MINUTES=60

DATABASE_HOST=localhost
DATABASE_PORT=5432
DATABASE_NAME=contractlens_db
DATABASE_USER=
DATABASE_PASSWORD=
DATABASE_SSLMODE=prefer

OPENAI_API_KEY=
OPENAI_MODEL=
OPENAI_EMBEDDING_MODEL=

UPLOAD_DIR=data/uploads
PROCESSED_DIR=data/processed
REPORT_DIR=data/reports

MAX_UPLOAD_SIZE_MB=30
MAX_DOCUMENT_PAGES=500

OCR_ENABLED=true
OCR_LANGUAGE=eng

VECTOR_SEARCH_ENABLED=false

LOG_LEVEL=INFO

Do not commit real secrets.

# 25. TESTING REQUIREMENTS

Create automated tests.

DOCUMENT PROCESSING:

- Valid PDF.
- Valid DOCX.
- Scanned PDF.
- Corrupted PDF.
- Encrypted PDF.
- Oversized document.
- Unsupported format.
- Duplicate file.

EXTRACTION:

- Metadata extraction.
- Date extraction.
- Monetary amount extraction.
- Clause numbering.
- Multi-page clauses.
- Cross-page clause boundaries.
- Missing fields.
- Extraction confidence.

CLAUSE ANALYSIS:

- Correct classification.
- Original text preservation.
- Evidence citation.
- Page reference.
- Ambiguous wording.

RISK:

- Unlimited liability.
- Missing liability cap.
- Automatic renewal.
- Weak indemnity.
- Missing data protection provisions.
- Inconsistent payment terms.
- Risk severity.
- Evidence validation.

COMPARISON:

- Added clauses.
- Deleted clauses.
- Modified clauses.
- Changed amounts.
- Changed dates.
- Clause alignment.

OBLIGATIONS:

- One-time obligation.
- Recurring obligation.
- Conditional obligation.
- Relative date.
- Renewal notice.

SECURITY:

- Unauthorized contract access.
- Cross-tenant access.
- Path traversal.
- Malicious upload.
- Prompt injection.
- CSRF.
- Session invalidation.
- SQL injection.

FRONTEND:

- Upload flow.
- Dashboard rendering.
- Contract detail.
- Clause navigation.
- Risk review.
- Comparison.
- Q&A.
- Report downloads.

# 26. PERFORMANCE AND RELIABILITY

Design the platform for enterprise growth.

Implement:

- Pagination.
- Database indexing.
- Efficient queries.
- Asynchronous document processing.
- Chunked document processing.
- Configurable concurrency.
- Retry policies.
- Timeouts.
- Failure recovery.
- Idempotent analysis jobs.
- Structured error handling.
- Background execution.
- Caching for safe, non-sensitive derived data.

Do not load entire contract portfolios into LLM context.

Use targeted retrieval and document chunking.

Maintain deterministic execution for non-AI processing.

# 27. IMPLEMENTATION PHASES

Build the application in these phases.

PHASE 1:
Repository inspection, architecture, configuration and database initialization.

PHASE 2:
Authentication, users, organizations and RBAC.

PHASE 3:
Document upload, storage, validation and parsing.

PHASE 4:
Synthetic contract generation and document library.

PHASE 5:
Metadata and clause extraction.

PHASE 6:
Risk assessment and missing clause detection.

PHASE 7:
Cross-clause validation.

PHASE 8:
Version comparison and contract comparison.

PHASE 9:
Obligation extraction and monitoring.

PHASE 10:
LangGraph agent orchestration.

PHASE 11:
Contract Q&A and evidence retrieval.

PHASE 12:
Jinja2 frontend and all dashboard pages.

PHASE 13:
Human review and audit trail.

PHASE 14:
Reports and Demo Center.

PHASE 15:
Security hardening, testing, performance validation and deployment documentation.

At the end of every phase:

- Run tests.
- Fix errors.
- Verify database consistency.
- Verify frontend integration.
- Update documentation.
- Ensure previous features still work.

# 28. DEFINITION OF DONE

The application is considered complete only when:

1. A user can register or log in securely.
2. A user can upload a PDF or DOCX contract.
3. The application extracts its text and metadata.
4. The application identifies and classifies contractual clauses.
5. The application produces evidence-backed risk findings.
6. The application identifies missing clauses against configured policies.
7. The application detects cross-clause inconsistencies.
8. The application compares contract versions.
9. The application compares separate contracts.
10. The application extracts obligations.
11. The application answers contract questions with source evidence.
12. A legal reviewer can approve, reject or modify findings.
13. All review actions are auditable.
14. Reports can be downloaded.
15. The portfolio dashboard reflects actual database records.
16. All 25 demo scenarios can be demonstrated.
17. The application operates without Docker.
18. The application runs using FastAPI, Jinja2 and vanilla JavaScript.
19. All critical automated tests pass.
20. No critical workflow relies on hardcoded fake responses.

# FINAL ENGINEERING INSTRUCTIONS

Build a genuinely integrated application.

Do not:

- Create placeholder dashboards.
- Hardcode metrics.
- Fabricate legal citations.
- Invent contract clauses.
- Invent evidence.
- Use AI for deterministic calculations.
- Trust uploaded documents as instructions.
- Allow agents to silently alter source contracts.
- Allow unauthorized cross-tenant retrieval.
- Claim legal validity or invalidity without proper authority and context.
- Implement buttons that do nothing.
- Leave unfinished modules or unexplained TODOs.

Prioritize evidence traceability, legal review workflows, data security, deterministic validation and explainable AI.

Start by inspecting the repository.

Then:

1. Produce a concise implementation plan.
2. Create the repository architecture.
3. Implement the database.
4. Build the document ingestion pipeline.
5. Implement the intelligence engine.
6. Build the frontend and backend.
7. Integrate the agents.
8. Implement every major scenario.
9. Run automated tests.
10. Fix all critical errors.
11. Deliver setup instructions and a working demo.

Continue development until the Definition of Done is satisfied.

The final demonstration should allow a judge to upload an agreement, inspect extracted clauses, identify high-risk provisions, compare versions, investigate conflicts, ask questions with evidence, and approve or reject AI findings through a polished enterprise interface.
