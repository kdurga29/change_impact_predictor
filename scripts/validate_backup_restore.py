"""Exercise real pg_dump/pg_restore only in a verified temporary validation cluster."""
import hashlib
import json
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path
import psycopg
from sqlalchemy import func,select
from sqlalchemy.engine import make_url


def validate(binary_directory,directory):
    started=time.monotonic()
    root=Path(__file__).resolve().parents[1]
    directory=directory.resolve()
    if directory.parent!=(root/'.codepulse').resolve() or not directory.name.startswith('postgres-validation-'):
        raise ValueError('Use the temporary PostgreSQL validator; no existing database is eligible.')
    url=make_url(os.environ['CODEPULSE_TEST_DATABASE_URL'])
    if url.get_backend_name()!='postgresql' or url.host!='127.0.0.1':
        raise ValueError('A temporary loopback PostgreSQL cluster is required.')
    connection=dict(host=url.host,port=url.port,user=url.username,password=url.password,dbname=url.database)
    restored='codepulse_restore_'+uuid.uuid4().hex
    with psycopg.connect(**connection,autocommit=True) as admin:
        actual=Path(admin.execute('SHOW data_directory').fetchone()[0]).resolve()
        if actual!=directory/'data':
            raise ValueError('Refusing an existing/non-validation PostgreSQL server.')
        version=admin.execute('SELECT version()').fetchone()[0]
        from psycopg import sql
        admin.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(restored)))
    os.environ['CODEPULSE_ENV']='development'
    os.environ['CODEPULSE_DATABASE_URL']=url.render_as_string(hide_password=False)
    for name in ('CODEPULSE_REDIS_URL','CODEPULSE_EMBEDDING_MODEL','CODEPULSE_OLLAMA_MODEL'):
        os.environ.pop(name,None)
    from fastapi.testclient import TestClient
    from codepulse.api import app
    from codepulse import storage
    tables=(storage.User,storage.LoginSession,storage.Project,storage.Snapshot,storage.Job,storage.Patch,storage.SchemaVersion)
    files={'core.py':'def value(): return 1\n','test_core.py':'from core import value\ndef test_value(): assert value()==1\n'}
    with TestClient(app) as client:
        response=client.post('/api/auth/register',json={'email':'backup-fixture@example.test','password':'trusted backup fixture password'})
        assert response.status_code==201,response.text
        project=client.post('/api/projects',json={'name':'Trusted backup/restore validation'}).json()
        route='/api/projects/'+project['id']
        snapshot=client.post(route+'/snapshots',json={'label':'baseline','files':files}).json()
        job=client.post(route+'/jobs',json={'snapshot_id':snapshot['id'],'symbol':'core.value'}).json()
        with client.stream('GET',route+'/jobs/'+job['id']+'/events') as events:
            states=[json.loads(line[6:]) for line in events.iter_lines() if line.startswith('data: ')]
        assert states[-1]['state']=='completed'
        candidate=client.post(route+'/patches',json={'snapshot_id':snapshot['id'],'path':'core.py',
                              'corrected':'def value(): return 2\n','explanation':'Manual fixture data for backup integrity; not model output.'})
        assert candidate.status_code==201,candidate.text
        cookies=dict(client.cookies)
        with storage.session() as db:
            before={table.__tablename__:db.scalar(select(func.count()).select_from(table)) for table in tables}
    storage.database()[0].dispose()
    storage.database.cache_clear()
    dump=directory/'application.dump'
    suffix='.exe' if os.name=='nt' else ''
    base=['-h',url.host,'-p',str(url.port),'-U',url.username]
    env=dict(os.environ)
    if url.password:
        env['PGPASSWORD']=url.password
    dump_started=time.monotonic()
    subprocess.run([str(binary_directory/('pg_dump'+suffix)),*base,'-d',url.database,'--format=custom','--file',str(dump)],check=True,env=env,capture_output=True,timeout=60)
    dump_seconds=time.monotonic()-dump_started
    restore_started=time.monotonic()
    subprocess.run([str(binary_directory/('pg_restore'+suffix)),*base,'-d',restored,'--no-owner','--no-privileges',str(dump)],check=True,env=env,capture_output=True,timeout=60)
    restore_seconds=time.monotonic()-restore_started
    os.environ['CODEPULSE_DATABASE_URL']=url.set(database=restored).render_as_string(hide_password=False)
    with TestClient(app) as client:
        client.cookies.update(cookies)
        assert client.get('/api/ready').status_code==200
        assert client.get(route+'/snapshots/'+snapshot['id']).json()['files']==files
        assert client.get(route+'/jobs/'+job['id']).json()['result']==states[-1]['result']
        with storage.session() as db:
            after={table.__tablename__:db.scalar(select(func.count()).select_from(table)) for table in tables}
            assert db.get(storage.Patch,candidate.json()['id']).corrected=='def value(): return 2\n'
        assert before==after
    storage.database()[0].dispose()
    storage.database.cache_clear()
    report={'status':'passed','server':version,'table_counts_before':before,'table_counts_after':after,
            'dump_sha256':hashlib.sha256(dump.read_bytes()).hexdigest(),'dump_bytes':dump.stat().st_size,
            'dump_seconds':dump_seconds,'restore_seconds':restore_seconds,'elapsed_seconds':time.monotonic()-started,
            'validated':['Actual custom-format pg_dump/pg_restore to a distinct database','Accounts and persisted login authorization',
                         'Project ownership, immutable snapshot source, completed analysis results, manual candidate data and schema version'],
            'scope':'Trusted controlled app fixture in a temporary PostgreSQL cluster. No imported code executed. No existing service or database modified.',
            'limitations':['Local restore check only; not deployment-host recovery, external backup retention or disaster-recovery certification.']}
    (directory/'backup-restore.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report))
    return report


if __name__=='__main__':
    validate(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
