"""OAuth provider endpoints fail closed until explicit credentials are configured."""
from urllib.parse import parse_qs, urlsplit

import pytest
from starlette.responses import Response
from sqlalchemy import select

from codepulse.oauth import OAuthFailure, Profile, _issue_login
from codepulse.storage import User, session
from test_audit_regressions import client


def test_oauth_providers_report_public_availability_without_disclosing_credentials(client, monkeypatch):
    for name in (
        'CODEPULSE_PUBLIC_BASE_URL',
        'CODEPULSE_OAUTH_GOOGLE_CLIENT_ID',
        'CODEPULSE_OAUTH_GOOGLE_CLIENT_SECRET',
        'CODEPULSE_OAUTH_MICROSOFT_CLIENT_ID',
        'CODEPULSE_OAUTH_MICROSOFT_CLIENT_SECRET',
        'CODEPULSE_OAUTH_GITHUB_CLIENT_ID',
        'CODEPULSE_OAUTH_GITHUB_CLIENT_SECRET',
    ):
        monkeypatch.delenv(name, raising=False)
    response = client.get('/api/auth/oauth/providers')
    assert response.status_code == 200
    assert response.json() == {'providers': {'google': False, 'microsoft': False, 'github': False},
                               'public_base_url': None}
    for provider in ('google', 'microsoft', 'github'):
        assert client.get(f'/api/auth/oauth/{provider}/start').status_code == 503


@pytest.mark.parametrize(('provider', 'host'), [
    ('google', 'accounts.google.com'),
    ('microsoft', 'login.microsoftonline.com'),
    ('github', 'github.com'),
])
def test_oauth_start_uses_pkce_and_keeps_secret_out_of_browser_redirect(client, monkeypatch,
                                                                        provider, host):
    monkeypatch.setenv('CODEPULSE_PUBLIC_BASE_URL', 'http://127.0.0.1:3000')
    monkeypatch.setenv(f'CODEPULSE_OAUTH_{provider.upper()}_CLIENT_ID', 'public-client-id')
    monkeypatch.setenv(f'CODEPULSE_OAUTH_{provider.upper()}_CLIENT_SECRET', 'test-only-client-secret')
    response = client.get(f'/api/auth/oauth/{provider}/start', follow_redirects=False)
    assert response.status_code == 302
    location = response.headers['location']
    query = parse_qs(urlsplit(location).query)
    assert urlsplit(location).netloc == host
    assert query['code_challenge_method'] == ['S256']
    assert query['response_type'] == ['code']
    assert query['client_id'] == ['public-client-id']
    assert 'test-only-client-secret' not in location
    cookie = response.headers['set-cookie'].lower()
    assert 'httponly' in cookie and 'samesite=lax' in cookie
    assert f'/api/auth/oauth/{provider}/callback' in cookie


@pytest.mark.parametrize('provider', ['google', 'microsoft', 'github'])
def test_oauth_callback_without_valid_state_does_not_create_a_session(client, monkeypatch, provider):
    assert client.post('/api/auth/logout').status_code == 200
    monkeypatch.setenv('CODEPULSE_PUBLIC_BASE_URL', 'http://127.0.0.1:3000')
    monkeypatch.setenv(f'CODEPULSE_OAUTH_{provider.upper()}_CLIENT_ID', 'configured-client-id')
    monkeypatch.setenv(f'CODEPULSE_OAUTH_{provider.upper()}_CLIENT_SECRET', 'configured-client-secret')
    response = client.get(f'/api/auth/oauth/{provider}/callback',
                          params={'code': 'not-used', 'state': 'invalid'},
                          follow_redirects=False)
    assert response.status_code == 303
    assert response.headers['location'] == 'http://127.0.0.1:3000/login?oauth=failed&oauth_error=oauth_state_invalid'
    assert client.get('/api/auth/me').status_code == 401


def test_oauth_does_not_bypass_disabled_production_registration(client, monkeypatch):
    monkeypatch.setenv('CODEPULSE_ENV', 'production')
    monkeypatch.delenv('CODEPULSE_PUBLIC_REGISTRATION', raising=False)
    with pytest.raises(OAuthFailure):
        _issue_login(Profile('google', 'provider-subject', 'new@example.test', True), Response())
    with session() as db:
        assert db.scalar(select(User).where(User.email == 'new@example.test')) is None
