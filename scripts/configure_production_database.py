"""Prepare this project's persistent, SCRAM-authenticated loopback PostgreSQL.

No deployment. Existing SQLite data is copied once, never removed or overwritten.
Administrator/runtime credentials stay in the ignored local profile.
"""
import argparse
import json
import os
from pathlib import Path
import secrets
import subprocess
import time
import psycopg
from psycopg import sql
from sqlalchemy import create_engine, select
from sqlalchemy.engine import URL


def configure(binary,port):
    root=Path(__file__).resolve().parents[1]
    directory=root/'.codepulse/production-postgres'
    directory.mkdir(parents=True,exist_ok=True)
    profile=directory/'profile.json'
    suffix='.exe' if os.name=='nt' else ''
    binary=Path(binary).resolve()
    flags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0
    def command(args):
        with (directory/'control.log').open('ab') as output:
            subprocess.run([str(a) for a in args],stdout=output,stderr=subprocess.STDOUT,timeout=60,check=True,creationflags=flags)
    data=directory/'data'
    if not profile.exists():
        if data.exists():
            raise RuntimeError('Unrecognized cluster exists. Refusing to initialize over existing data.')
        settings={'port':port,'admin_password':secrets.token_urlsafe(36),'runtime_password':secrets.token_urlsafe(36)}
        profile.write_text(json.dumps(settings),encoding='utf-8')
        if os.name=='nt':
            identity=subprocess.check_output(['whoami'],text=True).strip()
            subprocess.run(['icacls',str(directory),'/inheritance:r','/grant:r',identity+':(OI)(CI)F'],check=True,capture_output=True)
        password_file=directory/'init-password.txt'
        password_file.write_text(settings['admin_password'],encoding='utf-8')
        try:
            command([binary/('initdb'+suffix),'-D',data,'-U','codepulse_admin','--auth=scram-sha-256',
                     '--pwfile',password_file,'--encoding=UTF8','--no-locale'])
        finally:
            password_file.unlink(missing_ok=True)
        with (data/'postgresql.conf').open('a',encoding='utf-8') as config:
            config.write(f"\nlisten_addresses='127.0.0.1'\nport={port}\nshared_buffers='32MB'\nmax_connections=30\npassword_encryption='scram-sha-256'\nfsync=on\nsynchronous_commit=on\nfull_page_writes=on\nlog_connections=on\nlog_disconnections=on\n")
    settings=json.loads(profile.read_text(encoding='utf-8'))
    port=settings['port']
    try:
        with psycopg.connect(host='127.0.0.1',port=port,user='codepulse_admin',password=settings['admin_password'],dbname='postgres',connect_timeout=2):
            pass
    except psycopg.OperationalError:
        command([binary/('pg_ctl'+suffix),'-D',data,'-l',directory/'postgres.log','-w','-t','30','start'])
    admin=dict(host='127.0.0.1',port=port,user='codepulse_admin',password=settings['admin_password'])
    with psycopg.connect(**admin,dbname='postgres',autocommit=True) as db:
        actual=Path(db.execute('SHOW data_directory').fetchone()[0]).resolve()
        if actual!=data.resolve():
            raise RuntimeError('Unexpected server data directory. Refusing to change it.')
        if not db.execute("SELECT 1 FROM pg_roles WHERE rolname='codepulse_app'").fetchone():
            db.execute(sql.SQL('CREATE ROLE codepulse_app LOGIN PASSWORD {} NOSUPERUSER NOCREATEDB NOCREATEROLE').format(sql.Literal(settings['runtime_password'])))
        if not db.execute("SELECT 1 FROM pg_database WHERE datname='codepulse'").fetchone():
            db.execute('CREATE DATABASE codepulse')
    from codepulse.storage import Base
    admin_url=URL.create('postgresql+psycopg',username='codepulse_admin',password=settings['admin_password'],host='127.0.0.1',port=port,database='codepulse')
    engine=create_engine(admin_url)
    Base.metadata.create_all(engine)
    source=create_engine('sqlite:///'+str(root/'codepulse.db'))
    copied={}
    with source.connect() as old, engine.begin() as new:
        already=new.execute(select(Base.metadata.tables['users'])).first()
        if not already:
            for table in Base.metadata.sorted_tables:
                if table.name in __import__('sqlalchemy').inspect(source).get_table_names():
                    rows=[dict(row) for row in old.execute(select(table)).mappings()]
                    if rows:
                        new.execute(table.insert(),rows)
                    copied[table.name]=len(rows)
    with psycopg.connect(**admin,dbname='codepulse',autocommit=True) as db:
        db.execute('REVOKE CREATE ON SCHEMA public FROM PUBLIC')
        db.execute('REVOKE ALL ON DATABASE codepulse FROM PUBLIC')
        db.execute('GRANT CONNECT ON DATABASE codepulse TO codepulse_app')
        db.execute('GRANT USAGE ON SCHEMA public TO codepulse_app')
        db.execute('GRANT SELECT,INSERT,UPDATE,DELETE ON ALL TABLES IN SCHEMA public TO codepulse_app')
        db.execute('GRANT USAGE,SELECT ON ALL SEQUENCES IN SCHEMA public TO codepulse_app')
        controls={key:db.execute('SHOW '+key).fetchone()[0] for key in ('fsync','synchronous_commit','full_page_writes','password_encryption','listen_addresses')}
    runtime_url=URL.create('postgresql+psycopg',username='codepulse_app',password=settings['runtime_password'],host='127.0.0.1',port=port,database='codepulse')
    settings['database_url']=runtime_url.render_as_string(hide_password=False)
    profile.write_text(json.dumps(settings),encoding='utf-8')
    with psycopg.connect(**(admin|{'user':'codepulse_app','password':settings['runtime_password']}),dbname='codepulse') as db:
        privilege=db.execute("SELECT rolsuper,rolcreatedb,rolcreaterole FROM pg_roles WHERE rolname=current_user").fetchone()
        counts={table.name:db.execute(sql.SQL('SELECT count(*) FROM {}').format(sql.Identifier(table.name))).fetchone()[0] for table in Base.metadata.sorted_tables}
        try:
            db.execute('CREATE TABLE forbidden_runtime_ddl(id integer)')
        except psycopg.errors.InsufficientPrivilege:
            denied=True
        else:
            raise RuntimeError('Runtime database role unexpectedly permits schema changes')
    report={'checked_at':time.time(),'persistent':True,'loopback_only':True,'port':port,'backend':'PostgreSQL',
            'authentication':'SCRAM-SHA-256','runtime_superuser_createdb_createrole':list(privilege),'runtime_ddl_denied':denied,
            'durability':controls,'copied_from_existing_sqlite':copied,'counts':counts,
            'deployment':False,'credentials_in_report':False}
    (root/'docs/benchmarks/production-database.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--bin',default='C:/Program Files/PostgreSQL/18/bin')
    parser.add_argument('--port',type=int,default=55432)
    args=parser.parse_args()
    configure(args.bin,args.port)
