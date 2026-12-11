"""Actual PostgreSQL, supervisors and isolated Redis restart; no shared daemon restart."""
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import tempfile
import time
import uuid
import pytest
from sqlalchemy import select,func
from test_postgres import postgres_client
from codepulse import storage,worker

pytestmark=pytest.mark.skipif(not os.getenv('CODEPULSE_TEST_DATABASE_URL') or not os.getenv('CODEPULSE_TEST_REDIS_URL'),reason='Requires real PostgreSQL and Redis fixtures.')


def source_job():
    with storage.session() as db:
        user=storage.User(email=uuid.uuid4().hex+'@worker.test',password='non-authentication fixture')
        db.add(user);db.flush()
        project=storage.Project(owner=user.id,name='Owned fault test');db.add(project);db.flush()
        snapshot=storage.Snapshot(project_id=project.id,label='source',files=json.dumps({'a.py':'def f(): return 1'}));db.add(snapshot);db.commit()
    return user,project,snapshot


def enable(monkeypatch,url=None):
    monkeypatch.setenv('CODEPULSE_REDIS_URL',url or os.environ['CODEPULSE_TEST_REDIS_URL'])
    monkeypatch.setenv('CODEPULSE_JOB_BACKEND','redis')
    monkeypatch.setenv('CODEPULSE_MAX_ACTIVE_WORKERS','1')
    for key in ('CODEPULSE_EMBEDDING_MODEL','CODEPULSE_OLLAMA_MODEL','CODEPULSE_RUNTIME_PROFILE'):monkeypatch.delenv(key,raising=False)


def remove_keys():
    keys=list(worker.client().scan_iter(worker.prefix()+'*'))
    if keys:worker.client().delete(*keys)


def test_two_actual_postgres_supervisors_coordinate_without_duplicate_execution(postgres_client,monkeypatch,tmp_path):
    enable(monkeypatch)
    keys=[]
    for _ in range(2):
        owner,project,snapshot=source_job()
        for _ in range(2):keys.append(worker.enqueue(owner.id,project.id,'investigation',{'snapshot_id':snapshot.id,'question':'f'},60))
    handles=[(tmp_path/('supervisor-'+str(i)+'.log')).open('wb') for i in range(2)]
    processes=[subprocess.Popen([sys.executable,'-m','codepulse.worker'],stdout=h,stderr=h) for h in handles]
    heartbeat_count=0;maximum_running=0
    try:
        deadline=time.monotonic()+80
        while time.monotonic()<deadline:
            heartbeat_count=max(heartbeat_count,len(list(worker.client().scan_iter(worker.prefix()+'heartbeat:*'))))
            with storage.session() as db:
                maximum_running=max(maximum_running,db.scalar(select(func.count()).select_from(storage.WorkItem).where(storage.WorkItem.state=='running')))
            states=[worker.view(key) for key in keys]
            if all(s['state'] in worker.TERMINAL for s in states):break
            time.sleep(.15)
        assert heartbeat_count==2
        assert maximum_running<=1 # A global resource budget, not one child per supervisor.
        assert all(s['state']=='completed' and s['attempts']==1 and s['result']['evidence'] for s in states),states
        assert worker.view(keys[0],'wrong-owner') is None
    finally:
        for p in processes:p.terminate();p.wait(timeout=10)
        for h in handles:h.close()
        remove_keys()


def test_real_supervisor_hard_deadline_fences_a_blocked_child(postgres_client,monkeypatch,tmp_path):
    enable(monkeypatch)
    owner,project,snapshot=source_job()
    key=worker.enqueue(owner.id,project.id,'investigation',{'snapshot_id':snapshot.id,'question':'f'},1)
    script=tmp_path/'blocked_supervisor.py'
    root=str(Path.cwd())
    script.write_text('import sys,time\nsys.path.insert(0,'+repr(root)+')\nfrom codepulse import worker\ndef blocked(connection):\n connection.recv();time.sleep(60)\nif __name__=="__main__":\n worker.child_loop=blocked\n worker.serve()\n')
    with (tmp_path/'deadline.log').open('wb') as log:
        process=subprocess.Popen([sys.executable,str(script)],stdout=log,stderr=log)
        try:
            deadline=time.monotonic()+25
            while time.monotonic()<deadline:
                state=worker.view(key)
                if state['state'] in worker.TERMINAL:break
                time.sleep(.1)
            assert state['state']=='timed_out',state
            with storage.session() as db:lease=db.get(storage.WorkItem,key).lease
            assert not worker.publish(key,lease,state='completed',result='late')
        finally:process.terminate();process.wait(timeout=10);remove_keys()


