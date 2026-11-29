"""Map reviewed source changes to saved test evidence, without claiming code coverage."""
import json
from pathlib import Path
import xml.etree.ElementTree as ET

OUT = Path(__file__).resolve().parent


def main():
    commits = json.loads((OUT/'commits.json').read_text())
    testcases = []
    for name in ('pytest-isolated.xml', 'pytest-supabase-live.xml'):
        path = OUT/'logs'/name
        if not path.exists():
            continue
        root = ET.parse(path).getroot()
        for case in root.iter('testcase'):
            status = 'SKIP' if case.find('skipped') is not None else 'FAIL' if case.find('failure') is not None or case.find('error') is not None else 'PASS'
            testcases.append({'suite': name, 'module': case.get('classname'), 'name': case.get('name'), 'status': status,
                              'duration_seconds': float(case.get('time', '0'))})
    (OUT/'test-cases.json').write_text(json.dumps(testcases, indent=2)+'\n', encoding='utf-8')
    groups = [
        {'area': 'Supabase PostgreSQL and Vault', 'commits': ['15a785e'],
         'files': ['app/database.py', 'app/cloud.py', 'app/config.py', 'database/migrations/versions/0002_supabase.py', 'scripts/setup_supabase.py'],
         'change': 'Explicit PostgreSQL configuration, TLS, pooler-compatible psycopg settings, Vault lookup at startup, migration readiness and RLS.',
         'test_modules': ['test_cloud', 'test_supabase_live'],
         'artifacts': ['logs/pytest-isolated.txt', 'logs/pytest-supabase-live.txt', 'hosted-checks.json', 'cloud-metadata.json']},
        {'area': 'Private storage and retained local data', 'commits': ['15a785e'],
         'files': ['app/storage.py', 'app/services.py', 'app/main.py', 'scripts/migrate_local_data.py', 'run.py'],
         'change': 'Private Supabase objects replace local runtime originals; migration preserves IDs, hashes, checksums and relational records.',
         'test_modules': ['test_storage', 'test_migrate_local', 'test_supabase_live'],
         'artifacts': ['package-checks.json', 'logs/pytest-supabase-live.txt', 'historical-session-results.json'],
         'limit': 'Migration helper is tested with synthetic data. The original 11,404-row migration was not repeated in this evidence capture.'},
        {'area': 'Existing application auth and CSRF', 'commits': ['15a785e'],
         'files': ['app/main.py', 'tests/test_workflows.py', 'tests/test_browser.py'],
         'change': 'Existing email/Argon2/session authentication is retained. Signup collision handling and static-asset session behavior are hardened.',
         'test_modules': ['test_workflows', 'test_browser'],
         'artifacts': ['browser-results.json', 'logs/pytest-isolated.xml', 'screenshots/hosted-signup-desktop.png', 'screenshots/local-settings.png'],
         'limit': 'Successful signup/login uses disposable local tenants; hosted captures never authenticate as a real user.'},
        {'area': 'Shared model, OCR and bounded contract intelligence', 'commits': ['15a785e'],
         'files': ['app/config.py', 'app/ocr.py', 'app/processing.py', 'app/context.py', 'app/money.py', 'app/semantic_metadata.py', 'app/intelligence.py', 'app/qa.py'],
         'change': 'OPENAI_MODEL_NAME is preferred, OCR inherits it, financial extraction preserves evidence/cents, and AI inputs use bounded excerpts.',
         'test_modules': ['test_cloud', 'test_processing', 'test_money', 'test_semantic_metadata', 'test_context'],
         'artifacts': ['logs/pytest-isolated.xml', 'test-cases.json', 'screenshots/local-contract-review.png'],
         'limit': 'Provider calls are mocked or disabled. Evidence validates model selection and request construction, not real model responses.'},
        {'area': 'Frontend review, comparison and mobile', 'commits': ['15a785e'],
         'files': ['app/static/js/app.js', 'app/templates/detail.html', 'app/templates/pages.html'],
         'change': 'Current source-evidence views, financial fields and credential-source labels are exercised through rendered pages and synthetic workflows.',
         'test_modules': ['test_browser', 'test_workflows'],
         'artifacts': ['browser-results.json', 'screenshots/local-dashboard-desktop.png', 'screenshots/local-version-comparison.png', 'screenshots/local-navigation-mobile.png']},
        {'area': 'FastAPI Cloud packaging and deployment', 'commits': ['401f122'],
         'files': ['pyproject.toml', 'requirements.txt', 'requirements.lock.txt', '.gitignore', '.fastapicloudignore', 'README.md', 'docs/setup.md'],
         'change': 'Explicit package discovery and runtime assets fix the build; fastapi[standard] supplies the launcher; secrets stay server-side and replicas are capped at one.',
         'test_modules': [],
         'artifacts': ['logs/package-build.txt', 'package-checks.json', 'cloud-metadata.json', 'hosted-checks.json', 'logs/historical-cloud-launcher-failure.txt'],
         'limit': 'Read-only hosting metadata and public checks do not cryptographically prove which git commit produced the running image.'},
        {'area': 'Repository agent instructions', 'commits': ['e2d58ac'],
         'files': ['AGENTS.md'], 'change': 'Repository-wide setup, security, testing and deployment guidance was committed.',
         'test_modules': [], 'artifacts': ['commits.json', 'logs/git-history.txt']},
    ]
    for group in groups:
        group['recorded_test_cases'] = sum(1 for case in testcases if (case['module'] or '').rsplit('.', 1)[-1] in group['test_modules'])
    (OUT/'change-review.json').write_text(json.dumps({
        'reviewed_head': commits['head'], 'baseline': commits['base_commit'],
        'method': 'Manual review of actual commits and changed source, cross-referenced with saved fresh JUnit test names and artifacts.',
        'coverage_caveat': 'Test-module mapping is a review aid, not a line-coverage or exhaustive correctness claim. Groups can share tests.',
        'groups': groups,
    }, indent=2)+'\n', encoding='utf-8')
    print('Source change review and test-case inventory generated.')


if __name__ == '__main__':
    main()
