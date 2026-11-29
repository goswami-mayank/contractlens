"""Capture synthetic local workflows and the public hosted login without real user data."""
import json
import os
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
os.environ.update(APP_ENV='test', DATABASE_URL='sqlite:///:memory:',
                  SUPABASE_DATABASE_URL='', SUPABASE_DB_URL='',
                  STORAGE_BACKEND='local', OPENAI_KEY_SOURCE='env',
                  OPENAI_API_KEY='', SEMANTIC_METADATA_ENABLED='false', SEED_DEMO='false')


def main():
    import uvicorn
    from playwright.sync_api import sync_playwright, expect
    from sqlalchemy.orm import sessionmaker
    import app.main as main_module
    import app.services as services
    from app.config import settings
    from app.database import Base, make_engine
    from app.security import get_db

    text = ('SIMULATED CONTRACT - NOT A LEGAL AGREEMENT\nMaster Service Agreement\n'
            'Supplier: Fictional Systems\nContract value: USD 100,000\n\n'
            '1. Payment Terms\nInvoices are payable within 30 days. Customer shall pay undisputed invoices.\n\n'
            '2. Liability\nTotal liability is limited to fees paid in the preceding 12 months.\n\n'
            '3. Additional Liability\nSupplier has unlimited liability for all claims.\n\n'
            '4. Schedule Payment\nPayment is due within 60 days.\n\n'
            '5. Data Protection\nSupplier must delete data within 30 days after termination.')
    screenshots = []
    checks = []
    errors = []
    failures = []
    original_factory = services.SessionLocal
    original_main_factory = main_module.SessionLocal
    original_submit = main_module.submit_job
    screenshot_dir = OUT/'screenshots'
    screenshot_dir.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='contractlens_evidence_') as temporary:
        engine = make_engine('sqlite:///'+(Path(temporary)/'evidence.db').as_posix())
        Base.metadata.create_all(engine)
        factory = sessionmaker(engine, expire_on_commit=False)
        services.SessionLocal = factory
        main_module.SessionLocal = factory
        main_module.submit_job = lambda document_id, *args: services.process_document(document_id)
        settings.upload_dir = str(Path(temporary)/'uploads')
        def database():
            with factory() as db:
                yield db
        main_module.app.dependency_overrides[get_db] = database
        sock = socket.socket()
        sock.bind(('127.0.0.1', 0))
        local_url = 'http://127.0.0.1:'+str(sock.getsockname()[1])
        server = uvicorn.Server(uvicorn.Config(main_module.app, lifespan='off', log_level='critical', access_log=False))
        thread = threading.Thread(target=server.run, kwargs={'sockets': [sock]}, daemon=True)
        thread.start()
        deadline = time.monotonic()+10
        while not server.started and thread.is_alive() and time.monotonic() < deadline:
            time.sleep(.02)
        assert server.started, 'Isolated evidence server did not start'
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(headless=True)
                context = browser.new_context(viewport={'width': 1440, 'height': 1000})
                page = context.new_page()
                page.set_default_timeout(30000)
                page.on('pageerror', lambda error: errors.append(str(error)))
                page.on('response', lambda response: failures.append(response.status) if response.status >= 500 else None)
                def capture(name, environment='isolated-synthetic'):
                    page.evaluate("""() => { if (window.Chart) Object.values(Chart.instances).forEach(c => {c.stop(); c.options.animation=false; c.update('none');}); }""")
                    path = screenshot_dir/name
                    page.screenshot(path=str(path), full_page=True, animations='disabled')
                    screenshots.append({'path': path.relative_to(OUT).as_posix(), 'environment': environment,
                                        'viewport': page.viewport_size, 'browser': 'Chromium', 'browser_version': browser.version,
                                        'provenance': 'fresh capture', 'synthetic_content': environment == 'isolated-synthetic'})
                def visit(path):
                    response = page.goto(local_url+path, wait_until='networkidle')
                    assert response.status == 200, path
                visit('/login')
                capture('local-login-desktop.png')
                page.locator('#auth-toggle').click()
                page.locator('[name=name]').fill('Evidence Reviewer')
                page.locator('[name=organization]').fill('Synthetic Evidence Workspace')
                page.locator('[name=email]').fill('evidence@example.test')
                page.locator('[name=password]').fill('Synthetic-evidence-password-2026!')
                page.locator('#auth-submit').click()
                page.wait_for_url('**/dashboard')
                page.wait_for_load_state('networkidle')
                checks.append({'name': 'Signup through frontend in disposable SQLite workspace', 'status': 'PASS'})
                visit('/upload')
                page.locator('#file-input').set_input_files({'name': 'synthetic-evidence-agreement.txt', 'mimeType': 'text/plain', 'buffer': text.encode()})
                page.locator('#upload-submit').click()
                page.locator('#upload-results').get_by_role('link', name='Open contract').click()
                page.wait_for_url('**/contracts/*')
                page.wait_for_load_state('networkidle')
                docs = context.request.get(local_url+'/api/v1/documents').json()['items']
                first = docs[0]
                cid = first['contract_id']
                assert first['status'] in ('COMPLETED', 'NEEDS_REVIEW')
                assert context.request.get(local_url+'/api/v1/documents/'+first['id']+'/download').body() == text.encode()
                checks.append({'name': 'Frontend upload, synchronous analysis and byte-identical original download', 'status': 'PASS'})
                csrf = context.request.get(local_url+'/api/v1/auth/csrf').json()['csrf']
                version = context.request.post(local_url+'/api/v1/documents/upload', headers={'X-CSRF-Token': csrf}, multipart={
                    'files': {'name': 'synthetic-evidence-agreement-v2.txt', 'mimeType': 'text/plain', 'buffer': text.replace('within 30 days', 'within 45 days').encode()},
                    'contract_id': cid,
                })
                assert version.status == 200
                second = version.json()['items'][0]
                assert 'error' not in second
                for route, name in [('dashboard','local-dashboard-desktop.png'), ('contracts','local-contract-library.png'),
                                    ('risks','local-risk-register.png'), ('reviews','local-review-queue.png'),
                                    ('settings','local-settings.png')]:
                    visit('/'+route)
                    capture(name)
                visit('/contracts/'+cid)
                expect(page.locator('.clause-accordion').first).to_be_visible()
                page.locator('.clause-accordion').first.locator('summary').click()
                capture('local-contract-review.png')
                visit('/compare')
                page.locator('#compare-form [name=left_id]').select_option(first['id'])
                page.locator('#compare-form [name=right_id]').select_option(second['document_id'])
                page.locator('#compare-form').get_by_role('button', name='Compare', exact=True).click()
                expect(page.locator('.comparison-row').first).to_be_visible()
                capture('local-version-comparison.png')
                checks.append({'name': 'Dashboard, library, risks, reviews, settings, clauses and two-version comparison', 'status': 'PASS'})
                page.set_viewport_size({'width': 390, 'height': 844})
                visit('/dashboard')
                assert not page.evaluate('document.documentElement.scrollWidth > innerWidth + 1')
                capture('local-dashboard-mobile.png')
                page.get_by_role('button', name='Toggle navigation').click()
                expect(page.locator('#sidebar')).to_have_class('sidebar open')
                capture('local-navigation-mobile.png')
                checks.append({'name': 'Mobile dashboard width and navigation', 'status': 'PASS'})
                context.close()
                hosted = browser.new_context(viewport={'width': 1440, 'height': 1000})
                page = hosted.new_page()
                page.set_default_timeout(45000)
                page.on('pageerror', lambda error: errors.append(str(error)))
                response = page.goto('https://contractlens.fastapicloud.dev/login', wait_until='networkidle', timeout=60000)
                assert response.status == 200
                expect(page.locator('#auth-submit')).to_be_visible()
                capture('hosted-login-desktop.png', 'hosted-public-read-only')
                page.locator('#auth-toggle').click()
                expect(page.locator('[name=organization]')).to_be_visible()
                capture('hosted-signup-desktop.png', 'hosted-public-read-only')
                page.locator('#auth-toggle').click()
                page.set_viewport_size({'width': 390, 'height': 844})
                assert not page.evaluate('document.documentElement.scrollWidth > innerWidth + 1')
                capture('hosted-login-mobile.png', 'hosted-public-read-only')
                cookie = next(c for c in hosted.cookies() if c['name'] == 'contractlens_session')
                assert cookie['secure'] and cookie['httpOnly'] and cookie['sameSite'] == 'Strict'
                assert hosted.request.get('https://contractlens.fastapicloud.dev/api/v1/auth/me').status == 401
                assert hosted.request.get('https://contractlens.fastapicloud.dev/.env').status == 404
                checks.append({'name': 'Hosted login/signup rendering, mobile layout, secure session flags and protected routes', 'status': 'PASS'})
                hosted.close()
                browser.close()
            assert not errors, 'Browser JavaScript errors occurred'
            assert not failures, 'Isolated server returned an HTTP 5xx response'
        finally:
            server.should_exit = True
            thread.join(timeout=10)
            sock.close()
            main_module.app.dependency_overrides.clear()
            services.SessionLocal = original_factory
            main_module.SessionLocal = original_main_factory
            main_module.submit_job = original_submit
            engine.dispose()
    result = {'status': 'PASS', 'checks': checks, 'screenshots': screenshots, 'javascript_errors': errors,
              'http_5xx_errors': failures, 'production_accounts_created': 0, 'production_contracts_changed': 0,
              'paid_model_calls': 0, 'note': 'All authenticated screenshots use disposable synthetic data. Hosted captures use public pages only.'}
    (OUT/'browser-results.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
    print('Browser evidence: '+str(len(checks))+' checks passed; '+str(len(screenshots))+' fresh screenshots; no production records changed.')


if __name__ == '__main__':
    main()
