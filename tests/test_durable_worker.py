"""Actual Redis and child processes; isolated SQL database and Redis namespace."""
import json
import os
import subprocess
import sys
import time
import uuid
import pytest
from sqlalchemy import update

pytestmark=pytest.mark.skipif(not os.getenv('CODEPULSE_TEST_REDIS_URL'),reason='Real Redis URL required')


@pytest.fixture
def durable(tmp_path,monkeypatch):
    from codepulse import storage,worker
    monkeypatch.setenv('CODEPULSE_REDIS_URL',os.environ['CODEPULSE_TEST_REDIS_URL'])
    monkeypatch.setenv('CODEPULSE_DATABASE_URL','sqlite:///'+str(tmp_path/'worker.db'))
    monkeypatch.setenv('CODEPULSE_JOB_BACKEND','redis')
    monkeypatch.delenv('CODEPULSE_OLLAMA_MODEL',raising=False)
    monkeypatch.delenv('CODEPULSE_EMBEDDING_MODEL',raising=False)
    storage.database.cache_clear()
    storage.migrate()
    with storage.session() as db:
        user=storage.User(email=uuid.uuid4().hex+'@worker.test',password='not an authentication fixture')
        db.add(user); db.flush()
        project=storage.Project(owner=user.id,name='Durable worker test')
        db.add(project); db.flush()
        snapshot=storage.Snapshot(project_id=project.id,label='actual',files=json.dumps({'a.py':'def f(): return 1'}))
        db.add(snapshot); db.commit()
    yield user,project,snapshot
    keys=list(worker.client().scan_iter(worker.prefix()+'*'))
    if keys:
        worker.client().delete(*keys)  # Only this random database's hashed namespace.
    storage.database()[0].dispose();storage.database.cache_clear()


def test_expired_lease_is_recovered_and_old_result_is_fenced(durable):
    from codepulse import storage,worker
    user,project,snapshot=durable
    key=worker.enqueue(user.id,project.id,'investigation',{'snapshot_id':snapshot.id,'question':'f'},30)
    assert worker.view(key,'wrong-owner',project.id) is None
    claimed,old=worker.claim()
    assert claimed==key
    with storage.session() as db:
        db.execute(update(storage.WorkItem).where(storage.WorkItem.id==key).values(lease_until=time.time()-1));db.commit()
    worker.reconcile()
    assert worker.view(key)['state']=='queued'
    _,current=worker.claim()
    assert current!=old and not worker.publish(key,old,result='false stale result',state='completed')
    worker.cancel(key)
    assert not worker.publish(key,current,state='completed',result='false late result')
    assert worker.view(key)['state']=='cancelled' and worker.view(key)['result'] is None


def test_real_worker_recovers_lost_dispatch_and_persists_result(durable,tmp_path):
    from codepulse import worker
    user,project,snapshot=durable
    key=worker.enqueue(user.id,project.id,'investigation',{'snapshot_id':snapshot.id,'question':'f','agentic':False},60)
    worker.client().zrem(worker.prefix()+'ready',key) # Simulated lost wake-up, not a Redis mock.
    log=(tmp_path/'worker.log').open('wb')
    child=subprocess.Popen([sys.executable,'-m','codepulse.worker'],stdout=log,stderr=log)
    try:
        deadline=time.monotonic()+50
        while time.monotonic()<deadline:
            state=worker.view(key)
            if state['state'] in worker.TERMINAL:
                break
            time.sleep(.2)
        assert state['state']=='completed',state
        assert state['result']['evidence'] and state['attempts']==1
    finally:
        child.terminate();child.wait(timeout=10);log.close()
    assert worker.view(key)['state']=='completed' # Result survives worker exit.
