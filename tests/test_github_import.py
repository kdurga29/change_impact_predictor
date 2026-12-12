import io
import json
import zipfile

import pytest
from fastapi.testclient import TestClient

from codepulse import api, integrations


def test_large_public_repository_is_rejected_before_archive_download(monkeypatch):
    calls = []

    def fake_fetch(url, limit):
        calls.append((url, limit))
        return json.dumps({'default_branch': 'main', 'size': 565501}).encode()

    monkeypatch.setattr(integrations, 'fetch', fake_fetch)
    with pytest.raises(ValueError, match='exceeds Render.*12 MB archive budget'):
        integrations.github_archive('https://github.com/kdurga29/TexVision-AI')
    assert len(calls) == 1
    assert calls[0][1] == 1_000_000


def test_github_error_is_returned_without_generic_message(monkeypatch):
    monkeypatch.setattr(api, 'github_archive', lambda url, ref: (_ for _ in ()).throw(
        ValueError('GitHub reports this repository is about 552.2 MB and it exceeds Render’s 12 MB archive budget.')))
    with TestClient(api.app) as client:
        response = client.post('/api/github', json={'url': 'https://github.com/kdurga29/TexVision-AI'})
    assert response.status_code == 400
    assert '552.2 MB' in response.json()['detail']
    assert 'Repository import failed.' not in response.json()['detail']


def test_zip_import_still_accepts_small_source_archive():
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w') as archive:
        archive.writestr('repo/main.py', 'def main():\n    return 1\n')
    with TestClient(api.app) as client:
        response = client.post('/api/import', content=stream.getvalue())
    assert response.status_code == 200
    assert response.json()['symbols'] == ['main.main']
