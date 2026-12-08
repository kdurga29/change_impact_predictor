"""Reproductions of the final audit findings, not mocked AI acceptance."""
import asyncio
import json
import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError
from codepulse import api, investigations, routes, security, storage


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv('CODEPULSE_DATABASE_URL', 'sqlite:///' + str(tmp_path/'audit.db'))
    monkeypatch.setenv('CODEPULSE_ENV', 'development')
    for name in ('CODEPULSE_REDIS_URL','CODEPULSE_JOB_BACKEND','CODEPULSE_OLLAMA_MODEL','CODEPULSE_EMBEDDING_MODEL'):
        monkeypatch.delenv(name, raising=False)
    storage.database.cache_clear(); security._buckets.clear()
    with TestClient(api.app, raise_server_exceptions=False) as client:
        assert client.post('/api/auth/register',json={'email':'audit@example.test','password':'audit regression password'}).status_code == 201
        yield client
    storage.database()[0].dispose(); storage.database.cache_clear()


def test_unexpected_errors_keep_request_id_security_headers_and_hide_exception(client, monkeypatch):
    route = next(r for r in api.app.routes if isinstance(r, APIRoute) and r.path == '/api/health')
    def fail():
        raise RuntimeError('sensitive source or database details')
    monkeypatch.setattr(route.dependant, 'call', fail)
    response = client.get('/api/health')
    assert response.status_code == 500
    assert response.headers.get('x-request-id')
    assert response.headers.get('x-content-type-options') == 'nosniff'
    assert response.headers.get('x-frame-options') == 'DENY'
    assert response.headers.get('cache-control') == 'no-store'
    assert response.json()['detail']
    assert 'sensitive source' not in response.text


def test_database_errors_keep_security_headers_and_hide_driver_details(client, monkeypatch, caplog):
    route = next(r for r in api.app.routes if isinstance(r, APIRoute) and r.path == '/api/health')
    def fail():
        raise SQLAlchemyError('PRIVATE_DATABASE_DETAIL')
    monkeypatch.setattr(route.dependant, 'call', fail)
    response = client.get('/api/health')
    assert response.status_code == 503
    assert response.headers.get('x-request-id')
    assert response.headers.get('x-content-type-options') == 'nosniff'
    assert response.headers.get('x-frame-options') == 'DENY'
    assert response.headers.get('cache-control') == 'no-store'
    assert 'PRIVATE_DATABASE_DETAIL' not in response.text
    assert 'PRIVATE_DATABASE_DETAIL' not in caplog.text


def test_middleware_errors_keep_sanitized_response_headers(client, monkeypatch):
    def fail(key, limit, window):
        assert key.startswith('request:') and limit == 240 and window == 60
        raise RuntimeError('PRIVATE_MIDDLEWARE_DETAIL')
    monkeypatch.setattr(api, 'rate_limit', fail)
    response = client.get('/api/health')
    assert response.status_code == 500
    assert response.headers.get('x-request-id')
    assert response.headers.get('x-content-type-options') == 'nosniff'
    assert response.headers.get('x-frame-options') == 'DENY'
    assert 'PRIVATE_MIDDLEWARE_DETAIL' not in response.text


def test_project_deletion_cancels_running_local_investigation_and_clears_result(client, monkeypatch):
    project = client.post('/api/projects',json={'name':'Delete race'}).json()['id']
    owner = client.get('/api/auth/me').json()['id']
    started, release = threading.Event(), threading.Event()
    def paused(files, symbol, question, agentic=False, control=None):
        assert files == {'a.py':'def f(): return 1'}
        assert symbol is None and question == 'f' and not agentic and control is not None
        started.set()
        release.wait(5)
        return {'answer_mode':'retrieval only','evidence':['private source']}
    monkeypatch.setattr('codepulse.workflow.investigate', paused)
    task = investigations.start(owner,project,{'a.py':'def f(): return 1'},None,'f',False)
    try:
        assert started.wait(3)
        assert client.delete('/api/projects/'+project).status_code == 200
        assert task.control.cancelled.is_set()
        assert task.state == 'cancelled' and task.result is None
        assert investigations.get(task.id,owner,project) is None
    finally:
        release.set()
        for _ in range(100):
            if task.control.cancelled.is_set() and task.state == 'cancelled': break
            time.sleep(.01)
        investigations.tasks.pop(task.id,None)


