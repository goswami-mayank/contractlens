"""Browser checks against a real HTTP server and an isolated database."""
import socket
import threading
import time
import pytest
import uvicorn
from playwright.sync_api import sync_playwright, expect
from sqlalchemy import select
from app.main import app
from app.database import User
from app.security import verify_password
from app.services import process_document
from test_processing import TEXT


@pytest.fixture
def browser_server(workspace, monkeypatch):
    # Complete synthetic TXT analysis deterministically; never call a paid API.
    monkeypatch.setattr('app.main.submit_job', lambda document_id, *a: process_document(document_id))
    sock = socket.socket()
    sock.bind(('127.0.0.1', 0))
    port = sock.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, lifespan='off', log_level='critical', access_log=False))
    thread = threading.Thread(target=server.run, kwargs={'sockets': [sock]}, daemon=True)
    thread.start()
    deadline = time.monotonic()+10
    while not server.started and thread.is_alive() and time.monotonic() < deadline:
        time.sleep(.01)
    assert server.started
    try:
        yield 'http://127.0.0.1:'+str(port)
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        sock.close()


def test_browser_signup_login_upload_review_and_mobile(browser_server, workspace, tmp_path):
    errors, failed = [], []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        context = browser.new_context(viewport={'width': 1440, 'height': 1000}, accept_downloads=True)
        page = context.new_page()
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.on('response', lambda response: failed.append(response.url) if response.status >= 500 else None)
        page.goto(browser_server+'/dashboard', wait_until='networkidle')
        expect(page).to_have_url(browser_server+'/login')
        page.locator('#auth-toggle').click()
        page.locator('[name=name]').fill('Browser Reviewer')
        page.locator('[name=organization]').fill('Browser Test Organization')
        page.locator('[name=email]').fill('browser@example.test')
        password = 'Browser-synthetic-password-2026!'
        page.locator('[name=password]').fill(password)
        page.locator('#auth-submit').click()
        page.wait_for_url('**/dashboard')
        with workspace() as db:
            user = db.scalar(select(User).where(User.email == 'browser@example.test'))
            assert user and user.password_hash != password
            assert verify_password(user.password_hash, password)
        page.locator('#logout').click()
        page.wait_for_url('**/login')
        import base64, json
        cookie = next(c['value'] for c in context.cookies() if c['name'] == 'contractlens_session')
        session = json.loads(base64.b64decode(cookie.split('.')[0]))
        assert page.locator('meta[name="csrf-token"]').get_attribute('content') == session['csrf'], 'Login page CSRF must match the signed browser session after logout'
        page.locator('[name=email]').fill('browser@example.test')
        page.locator('[name=password]').fill('wrong-password')
        page.locator('#auth-submit').click()
        expect(page.locator('#auth-error')).to_contain_text('Email or password is incorrect')
        page.locator('[name=email]').fill('BROWSER@example.test')
        page.locator('[name=password]').fill(password)
        page.locator('#auth-submit').click()
        page.wait_for_url('**/dashboard')
        page.goto(browser_server+'/upload', wait_until='networkidle')
        page.locator('#file-input').set_input_files({'name': 'browser-agreement.txt', 'mimeType': 'text/plain', 'buffer': TEXT.encode()})
        page.locator('#upload-submit').click()
        page.locator('#upload-results').get_by_role('link', name='Open contract').click()
        page.wait_for_url('**/contracts/*')
        expect(page.locator('h1')).to_contain_text('browser-agreement')
        expect(page.locator('.clause-accordion').first).to_be_visible()
        page.locator('.clause-accordion').first.locator('summary').click()
        expect(page.locator('.clause-accordion').first.locator('.clause-evidence')).to_be_visible()
        documents = context.request.get(browser_server+'/api/v1/documents').json()['items']
        original = context.request.get(browser_server+'/api/v1/documents/'+documents[0]['id']+'/download')
        assert original.status == 200 and original.body() == TEXT.encode()
        for path in ('analytics', 'contracts', 'clauses', 'risks', 'reviews', 'obligations', 'compare', 'assistant', 'reports', 'settings', 'audit'):
            response = page.goto(browser_server+'/'+path, wait_until='networkidle')
            assert response.status == 200, path
            expect(page.locator('h1')).to_be_visible()
        page.set_viewport_size({'width': 390, 'height': 844})
        page.goto(browser_server+'/dashboard', wait_until='networkidle')
        page.get_by_role('button', name='Toggle navigation').click()
        expect(page.locator('#sidebar')).to_have_class('sidebar open')
        assert not page.evaluate('document.documentElement.scrollWidth > innerWidth + 1')
        page.screenshot(path=str(tmp_path/'mobile-dashboard.png'), full_page=True)
        assert errors == []
        assert failed == []
        browser.close()
