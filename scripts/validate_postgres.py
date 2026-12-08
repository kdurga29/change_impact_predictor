"""Exercise installed PostgreSQL in a temporary loopback-only cluster, then stop it."""
import argparse
import json
import os
import socket
import subprocess
import sys
import tempfile
import secrets
import xml.etree.ElementTree as ET
from pathlib import Path


def validate(binary_directory, all_tests=False, isolate_ml=False, backup_restore=False, output_prefix=None):
    root = Path(__file__).resolve().parents[1]
    binary_directory = Path(binary_directory).resolve()
    suffix = '.exe' if os.name == 'nt' else ''
    initdb, pg_ctl = [binary_directory/(name + suffix) for name in ('initdb', 'pg_ctl')]
    if not initdb.is_file() or not pg_ctl.is_file():
        raise ValueError('Provide an existing PostgreSQL installation; this script installs nothing.')
    temporary_root = root/'.codepulse'
    temporary_root.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='postgres-validation-', dir=temporary_root) as temporary:
        directory = Path(temporary).resolve()
        assert directory.is_relative_to(temporary_root.resolve())
        with socket.socket() as listener:
            listener.bind(('127.0.0.1', 0))
            port = listener.getsockname()[1]
        data, log = directory/'data', directory/'postgres.log'
        flags = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
        def command(arguments, timeout=60):
            # PostgreSQL children can inherit pipe handles on Windows. Use a file,
            # so waiting for pg_ctl never waits for the server to close a pipe.
            with (directory/'control.log').open('w+b') as output:
                completed = subprocess.run([str(a) for a in arguments], stdout=output, stderr=subprocess.STDOUT,
                                           timeout=timeout, creationflags=flags)
                output.seek(0)
                completed.stderr = output.read()
                return completed
        password=secrets.token_urlsafe(32)
        password_file=directory/'init-password.txt'
        password_file.write_text(password,encoding='utf-8')
        try:
            initialized = command([initdb, '-D', data, '--auth=scram-sha-256', '--pwfile',password_file, '-U', 'codepulse_test', '--encoding=UTF8', '--no-locale'])
        finally:
            password_file.unlink(missing_ok=True)
        if initialized.returncode:
            raise RuntimeError('Temporary PostgreSQL initialization failed: ' + initialized.stderr.decode(errors='replace')[-2000:])
        started = command([pg_ctl, '-D', data, '-l', log, '-o', f'-h 127.0.0.1 -p {port} -c shared_buffers=32MB -c max_connections=10', '-w', '-t', '30', 'start'])
        if started.returncode:
            raise RuntimeError('Temporary PostgreSQL startup failed: ' + log.read_text(errors='replace')[-2000:])
        try:
            from sqlalchemy.engine import URL
            url=URL.create('postgresql+psycopg',username='codepulse_test',password=password,host='127.0.0.1',port=port,database='postgres')
            env = dict(os.environ, CODEPULSE_TEST_DATABASE_URL=url.render_as_string(hide_password=False),
                       CODEPULSE_TEST_ALLOW_ROLE_SETUP='1',CODEPULSE_TEST_POSTGRES_BIN=str(binary_directory))
            if backup_restore:
                result=subprocess.run([sys.executable,'-m','scripts.validate_backup_restore',str(binary_directory),str(directory)],
                                      cwd=root,env=env,capture_output=True,text=True,timeout=180,creationflags=flags)
                print(result.stdout,flush=True)
                report_path=directory/'backup-restore.json'
                return {'backend':'PostgreSQL','temporary_cluster':True,'test_exit_code':result.returncode,
                        'output':result.stdout,'stderr':result.stderr,'backup_restore':json.loads(report_path.read_text()) if report_path.exists() else None}
            selection = [] if all_tests else ['tests/test_postgres.py','tests/test_postgres_security.py','tests/test_postgres_workers.py']
            # A parent pytest retaining CodeBERT/PyTorch plus a semantic MCP
            # child exceeded this Windows job's memory budget. Separate heavy
            # test files into fresh processes; every test still executes.
            heavy=['tests/test_gnn.py','tests/test_semantic_runtime.py','tests/test_mcp.py','tests/test_runtime_integrations.py']
            batches=([[f'--ignore={path}' for path in heavy]]+[[path] for path in heavy]
                     if all_tests and isolate_ml else [selection])
            results=[]
            counts={'tests':0,'failures':0,'errors':0,'skipped':0}
            for number,arguments in enumerate(batches):
                junit=(Path(str(output_prefix)+f'-batch-{number}.xml') if output_prefix else directory/f'pytest-{number}.xml')
                batch_log=(Path(str(output_prefix)+f'-batch-{number}.log') if output_prefix else directory/f'pytest-{number}.log')
                batch_env=dict(env)
                if all_tests and isolate_ml and arguments in [[heavy[0]],[heavy[3]]]:
                    # GNN and Ollama/Docker contracts do not assert CodeBERT.
                    # Its actual encoder/persistence and semantic MCP tests remain
                    # fully enabled in their own immediately adjacent batches.
                    batch_env['CODEPULSE_EMBEDDING_MODEL']=''
                containment=None
                with batch_log.open('w',encoding='utf-8') as output:
                    process=subprocess.Popen([sys.executable,'-m','pytest',*arguments,'-q',f'--junitxml={junit}'],cwd=root,env=batch_env,
                                             stdout=output,stderr=subprocess.STDOUT,creationflags=flags,
                                             start_new_session=os.name!='nt')
                    try:
                        if os.name=='nt':
                            from codepulse.process_limits import contain
                            containment=contain(process._handle)
                        try:code=process.wait(timeout=600 if all_tests else 300)
                        except subprocess.TimeoutExpired:
                            code=124
                            if os.name!='nt':
                                import signal
                                os.killpg(process.pid,signal.SIGTERM)
                            else:process.terminate()
                            process.wait(timeout=10)
                    finally:
                        if containment is not None:
                            from codepulse.process_limits import release
                            release(containment) # Kill only owned test descendants, even on timeout.
                result=subprocess.CompletedProcess(process.args,code,batch_log.read_text(encoding='utf-8'), '')
                print(result.stdout,flush=True)
                if result.returncode:
                    print(result.stderr,file=sys.stderr)
                results.append({'selection':arguments,'exit_code':result.returncode,'output':result.stdout,'stderr':result.stderr})
                if junit.exists():
                    suites=ET.parse(junit).getroot()
                    for suite in ([suites] if suites.tag=='testsuite' else suites.findall('testsuite')):
                        for key in counts:
                            counts[key]+=int(suite.get(key,0))
            passed=counts['tests']-counts['failures']-counts['errors']-counts['skipped']
            summary=f"{passed} passed, {counts['failures']} failed, {counts['errors']} errors, {counts['skipped']} skipped (actual JUnit aggregate)"
            return {'backend':'PostgreSQL','temporary_cluster':True,'test_exit_code':max(r['exit_code'] for r in results),
                    'output':'\n'.join(r['output'] for r in results)+'\n'+summary,'batches':results,'junit_counts':counts,
                    'installed_software':False,'test_scope':'all' if all_tests else 'postgres','isolated_ml_processes':isolate_ml}
        finally:
            stopped = command([pg_ctl, '-D', data, '-m', 'fast', '-w', '-t', '30', 'stop'])
            if stopped.returncode:
                raise RuntimeError('Temporary PostgreSQL did not stop cleanly; inspect ' + str(directory))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--bin', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--all-tests', action='store_true', help='Run the complete suite against the temporary cluster.')
    parser.add_argument('--isolate-ml',action='store_true',help='Run heavyweight ML/MCP files in separate processes to bound resident memory; no tests omitted.')
    parser.add_argument('--backup-restore',action='store_true',help='Validate an actual app-data pg_dump/pg_restore in this temporary cluster.')
    args = parser.parse_args()
    if args.backup_restore and args.all_tests:
        parser.error('Backup/restore and the complete test suite are separate validation runs.')
    result = validate(args.bin, args.all_tests, args.isolate_ml, args.backup_restore, args.output.with_suffix(''))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2), encoding='utf-8')
    raise SystemExit(result['test_exit_code'])
