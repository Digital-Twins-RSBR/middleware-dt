"""Standalone UI checks with Django/Ninja installed; no project databases/services.

Run: python3 scenarios/test_docs_ui.py
"""
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from django.conf import settings

settings.configure(
    SECRET_KEY='ui-tests-only', DEBUG=True, ROOT_URLCONF=__name__,
    ALLOWED_HOSTS=['testserver'], STATIC_URL='/static/',
    DATABASES={'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}},
    INSTALLED_APPS=[
        'django.contrib.admin.apps.SimpleAdminConfig', 'django.contrib.auth',
        'django.contrib.contenttypes', 'django.contrib.sessions',
        'django.contrib.messages', 'django.contrib.staticfiles', 'ninja',
    ],
    MIDDLEWARE=[
        'django.contrib.sessions.middleware.SessionMiddleware',
        'django.middleware.csrf.CsrfViewMiddleware',
        'django.contrib.auth.middleware.AuthenticationMiddleware',
        'django.contrib.messages.middleware.MessageMiddleware',
    ],
    TEMPLATES=[{
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [str(ROOT / 'templates'), str(ROOT / 'core/templates')],
        'APP_DIRS': True,
        'OPTIONS': {'context_processors': [
            'django.template.context_processors.request',
            'django.contrib.auth.context_processors.auth',
            'django.contrib.messages.context_processors.messages',
        ]},
    }],
)

import django
django.setup()

from django.contrib import admin
import django.contrib.auth.admin  # Register native auth screens without project autodiscovery.
from django.http import HttpResponse
from django.test import Client, RequestFactory, SimpleTestCase
from django.urls import path
from ninja import NinjaAPI
from core.docs import MidDiTSSwagger

api = NinjaAPI(title='MidDiTS API', docs=MidDiTSSwagger())


@api.get('/example', tags=['Core'])
def example(request):
    return {'ok': True}


@api.get('/devices-example', tags=['Facade'])
def devices_example(request):
    return {'ok': True}


@api.get('/twins-example', tags=['Orchestrator'])
def twins_example(request):
    return {'ok': True}


urlpatterns = [
    path('', lambda request: HttpResponse('home'), name='index'),
    path('admin/', admin.site.urls), path('api/', api.urls),
]


class DocumentationUITests(SimpleTestCase):
    def test_anonymous_docs_use_local_assets_and_admin_link(self):
        response = self.client.get('/api/docs')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'MidDiTS · API Explorer')
        self.assertContains(response, 'Visitante')
        self.assertContains(response, '/admin/login/?next=/api/docs')
        self.assertContains(response, '/static/ninja/swagger-ui-bundle.js')
        self.assertContains(response, '/static/middts/docs.js')
        self.assertContains(response, 'href="/api/openapi.json"')

    def test_authenticated_identity_is_escaped_and_token_not_confused_with_session(self):
        request = RequestFactory().get('/api/docs')
        request.user = SimpleNamespace(
            is_authenticated=True, is_staff=True, is_superuser=False,
            get_username=lambda: '<script>alert(1)</script>',
        )
        html = api.docs.render_page(request, api).content.decode()
        self.assertIn('&lt;script&gt;alert(1)&lt;/script&gt;', html)
        self.assertNotIn('<script>alert(1)</script>', html)
        self.assertIn('Sessão Django', html)
        self.assertIn('JWT não configurado', html)

    def test_admin_login_preserves_form_csrf_and_next(self):
        response = self.client.get('/admin/login/?next=/admin/auth/user/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Bem-vindo ao MidDiTS')
        self.assertContains(response, '/static/middts/logo.svg')
        self.assertContains(response, '/static/middts/admin.css')
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
        self.assertContains(response, 'name="username"')
        self.assertContains(response, 'name="password"')
        self.assertContains(response, 'value="/admin/auth/user/"')

    def test_admin_login_still_requires_csrf(self):
        response = Client(enforce_csrf_checks=True).post('/admin/login/', {
            'username': 'test', 'password': 'test',
        })
        self.assertEqual(response.status_code, 403)

    def test_admin_dashboard_uses_branding_and_keeps_navigation(self):
        from django.contrib.auth.models import User
        from django.contrib.admin.models import LogEntry
        request = RequestFactory().get('/admin/')
        request.user = User(pk=1, username='admin', is_active=True, is_staff=True, is_superuser=True)
        response = admin.site.index(request)
        response.context_data['log_entries'] = LogEntry.objects.none()
        response.render()
        self.assertContains(response, 'middts-brand')
        self.assertContains(response, 'API Explorer')
        self.assertContains(response, '/admin/auth/user/')
        self.assertContains(response, '/admin/logout/')

    def test_swagger_exploration_settings(self):
        config = api.docs.settings
        self.assertTrue(config['filter'])
        self.assertTrue(config['displayRequestDuration'])
        self.assertFalse(config['persistAuthorization'])
        self.assertEqual(config['docExpansion'], 'list')


if __name__ == '__main__':
    unittest.main()
