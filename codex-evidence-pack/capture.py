"""Rebuild the evidence pack. Add --live for disposable Supabase integration tests."""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import html
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import time
from urllib.parse import unquote, urlsplit
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent
LOCAL_TIME = timezone(timedelta(hours=5, minutes=30))


def now():
    return datetime.now(LOCAL_TIME).isoformat(timespec='seconds')


def write_json(name, data):
    (OUT/name).write_text(json.dumps(data, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT, text=True, encoding='utf-8').strip()


def secret_values():
    from dotenv import dotenv_values
    values = []
    for key, value in dotenv_values(ROOT/'.env').items():
        if value and len(value) > 10 and any(part in key for part in ('API_KEY', 'SECRET', 'DATABASE_URL', 'DATABASE_PASSWORD')):
            values.append(value)
            if 'DATABASE_URL' in key:
                try:
                    password = unquote(urlsplit(value).password or '')
                    if password:
                        values.append(password)
                except ValueError:
                    pass
    session_key = ROOT/'data'/'.session-key'
    if session_key.is_file():
        values.append(session_key.read_text().strip())
    try:
        from fastapi_cloud_cli.utils.auth import Identity
        identity = Identity()
        values.extend(x for x in (identity.user_token, identity.deploy_token) if x)
    except ImportError:
        pass
    return [x for x in values if len(x) > 8]


def sanitize(value, secrets):
    for secret in sorted(secrets, key=len, reverse=True):
        value = value.replace(secret, '[REDACTED]')
    return re.sub(r'postgres(?:ql)?(?:\+psycopg)?://[^\s)\]<>]+', '[DATABASE_URI_REDACTED]', value)


def run(name, command, secrets, env=None, timeout=300):
    started = now()
    clock = time.monotonic()
    result = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True,
                            encoding='utf-8', errors='replace', timeout=timeout)
    display = subprocess.list2cmdline(command).replace(str(ROOT), '.').replace(str(Path(sys.executable)), '.venv/Scripts/python.exe')
    log = 'logs/'+name+'.txt'
    output = (f'Command: {display}\nStarted (Asia/Calcutta): {started}\nExit code: {result.returncode}\n\n'
              +result.stdout+result.stderr)
    (OUT/log).write_text(sanitize(output, secrets), encoding='utf-8')
    entry = {'name': name, 'command': display, 'started_at': started,
             'duration_seconds': round(time.monotonic()-clock, 2), 'exit_code': result.returncode,
             'status': 'PASS' if result.returncode == 0 else 'FAIL', 'log': log}
    print(name+': '+entry['status'], flush=True)
    return entry


def junit_summary(path, secrets):
    path.write_text(sanitize(path.read_text(encoding='utf-8'), secrets), encoding='utf-8')
    root = ET.parse(path).getroot()
    suites = [root] if root.tag == 'testsuite' else list(root.findall('testsuite'))
    for suite in suites:
        suite.attrib.pop('hostname', None)
    ET.ElementTree(root).write(path, encoding='utf-8', xml_declaration=True)
    counts = {k: sum(int(s.get(k, '0')) for s in suites) for k in ('tests', 'failures', 'errors', 'skipped')}
    counts['passed'] = counts['tests']-counts['failures']-counts['errors']-counts['skipped']
    return counts


def history():
    base = git('rev-list', '--max-parents=0', 'HEAD').splitlines()[0]
    records = []
    for line in git('log', '--reverse', '--format=%H%x09%aI%x09%s').splitlines():
        commit, date, title = line.split('\t', 2)
        records.append({'commit': commit, 'date': date, 'title': title,
                        'files': git('show', '--format=', '--name-status', commit).splitlines(),
                        'summary': git('show', '--format=', '--shortstat', commit)})
    write_json('commits.json', {'base_commit': base, 'head': git('rev-parse', 'HEAD'), 'commits': records})
    (OUT/'logs/git-history.txt').write_text(git('log', '--date=iso-strict', '--format=%h %ad %s')+'\n', encoding='utf-8')
    (OUT/'logs/git-diff-summary.txt').write_text(git('diff', base+'..HEAD', '--stat')+'\n', encoding='utf-8')
    (OUT/'logs/git-changed-files.txt').write_text(git('diff', base+'..HEAD', '--name-status')+'\n', encoding='utf-8')
    old = OUT/'screenshots/historical-baseline'
    old.mkdir(exist_ok=True)
    artifacts = []
    for name in ('dashboard.png', 'contract-library.png', 'contract-review.png', 'risk-register.png', 'comparison.png'):
        content = subprocess.check_output(['git', 'show', base+':docs/screenshots/'+name], cwd=ROOT)
        target = old/name
        target.write_bytes(content)
        artifacts.append({'path': target.relative_to(OUT).as_posix(), 'source_commit': base,
                          'source_path': 'docs/screenshots/'+name, 'provenance': 'historical baseline, not a fresh verification',
                          'sha256': hashlib.sha256(content).hexdigest()})
    write_json('historical-artifacts.json', artifacts)
    return base


