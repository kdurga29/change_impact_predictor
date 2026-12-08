"""Real local inference/container checks. No model or runner mocks are accepted."""
import io
import json
import os
import uuid
import zipfile
from pathlib import Path
import pytest

pytestmark=pytest.mark.skipif(os.getenv('CODEPULSE_VALIDATE_RUNTIME')!='1',reason='Opt in with provisioned local LLM and attested Docker runtime.')

FILES={'core.py':'def total(a, b):\n    return a + b\n',
       'test_core.py':'from core import total\ndef test_total(): assert total(2,3)==5\ndef test_zero(): assert total(0,0)==0\n'}


def test_actual_agentic_inference_uses_tools_and_citations():
    from codepulse.workflow import investigate
    result=investigate(FILES,'core.total','Trace the total function and recommend its regression tests. Cite source.',agentic=True)
    assert result['agent_status']=='completed',result
    assert result['planning_generation']['provider']=='ollama'
    assert result['planning_generation']['generated_tokens']>0
    assert any(step.get('selected_by')=='local model, validated allowlist' for step in result['trace'])
    assert result['trace'][-1]['detail']['mode'].startswith('local model'),result
    assert result['trace'][-1]['detail']['citations_in_answer']
    assert result['repository_modified'] is False
    Path('docs/benchmarks/llm-investigation.json').write_text(json.dumps(result,indent=2),encoding='utf-8')


def test_actual_isolated_differential_verification():
    from codepulse.verification import verify_candidate
    changed=dict(FILES,**{'core.py':FILES['core.py'].replace('a + b','a - b')})
    result=verify_candidate(FILES,changed,'core.py',FILES['core.py'],['test_core.py'],approved=True)
    assert result['verified'] and result['same_test_inventory']
    assert len(result['regressions'])==1


def test_actual_authenticated_generated_patch_approval_and_tests(tmp_path,monkeypatch):
    from fastapi.testclient import TestClient
    from codepulse.api import app
    from codepulse import storage,security
    monkeypatch.setenv('CODEPULSE_DATABASE_URL','sqlite:///'+str(tmp_path/'runtime.db'))
    monkeypatch.setenv('CODEPULSE_ENV','development')
    monkeypatch.delenv('CODEPULSE_REDIS_URL',raising=False)
    storage.database.cache_clear()
    security._buckets.clear()
    def archive(files):
        buffer=io.BytesIO()
        with zipfile.ZipFile(buffer,'w') as zipped:
            for name,source in files.items(): zipped.writestr(name,source)
        return buffer.getvalue()
    with TestClient(app) as client:
        assert client.post('/api/auth/register',json={'email':uuid.uuid4().hex+'@validation.test','password':'local runtime test password'}).status_code==201
        assert client.get('/api/capabilities').json()['sandbox_available']
        project=client.post('/api/projects',json={'name':'Actual AI runtime validation'}).json()
        root='/api/projects/'+project['id']
        snapshots=[]
        for label,files in [('baseline',FILES),('changed',dict(FILES,**{'core.py':FILES['core.py'].replace('a + b','a - b')}))]:
            response=client.post(root+'/snapshots',json={'label':label,'files':files})
            assert response.status_code==201,response.text
            snapshots.append(response.json())
        response=client.post(root+'/patches/generate',json={'snapshot_id':snapshots[1]['id'],'path':'core.py',
                             'instruction':'Fix total: test_total expects total(2,3)==5 but it returns -1. Preserve test_zero. Cite core.py:1.'})
        assert response.status_code==201,response.text
        patch=response.json()
        assert patch['verification']['generation']['provider']=='ollama'
        assert patch['verification']['generation']['generated_tokens']>0
        url=root+'/patches/'+patch['id']
        assert client.post(url+'/verify',json={'before_snapshot_id':snapshots[0]['id']}).status_code==409
        assert client.post(url+'/decision',json={'decision':'approved'}).status_code==200
        response=client.post(url+'/verify',json={'before_snapshot_id':snapshots[0]['id']})
        assert response.status_code==200,response.text
        result=response.json()
        assert result['verified'],result
        result['scope']='Controlled API integration fixture; real model and Docker, not a real-world accuracy benchmark.'
        Path('docs/benchmarks/application-ai-workflow.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
        assert client.delete(root).json()['deleted']
    storage.database()[0].dispose()
    storage.database.cache_clear()
