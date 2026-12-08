"""Actual SCRAM/three-role/migration/runtime/restore acceptance, temporary cluster only."""
import json
import os
import secrets
import subprocess
from pathlib import Path
import pytest
from sqlalchemy import create_engine,text
from sqlalchemy.engine import make_url
from fastapi.testclient import TestClient
from codepulse import storage,security
from codepulse.api import app

pytestmark=pytest.mark.skipif(os.getenv('CODEPULSE_TEST_ALLOW_ROLE_SETUP')!='1',reason='Requires the isolated PostgreSQL validation cluster; never provisions production roles.')


@pytest.fixture(scope='module')
def roles():
    admin=make_url(os.environ['CODEPULSE_TEST_DATABASE_URL'])
    engine=create_engine(admin,isolation_level='AUTOCOMMIT',hide_parameters=True)
    with engine.connect() as db:db.execute(text('CREATE DATABASE codepulse'))
    passwords={'migration':secrets.token_urlsafe(24),'runtime':secrets.token_urlsafe(24)}
    env=dict(os.environ,PGHOST=admin.host,PGPORT=str(admin.port),PGUSER=admin.username,PGPASSWORD=admin.password,PGDATABASE='codepulse',
             CODEPULSE_MIGRATION_PASSWORD=passwords['migration'],CODEPULSE_RUNTIME_PASSWORD=passwords['runtime'])
    script=Path('deploy/postgres-init.sh').read_text().split("<<'SQL'",1)[1].rsplit('\nSQL',1)[0].strip()
    binary=Path(os.environ['CODEPULSE_TEST_POSTGRES_BIN'])
    suffix='.exe' if os.name=='nt' else ''
    result=subprocess.run([str(binary/('psql'+suffix)),'-v','ON_ERROR_STOP=1'],input=script,env=env,capture_output=True,text=True,timeout=20)
    assert result.returncode==0,'Project role initialization failed (credentials omitted).'
    yield {'admin':admin,'migration':admin.set(database='codepulse',username='codepulse_migrate',password=passwords['migration']),
           'runtime':admin.set(database='codepulse',username='codepulse_app',password=passwords['runtime']),'binary':binary,'suffix':suffix}
    engine.dispose()


def test_real_role_separation_migrations_and_scram_authentication(roles,monkeypatch):
    import psycopg
    runtime=create_engine(roles['runtime'],hide_parameters=True)
    migration=create_engine(roles['migration'],hide_parameters=True)
    try:
        with runtime.connect() as db:
            assert db.execute(text("SELECT rolsuper,rolcreatedb,rolcreaterole,rolbypassrls,has_schema_privilege(current_user,'public','CREATE') FROM pg_roles WHERE rolname=current_user")).one()==(False,False,False,False,False)
        with pytest.raises(Exception):
            with runtime.begin() as db:db.execute(text('CREATE TABLE forbidden_runtime_table(id integer)'))
        with migration.connect() as db:
            assert db.execute(text("SELECT rolsuper,rolcreatedb,rolcreaterole,has_schema_privilege(current_user,'public','CREATE') FROM pg_roles WHERE rolname=current_user")).one()==(False,False,False,True)
        monkeypatch.setenv('CODEPULSE_DATABASE_URL',roles['migration'].render_as_string(hide_password=False))
        storage.database.cache_clear();storage.migrate();storage.migrate()
        with runtime.connect() as db:assert list(db.execute(text('SELECT version FROM schema_version ORDER BY version')).scalars())==[1,2,3,4]
        u=roles['runtime']
        with pytest.raises(psycopg.OperationalError):
            psycopg.connect(host=u.host,port=u.port,dbname=u.database,user=u.username,password='incorrect',connect_timeout=2)
    finally:
        storage.database()[0].dispose();storage.database.cache_clear();runtime.dispose();migration.dispose()


