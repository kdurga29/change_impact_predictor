"""Bounded health checks; never starts a guest, loads a model or prints credentials."""
import json
import os
from pathlib import Path
import subprocess
import time
import urllib.request
from scripts.validate_sequential import memory


def main():
    report = {'checked_at': time.time(), 'memory': memory(), 'checks': {}}
    def check(name, action):
        started = time.monotonic()
        try:
            report['checks'][name] = {'passed': True, 'result': action()}
        except Exception as error:
            report['checks'][name] = {'passed': False, 'error_type': type(error).__name__}
        report['checks'][name]['seconds'] = round(time.monotonic()-started, 3)
    def request(url):
        # Explicit loopback avoids unrelated system proxy discovery.
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(url, timeout=2) as response:
            return {'status': response.status, 'body': json.loads(response.read(100000))}
    def redis_ping():
        import redis
        from redis.retry import Retry
        from redis.backoff import NoBackoff
        return redis.Redis(host='127.0.0.1', port=6379, socket_connect_timeout=1,
                           socket_timeout=1, retry=Retry(NoBackoff(), 0)).ping()
    check('redis_ping', redis_ping)
    check('ollama_models', lambda: request('http://127.0.0.1:11434/api/tags'))
    check('api_ready', lambda: request('http://127.0.0.1:8000/api/ready'))
    check('frontend_proxy', lambda: request('http://127.0.0.1:3000/api/backend/health'))
    def postgres():
        import psycopg
        from sqlalchemy.engine import make_url
        settings=json.loads(Path('.codepulse/production-postgres/profile.json').read_text(encoding='utf-8'))
        url=make_url(settings['database_url'])
        with psycopg.connect(host=url.host, port=url.port, user=url.username, password=url.password,
                             dbname=url.database, connect_timeout=2) as db:
            version=db.execute('SELECT version FROM schema_version').fetchone()[0]
            restricted=db.execute("SELECT NOT rolsuper AND NOT rolcreatedb AND NOT rolcreaterole FROM pg_roles WHERE rolname=current_user").fetchone()[0]
            return {'schema_version': version, 'restricted_role': restricted,
                    'snapshots': db.execute('SELECT count(*) FROM snapshots').fetchone()[0]}
    check('configured_postgres', postgres)
    if os.name == 'nt':
        def wsl_status():
            result=subprocess.run(['wsl.exe', '--list', '--verbose'], capture_output=True, timeout=4,
                                  creationflags=subprocess.CREATE_NO_WINDOW)
            if result.returncode:
                raise RuntimeError('WSL status unavailable.')
            return result.stdout.decode('utf-16-le', errors='replace').replace('\x00', '')
        check('wsl_status', wsl_status)
    report['live_inference_verified'] = False
    report['checks']['docker_execution'] = {'passed': False, 'state': 'not validated',
        'reason': 'Configured Docker execution uses WSL; this bounded probe does not start a guest or run containers.'}
    report['checks']['durable_worker_recovery'] = {'passed': False, 'state': 'not validated',
        'reason': 'Requires healthy Redis and a separately running durable supervisor; no recovery result is inferred from API readiness.'}
    report['limitation'] = 'Service discovery is not inference, worker recovery or container execution acceptance. No WSL guest or AI model was started by this probe.'
    output=Path('docs/benchmarks/completion-services.json')
    output.write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