def test_project_delete_racing_investigation_admission_does_not_leave_a_task(client, monkeypatch):
    project = client.post('/api/projects',json={'name':'Delete/admission race'}).json()['id']
    root = '/api/projects/' + project
    snapshot = client.post(root+'/snapshots',json={'label':'source','files':{'a.py':'def f(): return 1'}}).json()['id']
    owner = client.get('/api/auth/me').json()['id']
    release = threading.Event()
    def paused(files, symbol, question, agentic=False, control=None):
        assert files == {'a.py':'def f(): return 1'}
        assert symbol is None and question == 'f' and not agentic and control is not None
        release.wait(5)
        return {'answer_mode':'retrieval only','evidence':['private source']}
    monkeypatch.setattr('codepulse.workflow.investigate', paused)
    barrier = threading.Barrier(2)
    def start():
        barrier.wait()
        return client.post(root+'/investigations',json={'snapshot_id':snapshot,'question':'f'})
    def delete():
        barrier.wait()
        return client.delete('/api/projects/'+project)
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            start_future = pool.submit(start)
            delete_future = pool.submit(delete)
            start_response = start_future.result(timeout=10)
            delete_response = delete_future.result(timeout=10)
        assert delete_response.status_code == 200
        assert start_response.status_code in {202,404}
        if start_response.status_code == 202:
            task_id = start_response.json()['id']
            assert task_id not in investigations.tasks
            assert investigations.get(task_id,owner,project) is None
        assert all(task.project != project for task in investigations.tasks.values())
    finally:
        release.set()


def test_project_delete_fences_a_concurrent_local_publisher(client, monkeypatch):
    project = client.post('/api/projects',json={'name':'Delete/completion race'}).json()['id']
    root = '/api/projects/' + project
    snapshot = client.post(root+'/snapshots',json={'label':'source','files':{'a.py':'def f(): return 1'}}).json()['id']
    started, release, delete_waiting = threading.Event(), threading.Event(), threading.Event()
    def paused(files, symbol, question, agentic=False, control=None):
        assert files == {'a.py':'def f(): return 1'}
        assert symbol is None and question == 'f' and not agentic and control is not None
        started.set()
        release.wait(5)
        return {'answer_mode':'retrieval only','evidence':['PRIVATE_SOURCE_MARKER']}
    monkeypatch.setattr('codepulse.workflow.investigate', paused)
    response = client.post(root+'/investigations',json={'snapshot_id':snapshot,'question':'f'})
    assert response.status_code == 202
    task_id = response.json()['id']
    task = investigations.tasks[task_id]
    assert started.wait(3)

    registry_guard = investigations.project_guard()
    registry_guard.acquire()
    guard_held = True
    original_guard = investigations.project_guard
    def observe_delete_guard():
        delete_waiting.set()
        return original_guard()
    monkeypatch.setattr(investigations,'project_guard',observe_delete_guard)
    pool = ThreadPoolExecutor(max_workers=1)
    try:
        deleting = pool.submit(client.delete,'/api/projects/'+project)
        assert delete_waiting.wait(3)
        release.set()
        time.sleep(.02)
        registry_guard.release()
        guard_held = False
        assert deleting.result(timeout=10).status_code == 200
    finally:
        release.set()
        if guard_held:
            registry_guard.release()
        pool.shutdown(wait=True)
    for _ in range(100):
        if task_id not in investigations.tasks:
            break
        time.sleep(.01)
    assert task_id not in investigations.tasks
    assert task.state == 'cancelled' and task.result is None and task.events == []
    assert task.control.cancelled.is_set()


@pytest.mark.parametrize('state',['completed','failed','cancelled','timed_out'])
def test_analysis_events_stop_at_all_terminal_states(monkeypatch,state):
    def job_state(project_id, job_id, user):
        assert project_id == 'project' and job_id == 'job' and user is not None
        return {'id':'test-job','state':state}
    monkeypatch.setattr(routes,'get_job',job_state)
    async def must_not_sleep(delay):
        assert delay > 0
        pytest.fail('Terminal stream attempted another polling sleep')
    monkeypatch.setattr(routes.asyncio,'sleep',must_not_sleep)
    async def observe():
        response = await routes.events('project','job',object())
        return [chunk async for chunk in response.body_iterator]
    messages = asyncio.run(observe())
    assert len(messages) == 1 and json.loads(messages[0][6:])['state'] == state


def test_analysis_stream_closes_with_retryable_error_on_unexpected_read_failure(monkeypatch):
    calls = []
    def read(project_id, job_id, user):
        assert project_id == 'project' and job_id == 'job' and user is not None
        calls.append(1)
        if len(calls)>1: raise RuntimeError('private SQL details')
        return {'id':'test-job','state':'running'}
    monkeypatch.setattr(routes,'get_job',read)
    async def observe():
        response = await routes.events('project','job',object())
        return [chunk async for chunk in response.body_iterator]
    chunks = asyncio.run(observe())
    assert chunks[-1].startswith('event: error\n')
    assert 'private SQL details' not in ''.join(chunks)
    assert 'retryable' in chunks[-1]


def test_progress_logs_do_not_contain_source_question_or_untrusted_stage(caplog):
    task = investigations.InvestigationTask('owner','project',30)
    with caplog.at_level(logging.INFO,logger='codepulse.investigations'):
        task.update('user supplied secret stage',85,'Source excerpt: private.py:1\nAPI_SECRET = secret')
    assert 'API_SECRET' not in caplog.text
    assert 'private.py' not in caplog.text
    assert 'secret stage' not in caplog.text
    assert 'investigation=' in caplog.text
