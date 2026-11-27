"""Optional Playwright check: python3 scenarios/check_docs_browser.py.
All HTTP responses are served by Django test client or local static files.
No running middleware, database or IoT services are used.
"""
import sys
from pathlib import Path

import test_docs_ui as ui
from django.test import Client
from playwright.sync_api import sync_playwright, expect
client = Client()
root = Path(__file__).resolve().parents[1]
import django
import ninja
import shutil
import tempfile
output_dir = Path(tempfile.gettempdir())
requests_seen = []
def route_request(route):
    from urllib.parse import urlparse
    path = urlparse(route.request.url).path
    if path.startswith('/static/'):
        relative = path[len('/static/'):]
        for directory in [root/'core/static', Path(ninja.__file__).parent/'static', Path(django.__file__).parent/'contrib/admin/static']:
            target = directory/relative
            if target.is_file():
                import mimetypes
                route.fulfill(body=target.read_bytes(), content_type=mimetypes.guess_type(str(target))[0] or 'application/octet-stream')
                return
        route.fulfill(status=404)
        return
    if path == '/api/example':
        requests_seen.append(route.request.headers)
    if path == '/admin/':
        from django.contrib import admin
        from django.contrib.auth.models import User
        from django.contrib.admin.models import LogEntry
        from django.test import RequestFactory
        request = RequestFactory().get('/admin/')
        request.user = User(pk=1, username='admin', is_active=True, is_staff=True, is_superuser=True)
        response = admin.site.index(request)
        response.context_data['log_entries'] = LogEntry.objects.none()
        response.render()
    else:
        response = client.get(path)
    route.fulfill(body=response.content, status=response.status_code, content_type=response.get('Content-Type', 'text/html'))
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=shutil.which('google-chrome'), headless=True, args=['--no-sandbox'])
    page = browser.new_page(viewport={'width':1440,'height':1100}, device_scale_factor=1)
    errors=[]
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.route('**/*', route_request)
    page.goto('http://testserver/api/docs')
    page.wait_for_timeout(1500)
    page.locator('.opblock').first.wait_for(timeout=5000)
    page.get_by_role('textbox', name='Buscar endpoints').fill('/api/example')
    expect(page.locator('.opblock')).to_have_count(1)
    page.get_by_role('textbox', name='Buscar endpoints').fill('no-such-endpoint')
    expect(page.locator('.opblock')).to_have_count(0)
    page.get_by_role('textbox', name='Buscar endpoints').fill('')
    for tag in ['Core', 'Facade', 'Orchestrator']:
        heading = page.locator(f'#operations-tag-{tag}')
        heading.click()  # Close the tag before navigating to it.
        page.get_by_role('textbox', name='Buscar endpoints').fill('no-such-endpoint')
        expect(page.locator('.opblock')).to_have_count(0)
        page.locator(f'.resource[href="#/{tag}"]').click()
        expect(page.get_by_role('textbox', name='Buscar endpoints')).to_have_value('')
        expect(heading).to_be_focused()
        expect(heading.locator('..').locator('.opblock')).to_be_visible()
    page.evaluate('window.scrollTo(0, 0)')
    page.screenshot(path=str(output_dir/'middts-api-docs-desktop.png'), full_page=True)
    page.locator('summary').click()
    page.locator('#access-token').fill('Bearer test-access-token')
    page.get_by_role('button', name='Usar token').click()
    assert page.locator('#access-token').input_value() == ''
    page.locator('#operations-tag-Core').locator('..').locator('.opblock-summary').click()
    page.get_by_role('button', name='Try it out').click()
    page.get_by_role('button', name='Execute', exact=True).click()
    page.wait_for_timeout(500)
    assert requests_seen[-1].get('authorization') == 'Bearer test-access-token', requests_seen
    page.get_by_role('button', name='Limpar', exact=True).click()
    page.get_by_role('button', name='Execute', exact=True).click()
    page.wait_for_timeout(500)
    assert 'authorization' not in requests_seen[-1], requests_seen
    assert page.evaluate('localStorage.length') == 0
    page.set_viewport_size({'width':390,'height':844})
    page.goto('http://testserver/api/docs')
    page.locator('.opblock').first.wait_for()
    page.locator('.resource[href="#/Facade"]').click()
    expect(page.locator('#operations-tag-Facade')).to_be_focused()
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'docs horizontal overflow'
    page.screenshot(path=str(output_dir/'middts-api-docs-mobile.png'), full_page=True)
    page.goto('http://testserver/admin/login/')
    page.locator('#login-form').wait_for()
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'login horizontal overflow'
    page.screenshot(path=str(output_dir/'middts-admin-login-mobile.png'), full_page=True)
    page.set_viewport_size({'width':1440,'height':1000})
    page.screenshot(path=str(output_dir/'middts-admin-login-desktop.png'), full_page=True)
    page.goto('http://testserver/admin/')
    page.locator('.middts-brand').wait_for()
    page.screenshot(path=str(output_dir/'middts-admin-dashboard.png'), full_page=True)
    assert not errors, errors
    print('Browser checks passed: module cards expand, clear filters and focus targets; JWT applied and cleared; no persistent token storage; mobile has no horizontal overflow; admin login rendered; no JavaScript errors.')
    browser.close()