def hosted_checks():
    import httpx
    results = {'captured_at': now(), 'base_url': 'https://contractlens.fastapicloud.dev', 'checks': []}
    with httpx.Client(base_url=results['base_url'], timeout=60) as client:
        for path, expected in (('/health', 200), ('/login', 200), ('/api/v1/auth/me', 401),
                               ('/.env', 404), ('/static/js/app.js', 200)):
            response = client.get(path)
            check = {'path': path, 'http_status': response.status_code, 'expected': expected,
                     'status': 'PASS' if response.status_code == expected else 'FAIL'}
            if path == '/health' and response.is_success:
                check['body'] = response.json()
                if check['body'] != {'status': 'ok', 'database': 'postgresql'}:
                    check['status'] = 'FAIL'
            if path == '/login':
                check['security_headers_present'] = {k: bool(response.headers.get(k)) for k in
                    ('content-security-policy', 'x-frame-options', 'x-content-type-options', 'cache-control')}
            results['checks'].append(check)
    results['status'] = 'PASS' if all(x['status'] == 'PASS' for x in results['checks']) else 'FAIL'
    results['note'] = 'Read-only requests. Session cookie and CSRF values are intentionally omitted.'
    write_json('hosted-checks.json', results)
    return results


def cloud_metadata():
    result = {'captured_at': now(), 'status': 'UNAVAILABLE'}
    try:
        from fastapi_cloud_cli.api import APIClient
        config = json.loads((ROOT/'.fastapicloud/cloud.json').read_text())
        app_id = config['app_id']
        with APIClient() as client:
            response = client.get('/apps/'+app_id)
            response.raise_for_status()
            app = response.json()
            response = client.get('/apps/'+app_id+'/deployments/', params={'limit': 20})
            response.raise_for_status()
            data = response.json()
            deployments = data.get('data', []) if isinstance(data, dict) else data
            variables = client.get_environment_variables(app_id=app_id).data
            response = client.get('/apps/'+app_id+'/connected-resources')
            response.raise_for_status()
            result.update(status='PASS', app_name=app['name'], public_url=app['url'],
                          maximum_replicas=app['effective_max_scale'], minimum_replicas=app['effective_min_scale'],
                          resource_tier=app['effective_resource_tier'], native_resource_count=response.json().get('count'),
                          environment_variables=[{'name': v.name, 'is_secret': v.is_secret} for v in variables],
                          openai_api_key_duplicated_in_host=any(v.name == 'OPENAI_API_KEY' for v in variables),
                          deployments=[{k: d.get(k) for k in ('id', 'status', 'created_at')} for d in deployments])
            if result['maximum_replicas'] != 1 or result['openai_api_key_duplicated_in_host']:
                result['status'] = 'FAIL'
    except Exception as exc:
        result['reason'] = 'Read-only control-plane lookup unavailable ('+type(exc).__name__+'). No credentials were recorded.'
    write_json('cloud-metadata.json', result)
    return result


