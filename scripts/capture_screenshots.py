"""Capture the running synthetic demo with Playwright; never use personal contracts."""
import argparse
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent


def capture(base_url='http://127.0.0.1:8000'):
    output = ROOT / 'docs' / 'screenshots'
    output.mkdir(parents=True, exist_ok=True)
    errors = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        context = browser.new_context(viewport={'width': 1600, 'height': 1100}, device_scale_factor=1)
        page = context.new_page()
        page.on('pageerror', lambda error: errors.append(str(error)))

        def visit(path):
            response = page.goto(base_url.rstrip('/') + path, wait_until='networkidle')
            if not response or response.status != 200:
                raise RuntimeError(f'Page failed to load: {path}')
            page.locator('h1').wait_for()

        def screenshot(name):
            page.evaluate('document.fonts.ready')
            page.evaluate("""() => {
                if (window.Chart) {
                    Object.values(Chart.instances).forEach(chart => {
                        chart.stop();
                        chart.options.animation = false;
                        chart.update('none');
                    });
                }
            }""")
            page.screenshot(path=str(output / name), full_page=False, animations='disabled')
            print('Captured docs/screenshots/' + name)

        page.goto(base_url.rstrip('/') + '/login', wait_until='networkidle')
        page.get_by_role('button', name='Explore demo workspace').click()
        page.wait_for_url('**/dashboard')
        page.wait_for_load_state('networkidle')
        page.locator('#portfolio-chart').wait_for()
        screenshot('dashboard.png')

        contracts_response = context.request.get(base_url + '/api/v1/contracts?page_size=100')
        contracts = contracts_response.json()['items']
        synthetic_ids = {c['id'] for c in contracts if c['simulated']}
        if not synthetic_ids:
            raise RuntimeError('A simulated demo portfolio is required for safe screenshots.')

        visit('/contracts')
        page.locator('.contracts-table tbody tr').first.wait_for()
        screenshot('contract-library.png')

        documents = []
        for page_number in range(1, 11):
            batch = context.request.get(base_url + f'/api/v1/documents?page={page_number}').json()['items']
            documents.extend(batch)
            if len(batch) < 50:
                break
        grouped = {}
        for doc in documents:
            if doc['contract_id'] in synthetic_ids:
                grouped.setdefault(doc['contract_id'], []).append(doc)
        versions = next((sorted(items, key=lambda d: d['version']) for items in grouped.values() if len(items) >= 2), None)
        contract_id = versions[0]['contract_id'] if versions else next(iter(synthetic_ids))
        visit('/contracts/' + contract_id)
        clause = page.locator('.clause-accordion[data-category="Limitation of Liability"]').first
        if clause.count():
            clause.locator('summary').click()
            clause.evaluate("""element => {
                const list = element.closest('.inspector-list');
                list.scrollTop += element.getBoundingClientRect().top - list.getBoundingClientRect().top;
            }""")
        page.evaluate('window.scrollTo(0, 0)')
        screenshot('contract-review.png')

        visit('/risks')
        page.locator('.risk-matrix').wait_for()
        screenshot('risk-register.png')

        if not versions:
            raise RuntimeError('Two simulated document versions are required for the comparison screenshot.')
        visit('/compare')
        page.locator('#compare-form [name=left_id]').select_option(versions[0]['id'])
        page.locator('#compare-form [name=right_id]').select_option(versions[-1]['id'])
        page.locator('#compare-form').get_by_role('button', name='Compare', exact=True).click()
        page.locator('.comparison-row').first.wait_for()
        screenshot('comparison.png')

        # Exercise the mobile navigation and confirm it does not overflow horizontally.
        page.set_viewport_size({'width': 390, 'height': 844})
        visit('/dashboard')
        page.get_by_role('button', name='Toggle navigation').click()
        if not page.locator('#sidebar').evaluate("el => el.classList.contains('open')"):
            raise RuntimeError('Mobile navigation did not open.')
        if page.evaluate('document.documentElement.scrollWidth > window.innerWidth + 1'):
            raise RuntimeError('The mobile dashboard overflows horizontally.')
        browser.close()
    if errors:
        raise RuntimeError('Browser JavaScript errors: ' + '; '.join(errors))
    print('Playwright checks passed: demo login, five screens, comparison, mobile navigation; no JavaScript errors.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--base-url', default='http://127.0.0.1:8000')
    capture(parser.parse_args().base_url)
