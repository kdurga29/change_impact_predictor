"""Actual SQL/worker-child contracts, explicitly separate from Redis acceptance."""
import json
import multiprocessing
import time
import pytest
from sqlalchemy import update


@pytest.fixture
def sql_work(tmp_path,monkeypatch):
    from codepulse import storage
    monkeypatch.setenv('CODEPULSE_DATABASE_URL','sqlite:///'+str(tmp_path/'sql-worker.db'))
    for name in ('CODEPULSE_OLLAMA_MODEL','CODEPULSE_EMBEDDING_MODEL','CODEPULSE_REDIS_URL'):
        monkeypatch.delenv(name,raising=False)
    storage.database.cache_clear();storage.migrate()
    with storage.session() as db:
        user=storage.User(email='sql-worker@contract.test',password='not authentication evidence')
        db.add(user);db.flush()
        project=storage.Project(owner=user.id,name='SQL contract')
        db.add(project);db.flush()
        snapshot=storage.Snapshot(project_id=project.id,label='source',files=json.dumps({'a.py':'def f(): return 1'}))
        db.add(snapshot);db.flush()
        def item():
            return storage.WorkItem(owner=user.id,project_id=project.id,kind='investigation',state='running',
                 lease='current-lease',lease_until=time.time()+120,timeout=30,
                 payload=json.dumps({'snapshot_id':snapshot.id,'question':'f','agentic':False}))
        first,second=item(),item();db.add_all([first,second]);db.commit()
    yield first,second
    storage.database()[0].dispose();storage.database.cache_clear()


def test_actual_sql_fences_stale_expired_and_cancelled_publishers(sql_work):
    from codepulse import storage,worker
    first,second=sql_work
    assert worker.publish(first.id,'stale-lease',result='stale',state='completed') is False
    with storage.session() as db:
        db.execute(update(storage.WorkItem).where(storage.WorkItem.id==first.id).values(lease_until=time.time()-1))
        db.execute(update(storage.WorkItem).where(storage.WorkItem.id==second.id).values(state='cancelled'))
        db.commit()
    assert not worker.publish(first.id,'current-lease',result='expired',state='completed')
    assert not worker.publish(second.id,'current-lease',result='late',state='completed')
    assert worker.view(first.id,'another-user') is None
    assert worker.view(second.id)['result'] is None


def test_real_worker_child_reuses_process_and_persists_results(sql_work):
    from codepulse import worker
    first,second=sql_work
    context=multiprocessing.get_context('spawn')
    parent,remote=context.Pipe()
    child=context.Process(target=worker.child_loop,args=(remote,))
    child.start();remote.close()
    try:
        for item in (first,second):
            parent.send((item.id,'current-lease'))
            assert parent.poll(35),'Worker child did not finish the actual source task'
            assert parent.recv()==item.id
            result=worker.view(item.id)
            assert result['state']=='completed' and result['result']['evidence']
            assert result['result']['answer_mode']=='retrieval only' # Not model acceptance.
        assert child.is_alive() # Both tasks used the same supervised process.
    finally:
        parent.close();child.join(timeout=5)
        if child.is_alive():
            child.terminate();child.join(timeout=5)
    assert worker.view(first.id)['state']=='completed'
