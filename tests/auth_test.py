"""Test adapter for the signed Auth.js-to-FastAPI identity contract."""
from urllib.parse import quote, unquote

from codepulse import security


def install_auth_claims(monkeypatch):
    def claims(token, request_id='unknown'):
        prefix = 'test-auth-'
        if not isinstance(token, str) or not token.startswith(prefix):
            raise security.HTTPException(401, 'Invalid OAuth session.')
        email = unquote(token[len(prefix):])
        return {'sub': 'subject-' + email, 'provider': 'google', 'email': email, 'email_verified': True}

    monkeypatch.setattr(security, '_authjs_claims', claims)


def sign_in(client, email):
    client.headers['Authorization'] = 'Bearer test-auth-' + quote(email, safe='@._+-')
    response = client.get('/api/auth/me')
    assert response.status_code == 200, response.text
    return response


def sign_out(client):
    client.headers.pop('Authorization', None)