def test_isolated_redis_daemon_restart_recovers_postgres_outbox_and_cancellation(postgres_client,monkeypatch,tmp_path):
    if os.getenv('CODEPULSE_TEST_REDIS_RESTART')!='1':pytest.skip('Explicit isolated daemon restart acceptance is not enabled.')
    import redis
    directory=Path(tempfile.mkdtemp(prefix='redis-restart-',dir=Path.cwd()/'.codepulse'))
    with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
    keepalive=None
    if os.name=='nt':
        from codepulse.sandbox import wsl_mount_path
        distribution=os.getenv('CODEPULSE_WSL_DISTRIBUTION','Ubuntu')
        linux_directory='/tmp/codepulse-redis-restart-'+uuid.uuid4().hex
        if not re.fullmatch(r'/tmp/codepulse-redis-restart-[0-9a-f]{32}',linux_directory):
            raise AssertionError('Generated Redis test directory is outside its safe namespace.')
        flags=subprocess.CREATE_NO_WINDOW
        # Keep one WSL guest alive across Redis restarts. Native ext4 avoids
        # per-command fsync latency on /mnt/c while appendfsync=always remains.
        keepalive=subprocess.Popen(['wsl.exe','--distribution',distribution,'--exec','cat'],stdin=subprocess.PIPE,
                                   stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=flags)
        try:
            subprocess.run(['wsl.exe','--distribution',distribution,'--exec','true'],check=True,
                           capture_output=True,timeout=60,creationflags=flags)
            subprocess.run(['wsl.exe','--distribution',distribution,'--exec','mkdir','-m','700',linux_directory],
                           check=True,capture_output=True,timeout=15,creationflags=flags)
        except Exception:
            keepalive.stdin.close()
            try:keepalive.wait(timeout=5)
            except subprocess.TimeoutExpired:keepalive.terminate();keepalive.wait(timeout=5)
            raise
        arguments=['wsl.exe','--distribution',distribution,'--exec','redis-server','--dir',linux_directory]
    else:
        linux_directory=str(directory)
        arguments=['redis-server','--dir',linux_directory]
    arguments+=['--bind','127.0.0.1','--port',str(port),'--appendonly','yes','--appendfsync','always','--maxmemory','32mb','--maxmemory-policy','noeviction','--save','']
    client=redis.Redis(host='127.0.0.1',port=port,socket_timeout=2,socket_connect_timeout=2,decode_responses=True)
    enable(monkeypatch,f'redis://127.0.0.1:{port}/0')
    process=None
    def start():
        p=subprocess.Popen(arguments,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        deadline=time.monotonic()+25
        while time.monotonic()<deadline:
            try:
                if client.ping():return p
            except redis.RedisError:pass
            if p.poll() is not None:raise AssertionError('Owned Redis daemon could not start')
            time.sleep(.15)
        p.terminate();p.wait(timeout=5);raise AssertionError('Owned Redis daemon startup timed out')
    def stop(p):
        # Only this random port and exact project-owned directory are eligible.
        actual=client.config_get('dir')['dir']
        assert actual==linux_directory
        try:
            client.shutdown(save=True)
        except redis.TimeoutError:
            # SHUTDOWN closes its socket without a reply. With Windows-to-WSL
            # localhost forwarding, redis-py can surface the expected close as
            # a reconnect timeout instead of ConnectionError.
            pass
        p.wait(timeout=10)
    try:
        process=start();client.set('audit-aof-proof','preserved',ex=90)
        owner,project,snapshot=source_job()
        key=worker.enqueue(owner.id,project.id,'investigation',{'snapshot_id':snapshot.id,'question':'f'},60)
        client.zrem(worker.prefix()+'ready',key)
        stop(process);process=None;process=start()
        assert client.get('audit-aof-proof')=='preserved'
        worker.reconcile();claimed,lease=worker.claim();assert claimed==key
        worker.run_item(key,lease);assert worker.view(key)['state']=='completed'
        other=worker.enqueue(owner.id,project.id,'investigation',{'snapshot_id':snapshot.id,'question':'f'},60)
        _,lease=worker.claim()
        stop(process);process=None
        assert worker.cancel(other)['state']=='cancelled' # SQL cancellation succeeds while Redis is down.
        assert not worker.publish(other,lease,state='completed',result='late')
        process=start();worker.reconcile()
        assert worker.view(other)['state']=='cancelled'
    finally:
        if process is not None and process.poll() is None:stop(process)
        if os.name=='nt':
            # Copy the final AOF to the ignored project evidence directory once,
            # then remove only the uniquely generated native-WSL test directory.
            from codepulse.sandbox import wsl_mount_path
            if not re.fullmatch(r'/tmp/codepulse-redis-restart-[0-9a-f]{32}',linux_directory):
                raise AssertionError('Refusing cleanup outside the isolated Redis test directory.')
            subprocess.run(['wsl.exe','--distribution',distribution,'--exec','cp','-a',linux_directory+'/.',
                            wsl_mount_path(directory)],check=True,capture_output=True,timeout=30,
                           creationflags=subprocess.CREATE_NO_WINDOW)
            subprocess.run(['wsl.exe','--distribution',distribution,'--exec','rm','-rf','--',linux_directory],
                           check=True,capture_output=True,timeout=15,creationflags=subprocess.CREATE_NO_WINDOW)
            keepalive.stdin.close()
            try:keepalive.wait(timeout=5)
            except subprocess.TimeoutExpired:keepalive.terminate();keepalive.wait(timeout=5)
        # Retain this small isolated AOF as fault-test evidence; no shared data touched.
