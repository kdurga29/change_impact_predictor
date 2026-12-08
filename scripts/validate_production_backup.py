"""Encrypted local PostgreSQL backup and real restore, using Windows DPAPI.

Only the project-owned prepared cluster and a fresh restore database are eligible.
External backup destinations and disaster recovery remain operator gates.
"""
import ctypes
from ctypes import wintypes
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
import uuid
import psycopg
from psycopg import sql


class Blob(ctypes.Structure):
    _fields_=[('size',wintypes.DWORD),('data',ctypes.POINTER(ctypes.c_ubyte))]


def protect(raw,decrypt=False):
    if os.name!='nt':
        raise RuntimeError('This local backup profile uses Windows DPAPI; configure an operator-approved encryption provider on other hosts.')
    buffer=ctypes.create_string_buffer(raw)
    source=Blob(len(raw),ctypes.cast(buffer,ctypes.POINTER(ctypes.c_ubyte)))
    output=Blob()
    crypt=ctypes.windll.crypt32
    if decrypt:
        success=crypt.CryptUnprotectData(ctypes.byref(source),None,None,None,None,1,ctypes.byref(output))
    else:
        success=crypt.CryptProtectData(ctypes.byref(source),'CodePulse local database backup',None,None,None,1,ctypes.byref(output))
    if not success:
        raise ctypes.WinError()
    try:
        return ctypes.string_at(output.data,output.size)
    finally:
        ctypes.windll.kernel32.LocalFree(output.data)


def main():
    root=Path(__file__).resolve().parents[1]
    directory=root/'.codepulse/production-postgres'
    profile=json.loads((directory/'profile.json').read_text(encoding='utf-8'))
    backup_dir=directory/'encrypted-backups'
    backup_dir.mkdir(exist_ok=True)
    connection=dict(host='127.0.0.1',port=profile['port'],user='codepulse_admin',password=profile['admin_password'])
    binary=Path('C:/Program Files/PostgreSQL/18/bin')
    env=dict(os.environ,PGPASSWORD=profile['admin_password'])
    base=['-h','127.0.0.1','-p',str(profile['port']),'-U','codepulse_admin']
    target='codepulse_restore_'+uuid.uuid4().hex
    plain=backup_dir/(target+'.dump')
    encrypted=backup_dir/('backup-'+time.strftime('%Y%m%dT%H%M%S')+'.dpapi')
    started=time.monotonic()
    def digest(dbname):
        with psycopg.connect(**connection,dbname=dbname) as db:
            tables=[r[0] for r in db.execute("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename")]
            result={}
            for table in tables:
                rows=db.execute(sql.SQL('SELECT row_to_json(t)::text FROM {} t ORDER BY 1').format(sql.Identifier(table))).fetchall()
                result[table]={'count':len(rows),'sha256':hashlib.sha256('\n'.join(r[0] for r in rows).encode()).hexdigest()}
            return result
    with psycopg.connect(**connection,dbname='postgres',autocommit=True) as admin:
        actual=Path(admin.execute('SHOW data_directory').fetchone()[0]).resolve()
        if actual!=(directory/'data').resolve():
            raise RuntimeError('Refusing an unknown PostgreSQL cluster')
        admin.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(target)))
    try:
        before=digest('codepulse')
        subprocess.run([str(binary/'pg_dump.exe'),*base,'-Fc','--no-owner','--no-privileges','-f',str(plain),'codepulse'],env=env,check=True,capture_output=True,timeout=60)
        original=plain.read_bytes()
        encrypted.write_bytes(protect(original))
        plain.unlink()
        recovered=protect(encrypted.read_bytes(),decrypt=True)
        assert hashlib.sha256(original).digest()==hashlib.sha256(recovered).digest()
        plain.write_bytes(recovered)
        subprocess.run([str(binary/'pg_restore.exe'),*base,'--no-owner','--no-privileges','-d',target,str(plain)],env=env,check=True,capture_output=True,timeout=60)
        after=digest(target)
        assert before==after,'Restored table hashes differ'
        report={'encrypted':True,'encryption':'Windows DPAPI current-user scope','restored':True,
                'all_table_hashes_match':True,'tables':before,'elapsed_seconds':round(time.monotonic()-started,3),
                'local_retention_days':7,'external_backup_or_host_recovery_certified':False,'plaintext_retained':False}
        (root/'docs/benchmarks/production-encrypted-restore.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
        print(json.dumps(report,indent=2))
        for old in backup_dir.glob('backup-*.dpapi'):
            if old.resolve().parent==backup_dir.resolve() and old.stat().st_mtime<time.time()-7*86400:
                old.unlink()
    finally:
        plain.unlink(missing_ok=True)
        with psycopg.connect(**connection,dbname='postgres',autocommit=True) as admin:
            admin.execute(sql.SQL('DROP DATABASE {} WITH (FORCE)').format(sql.Identifier(target)))


if __name__=='__main__':
    main()
