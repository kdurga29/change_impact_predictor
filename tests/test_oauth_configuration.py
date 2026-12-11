"""Legacy provider routes remain absent; providers are configured in Kinde."""
from fastapi.testclient import TestClient

from codepulse import api


def test_legacy_oauth_routes_are_not_registered():
    active_paths = {route.path for route in api.app.routes if getattr(route, 'path', None)}
    assert not any(path.startswith('/api/auth/oauth') for path in active_paths)
    with TestClient(api.app) as client:
        assert client.get('/api/auth/oauth/providers').status_code in {404, 405}
        for provider in ('google', 'microsoft', 'github'):
            assert client.get(f'/api/auth/oauth/{provider}/start').status_code in {404, 405}