def summary_render(results, commits):
    from playwright.sync_api import sync_playwright
    test = results['tests']
    rows = ''.join('<tr><td>'+html.escape(c['name'])+'</td><td>'+c['status']+'</td><td>'+str(c['duration_seconds'])+' s</td></tr>' for c in results['commands'])
    timeline = ''.join('<li><strong>'+html.escape(c['commit'][:7])+'</strong> '+html.escape(c['title'])+'</li>' for c in commits['commits'])
    page = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ContractLens evidence</title><style>
    *{{box-sizing:border-box}}body{{margin:0;background:#f2f6f5;color:#153f35;font:16px Arial,sans-serif}}main{{max-width:1180px;margin:auto;padding:48px}}header{{border-bottom:3px solid #078575;padding-bottom:24px}}h1{{font-size:38px;margin:10px 0}}h2{{font-size:22px;margin-top:32px}}p,li{{line-height:1.6}}.kpis{{display:flex;gap:18px;margin:26px 0}}.kpis div,section{{background:white;border:1px solid #d4e3dc;border-radius:12px;padding:22px}}.kpis div{{flex:1}}.kpis strong{{display:block;font-size:30px;margin-top:10px}}table{{width:100%;border-collapse:collapse}}td,th{{text-align:left;padding:12px;border-bottom:1px solid #e2ebe7}}.images{{display:grid;grid-template-columns:1fr 1fr;gap:20px}}figure{{margin:0;background:white;padding:12px;border:1px solid #d4e3dc;border-radius:10px}}img{{width:100%;height:340px;object-fit:contain;object-position:top}}figcaption{{padding:10px;font-size:13px}}.note{{font-size:14px;color:#50675f}}code{{font-family:monospace}}a{{color:#087c6d}}</style></head><body><main>
    <header><div>CONTRACTLENS / VERIFICATION EVIDENCE</div><h1>Commit history and working application</h1><p>Captured {html.escape(results['captured_at'])} (Asia/Calcutta)<br>Repository head <code>{commits['head'][:7]}</code> · <a href="https://contractlens.fastapicloud.dev">Hosted application</a></p></header>
    <div class="kpis"><div>Isolated tests passed<strong>{test['passed']}</strong></div><div>Tests skipped<strong>{test['skipped']}</strong></div><div>Recorded checks<strong>{results['status']}</strong></div></div>
    <section><h2>Changes reviewed</h2><ol>{timeline}</ol></section><h2>Fresh commands</h2><section><table><thead><tr><th>Check</th><th>Result</th><th>Duration</th></tr></thead><tbody>{rows}</tbody></table></section>
    <h2>Fresh browser evidence</h2><div class="images">
    <figure><img src="../screenshots/local-dashboard-desktop.png"><figcaption>Current local dashboard · synthetic disposable workspace</figcaption></figure>
    <figure><img src="../screenshots/local-contract-review.png"><figcaption>Current clause review · synthetic contract evidence</figcaption></figure>
    <figure><img src="../screenshots/local-version-comparison.png"><figcaption>Current version comparison · 30 versus 45 days</figcaption></figure>
    <figure><img src="../screenshots/hosted-login-mobile.png"><figcaption>Current hosted mobile login · public page only</figcaption></figure></div>
    <h2>Scope and limits</h2><section><p>Fresh evidence covers the current isolated suite, synthetic authenticated browser flows, public HTTPS endpoints, package assets, and the checks listed in the manifest.</p><p>Baseline screenshots are preserved separately with their original commit. Earlier migration totals and full Postgres test counts are labeled as session-reported results; their original stdout is unavailable.</p><p class="note">No paid model calls, real-user authenticated hosted workflows, load testing, or repeat bulk migration. No production user records changed. Keep the current job runner at one worker and maximum one replica.</p><p><a href="../manifest.json">Manifest and artifact hashes</a> · <a href="../results.json">Machine-readable results</a> · <a href="../commits.json">Commit details</a></p></section></main></body></html>'''
    target = OUT/'renders/evidence-summary.html'
    target.write_text(page, encoding='utf-8')
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        view = browser.new_page(viewport={'width': 1280, 'height': 1000}, device_scale_factor=1)
        view.goto(target.as_uri(), wait_until='networkidle')
        assert view.locator('img').evaluate_all('(images) => images.every(i => i.complete && i.naturalWidth > 0)')
        view.screenshot(path=str(OUT/'renders/evidence-summary.png'), full_page=True)
        browser.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live', action='store_true', help='Run live integration in disposable Supabase schemas and objects.')
    args = parser.parse_args()
    for folder in ('logs', 'screenshots', 'renders', 'artifacts'):
        (OUT/folder).mkdir(exist_ok=True)
    secrets = secret_values()
    base = history()
    versions = {}
    for package in ('fastapi', 'SQLAlchemy', 'psycopg', 'pytest', 'playwright', 'openai', 'fastapi-cloud-cli'):
        versions[package] = importlib.metadata.version(package)
    write_json('environment.json', {'captured_at': now(), 'timezone': 'Asia/Calcutta', 'python': platform.python_version(),
                                   'platform': platform.system(), 'packages': versions, 'environment_values_recorded': False})
    env = os.environ.copy()
    env.pop('CL_TEST_DATABASE', None)
    env.pop('CL_TEST_CLOUD', None)
    env.update(OPENAI_API_KEY='', PYTHONIOENCODING='utf-8')
    commands = [run('git-diff-check', ['git', 'diff', '--check'], secrets)]
    commands.append(run('pytest-isolated', [sys.executable, '-m', 'pytest', '-ra',
                         '--junitxml=codex-evidence-pack/logs/pytest-isolated.xml'], secrets, env=env))
    tests = junit_summary(OUT/'logs/pytest-isolated.xml', secrets)
    commands.append(run('browser-capture', [sys.executable, str(OUT/'capture_browser.py')], secrets, env=env, timeout=240))
    commands.append(run('package-build', [sys.executable, '-m', 'pip', 'wheel', '--no-deps',
                         '--wheel-dir', 'codex-evidence-pack/artifacts', '.'], secrets, env=env, timeout=180))
    wheel = OUT/'artifacts/contractlens-1.0.0-py3-none-any.whl'
    package_check = {'status': 'FAIL'}
    if wheel.is_file():
        with zipfile.ZipFile(wheel) as archive:
            names = archive.namelist()
            required = {p.relative_to(ROOT).as_posix() for p in (ROOT/'app').rglob('*') if p.is_file()
                        and '__pycache__' not in p.parts and p.suffix in ('.py', '.html', '.css', '.js', '.svg')}
            assert required.issubset(set(names))
            assert not any(n.startswith(('.env', 'data/', 'tests/', 'codex-evidence-pack/')) for n in names)
            for name in names:
                content = archive.read(name)
                assert not any(s.encode() in content for s in secrets), 'Sensitive value inside package'
        package_check = {'status': 'PASS', 'wheel': wheel.relative_to(OUT).as_posix(), 'entries': len(names),
                         'required_runtime_files': len(required), 'sha256': hashlib.sha256(wheel.read_bytes()).hexdigest()}
    write_json('package-checks.json', package_check)
    live_tests = None
    if args.live:
        live_env = env.copy()
        live_env.update(CL_TEST_DATABASE='postgres', CL_TEST_CLOUD='1')
        commands.append(run('pytest-supabase-live', [sys.executable, '-m', 'pytest', 'tests/test_supabase_live.py', '-ra',
                             '--junitxml=codex-evidence-pack/logs/pytest-supabase-live.xml'], secrets, env=live_env, timeout=600))
        live_tests = junit_summary(OUT/'logs/pytest-supabase-live.xml', secrets)
    hosted = hosted_checks()
    cloud = cloud_metadata()
    write_json('historical-session-results.json', {
        'provenance': 'Earlier conversation reports, not original saved stdout and not rerun bulk migration evidence.',
        'reports': [
            {'topic': 'Bulk migration', 'reported': '11,404 rows in 17 tables; 3 accounts, 104 contracts, 124 originals; source comparison and SHA-256 checks passed.'},
            {'topic': 'Full Supabase test run', 'reported': '97 tests passed in 892.92 seconds before later model tests were added.'},
            {'topic': 'Later isolated suite', 'reported': '99 passed, 1 live opt-in test skipped.'},
            {'topic': 'Deployment fixes', 'reported': 'Explicit package discovery fixed the first build; fastapi[standard] fixed the cloud launcher dependency.'},
        ], 'limitation': 'Do not present these reports as raw logs or as a new data migration verification.'})
    historical_log = ROOT/'data/.cloud-runtime-logs.json'
    if historical_log.is_file():
        messages = []
        def visit(value):
            if isinstance(value, dict):
                if isinstance(value.get('message'), str):
                    messages.append(value['message'])
                for k, v in value.items():
                    if k != 'message':
                        visit(v)
            elif isinstance(value, list):
                for item in value:
                    visit(item)
        visit(json.loads(historical_log.read_text()))
        (OUT/'logs/historical-cloud-launcher-failure.txt').write_text(
            'Historical runtime messages retained from the failed launcher deployment. Not a current failure.\n\n'
            +sanitize('\n'.join(messages), secrets), encoding='utf-8')
    commands.append(run('source-review', [sys.executable, str(OUT/'review_changes.py')], secrets))
    browser_result = OUT/'browser-results.json'
    browser_ok = browser_result.is_file() and json.loads(browser_result.read_text()).get('status') == 'PASS'
    results = {'captured_at': now(), 'status': 'PASS' if all(c['status'] == 'PASS' for c in commands)
               and hosted['status'] == 'PASS' and package_check['status'] == 'PASS' and browser_ok else 'FAIL',
               'commands': commands, 'tests': tests, 'live_tests': live_tests, 'hosted_status': hosted['status'],
               'cloud_metadata_status': cloud['status'], 'package_status': package_check['status'],
               'paid_model_calls': 0, 'production_user_records_modified': 0}
    write_json('results.json', results)
    commits = json.loads((OUT/'commits.json').read_text())
    if browser_ok:
        summary_render(results, commits)
    (OUT/'README.md').write_text(
        '# ContractLens evidence pack\n\n'
        f"Captured {results['captured_at']} (Asia/Calcutta). Repository head: `{commits['head']}`. Result: **{results['status']}**.\n\n"
        f"Fresh isolated suite: **{tests['passed']} passed, {tests['skipped']} skipped**. "
        +('Live Supabase integration was rerun in disposable schemas and objects.\n\n' if args.live else 'Live database mutation tests were not requested for this capture.\n\n')
        +'Open [the rendered summary](renders/evidence-summary.html) or [its PNG](renders/evidence-summary.png). '
        +'[manifest.json](manifest.json) inventories artifacts and hashes; [results.json](results.json) records fresh outcomes. '
        +'[commits.json](commits.json) records actual commits and changed paths. '
        +'[change-review.json](change-review.json) maps the source changes to artifacts and saved test names.\n\n'
        +'`screenshots/local-*` use disposable synthetic agreements. `screenshots/hosted-*` show current public pages. '
        +'`screenshots/historical-baseline/` contains screenshots extracted from the initial commit, with provenance in '
        +'[historical-artifacts.json](historical-artifacts.json). Earlier session reports are explicitly separated in '
        +'[historical-session-results.json](historical-session-results.json).\n\n'
        +'Reproduce from the repository root:\n\n```powershell\n'
        +'.\\.venv\\Scripts\\python.exe codex-evidence-pack/capture.py\n'
        +'# Optional: also use disposable live Supabase test schemas/objects.\n'
        +'.\\.venv\\Scripts\\python.exe codex-evidence-pack/capture.py --live\n```\n\n'
        +'No paid model calls or real-user authenticated hosted flows were tested. Bulk migration was not repeated. '
        +'The current job runner requires one worker and maximum one hosting replica. '
        +'The public endpoint does not cryptographically attest its source commit. '
        +'Credentials, cookies, decrypted secrets and private contracts are excluded. '
        +'The evidence directory is excluded from FastAPI Cloud uploads.\n', encoding='utf-8')
    text_extensions = {'.txt', '.json', '.xml', '.html', '.md', '.py'}
    for path in OUT.rglob('*'):
        if path.is_file() and path.suffix in text_extensions:
            content = path.read_text(encoding='utf-8')
            assert not any(secret in content for secret in secrets), 'Sensitive value found in '+path.name
    artifacts = []
    for path in sorted(OUT.rglob('*')):
        if path.is_file() and path.name != 'manifest.json' and '__pycache__' not in path.parts:
            artifacts.append({'path': path.relative_to(OUT).as_posix(), 'bytes': path.stat().st_size,
                              'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
    manifest = {'created_at': results['captured_at'], 'timezone': 'Asia/Calcutta', 'root': ROOT.name,
                'git_head': commits['head'], 'base_commit': base, 'git_status_short': git('status', '--short'),
                'result': results['status'], 'commands': commands, 'artifacts': artifacts,
                'not_tested': ['Paid OpenAI model calls and real vision OCR responses', 'Authenticated real-user workflows on the hosted app',
                               'Repeat bulk data migration and every migrated original checksum', 'Load testing or distributed workers'],
                'risk': 'Current jobs and throttling require one worker and maximum one replica. Baseline screenshots and session reports are historical, not fresh proof.',
                'safety': {'credential_scan': 'PASS', 'production_user_records_modified': 0, 'paid_model_calls': 0},
                'provenance_files': ['commits.json', 'historical-artifacts.json', 'historical-session-results.json']}
    write_json('manifest.json', manifest)
    print('Evidence pack: '+results['status']+'; '+str(len(artifacts))+' inventoried artifacts.', flush=True)
    return 0 if results['status'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
