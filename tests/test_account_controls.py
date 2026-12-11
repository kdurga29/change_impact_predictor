"""Kinde owns account credentials and session lifecycle."""
from fastapi.testclient import TestClient

from codepulse import api
from kinde_test_auth import install_kinde_claims, sign_in, sign_out


def test_local_password_and_recovery_controls_are_not_exposed():
    with TestClient(api.app) as client:
        assert client.post('/api/auth/password', json={}).status_code in {404, 405}
        assert client.post('/api/auth/recovery-codes', json={}).status_code in {404, 405}
        assert client.post('/api/auth/recover', json={}).status_code in {404, 405}
        assert client.get('/api/auth/sessions').status_code in {404, 405}


def test_kinde_authenticated_requests_use_server_identity(tmp_path, monkeypatch):
    install_kinde_claims(monkeypatch)
    monkeypatch.setenv('CODEPULSE_DATABASE_URL', 'sqlite:///' + str(tmp_path / 'kinde-controls.db'))
    from codepulse import storage
    storage.database.cache_clear()
    try:
        with TestClient(api.app) as client:
            sign_in(client, 'kinde-controls@example.test')
            assert client.get('/api/auth/me').json()['password_sign_in_available'] is False
            sign_out(client)
            assert client.get('/api/auth/me').status_code == 401
    finally:
        storage.database()[0].dispose()
        storage.database.cache_clear()
