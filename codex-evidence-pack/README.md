# ContractLens evidence pack

Captured 2026-11-29T16:32:16+05:30 (Asia/Calcutta). Repository head: `e2d58ac3a6e56ce926810981f04e1ea106c18316`. Result: **PASS**.

Fresh isolated suite: **99 passed, 1 skipped**. Live Supabase integration was rerun in disposable schemas and objects.

Open [the rendered summary](renders/evidence-summary.html) or [its PNG](renders/evidence-summary.png). [manifest.json](manifest.json) inventories artifacts and hashes; [results.json](results.json) records fresh outcomes. [commits.json](commits.json) records actual commits and changed paths. [change-review.json](change-review.json) maps those changes to artifacts and [test-cases.json](test-cases.json) inventories the saved JUnit results.

`screenshots/local-*` use disposable synthetic agreements. `screenshots/hosted-*` show current public pages. `screenshots/historical-baseline/` contains screenshots extracted from the initial commit, with provenance in [historical-artifacts.json](historical-artifacts.json). Earlier session reports are explicitly separated in [historical-session-results.json](historical-session-results.json).

Reproduce from the repository root:

```powershell
.\.venv\Scripts\python.exe codex-evidence-pack/capture.py
# Optional: also use disposable live Supabase test schemas/objects.
.\.venv\Scripts\python.exe codex-evidence-pack/capture.py --live
```

No paid model calls or real-user authenticated hosted flows were tested. Bulk migration was not repeated. The current job runner requires one worker and maximum one hosting replica. The public endpoint does not cryptographically attest its source commit. Credentials, cookies, decrypted secrets and private contracts are excluded. The evidence directory is excluded from FastAPI Cloud uploads.