def test_runtime_account_login_persistence_and_restore(roles,monkeypatch,tmp_path):
    # Apply migrations as owner first; API gets runtime credentials only.
    monkeypatch.setenv('CODEPULSE_DATABASE_URL',roles['migration'].render_as_string(hide_password=False))
    storage.database.cache_clear();storage.migrate();storage.database()[0].dispose();storage.database.cache_clear()
    monkeypatch.setenv('CODEPULSE_DATABASE_URL',roles['runtime'].render_as_string(hide_password=False))
    monkeypatch.setenv('CODEPULSE_ENV','development');monkeypatch.setenv('CODEPULSE_AUTO_MIGRATE','0')
    for key in ('CODEPULSE_REDIS_URL','CODEPULSE_JOB_BACKEND','CODEPULSE_EMBEDDING_MODEL','CODEPULSE_OLLAMA_MODEL'):monkeypatch.delenv(key,raising=False)
    security._buckets.clear()
    with TestClient(app) as client:
        assert client.post('/api/auth/register',json={'email':'restricted@postgres.test','password':'restricted runtime test password'}).status_code==201
        project=client.post('/api/projects',json={'name':'Restricted persistent project'}).json()['id']
        assert client.post('/api/projects/'+project+'/snapshots',json={'label':'preserved','files':{'a.py':'def f(): return 1'}}).status_code==201
        cookie=client.cookies.get(security.COOKIE)
    with TestClient(app) as restarted:
        restarted.cookies.set(security.COOKIE,cookie)
        assert restarted.get('/api/projects/'+project).json()['snapshots'][0]['label']=='preserved'
    u=roles['runtime'];env=dict(os.environ,PGHOST=u.host,PGPORT=str(u.port),PGUSER=u.username,PGPASSWORD=u.password,PGDATABASE=u.database)
    dump=tmp_path/'runtime.dump'
    result=subprocess.run([str(roles['binary']/('pg_dump'+roles['suffix'])),'-Fc','--no-owner','--no-privileges','-f',str(dump)],env=env,capture_output=True,timeout=20)
    assert result.returncode==0 and dump.stat().st_size>0
    admin=create_engine(roles['admin'],isolation_level='AUTOCOMMIT',hide_parameters=True)
    with admin.connect() as db:db.execute(text('CREATE DATABASE codepulse_restore OWNER codepulse_migrate'))
    u=roles['migration'];env.update(PGUSER=u.username,PGPASSWORD=u.password,PGDATABASE='codepulse_restore')
    result=subprocess.run([str(roles['binary']/('pg_restore'+roles['suffix'])),'--no-owner','--no-privileges','-d','codepulse_restore',str(dump)],env=env,capture_output=True,timeout=20)
    assert result.returncode==0,'Restore failed (credentials omitted)'
    restored=create_engine(u.set(database='codepulse_restore'),hide_parameters=True)
    with restored.connect() as db:
        assert db.execute(text('SELECT name FROM projects WHERE id=:id'),{'id':project}).scalar()=='Restricted persistent project'
        assert json.loads(db.execute(text('SELECT files FROM snapshots WHERE project_id=:id'),{'id':project}).scalar())=={'a.py':'def f(): return 1'}
        assert db.execute(text('SELECT count(*) FROM sessions')).scalar()==1
    restored.dispose();admin.dispose();storage.database()[0].dispose();storage.database.cache_clear()


def test_actual_restricted_production_startup_and_secure_auth(roles,monkeypatch,tmp_path):
    if not os.getenv('CODEPULSE_TEST_REDIS_URL'):pytest.skip('Real production startup also requires Redis.')
    from codepulse import worker
    import time
    monkeypatch.setenv('CODEPULSE_DATABASE_URL',roles['runtime'].render_as_string(hide_password=False))
    monkeypatch.setenv('CODEPULSE_ENV','production')
    monkeypatch.setenv('CODEPULSE_ALLOWED_ORIGINS','https://codepulse.test')
    monkeypatch.setenv('CODEPULSE_PUBLIC_REGISTRATION','1')
    monkeypatch.setenv('CODEPULSE_JOB_BACKEND','redis')
    monkeypatch.setenv('CODEPULSE_REDIS_URL',os.environ['CODEPULSE_TEST_REDIS_URL'])
    monkeypatch.setenv('CODEPULSE_RUNTIME_PROFILE','standard')
    storage.database.cache_clear()
    with (tmp_path/'production-worker.log').open('wb') as log:
        child=subprocess.Popen([__import__('sys').executable,'-m','codepulse.worker'],stdout=log,stderr=log)
        try:
            deadline=time.monotonic()+20
            while time.monotonic()<deadline and not worker.healthy():time.sleep(.1)
            assert worker.healthy()
            with TestClient(app,base_url='https://codepulse.test') as client:
                assert client.get('/api/ready').status_code==200
                response=client.post('/api/auth/register',json={'email':'production@postgres.test','password':'production temporary password'})
                assert response.status_code==201,response.text
                assert 'secure' in response.headers['set-cookie'].lower()
                assert client.get('/api/auth/me').status_code==200
        finally:
            child.terminate();child.wait(timeout=10)
            keys=list(worker.client().scan_iter(worker.prefix()+'*'))
            if keys:worker.client().delete(*keys)
            storage.database()[0].dispose();storage.database.cache_clear()
