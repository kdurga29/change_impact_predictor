"""Start only the already-prepared project database; never provision accounts/data."""
import os
from pathlib import Path
import shutil
import subprocess


def main():
    root=Path(__file__).resolve().parents[1]
    directory=(root/'.codepulse/production-postgres').resolve()
    data=(directory/'data').resolve()
    if not data.is_relative_to(root) or not (data/'PG_VERSION').is_file() or not (directory/'profile.json').is_file():
        raise RuntimeError('The project PostgreSQL cluster is not prepared. Start without --postgres for SQLite development.')
    installed=Path(os.environ.get('ProgramFiles', 'C:/Program Files'))/'PostgreSQL/18/bin/pg_ctl.exe'
    binary=str(installed) if os.name=='nt' and installed.is_file() else shutil.which('pg_ctl')
    if not binary:
        raise RuntimeError('Installed pg_ctl was not found; no software was installed.')
    flags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0
    with (directory/'control.log').open('ab') as log:
        status=subprocess.run([binary,'-D',str(data),'status'],stdout=log,stderr=subprocess.STDOUT,
                              timeout=5,creationflags=flags)
        if status.returncode==0:
            print('Reusing the prepared project PostgreSQL cluster.')
            return
        if status.returncode!=3:
            raise RuntimeError('Could not establish PostgreSQL status. Inspect the project control log.')
        subprocess.run([binary,'-D',str(data),'-l',str(directory/'postgres.log'),'-w','-t','20','start'],
                       stdout=log,stderr=subprocess.STDOUT,check=True,timeout=25,creationflags=flags)
    print('Started the existing project PostgreSQL cluster.')


if __name__=='__main__':
    main()
