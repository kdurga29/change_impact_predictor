import pytest
from codepulse.integrations import github_archive,retrieve,assistant,valid_github_ref
from fastapi.testclient import TestClient
from codepulse.api import app

def test_retrieval():
    r=retrieve({'shop.py':'def checkout():\n return 1','other.py':'def tax(): return 2'},'checkout')
    assert r[0]['file']=='shop.py'

def test_url_restriction():
    for url in ['http://github.com/a/b','https://evil.com/a/b','https://github.com@evil.com/a/b']:
        with pytest.raises(ValueError): github_archive(url)

def test_github_ref_validation_accepts_valid_punctuation_and_rejects_path_syntax(monkeypatch):
    requested=[]
    monkeypatch.setattr('codepulse.integrations.fetch',lambda url,limit: requested.append(url) or b'archive')
    ref='feature/fix+retry@2'
    assert valid_github_ref(ref)
    assert github_archive('https://github.com/owner/repository',ref)==b'archive'
    assert requested[-1].endswith('/zip/feature%2Ffix%2Bretry%402')
    for invalid in ('', '@', '../main', '.hidden', 'main/', 'foo//bar', 'foo.lock', 'main?download=1'):
        assert not valid_github_ref(invalid)

def test_explain(monkeypatch):
    monkeypatch.delenv('CODEPULSE_OLLAMA_MODEL',raising=False)
    r=TestClient(app).post('/api/explain',json={'files':{'shop.py':'def checkout(): return 1'},'query':'checkout'})
    assert r.status_code==200 and r.json()['mode']=='retrieval only'
