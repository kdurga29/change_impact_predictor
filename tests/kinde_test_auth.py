"""Test-only Kinde identity adapter.

Production still validates real RS256/JWKS tokens. This adapter replaces only
the network JWKS lookup in unit/integration tests and exercises the normal
FastAPI current_user -> _kinde_user ownership path.
"""
from urllib.parse import quote, unquote

from codepulse import security


def install_kinde_claims(monkeypatch):
    def claims(token, request_id='unknown'):
        prefix = 'test-kinde-'
        if not isinstance(token, str) or not token.startswith(prefix):
            raise security.HTTPException(401, 'Invalid Kinde access token.')
        email = unquote(token[len(prefix):])
        return {'sub': prefix + email, 'email': email, 'email_verified': True}

    monkeypatch.setattr(security, '_kinde_claims', claims)


def sign_in(client, email):
    client.headers['Authorization'] = 'Bearer test-kinde-' + quote(email, safe='@._+-')
    response = client.get('/api/auth/me')
    assert response.status_code == 200, response.text
    return response


def sign_out(client):
    client.headers.pop('Authorization', None)
