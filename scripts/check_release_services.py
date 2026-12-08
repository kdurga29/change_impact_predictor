"""Bounded, read-only service checks. Listening sockets are not health evidence."""
import json
from pathlib import Path
import subprocess
import time
import urllib.request
import redis
from redis.retry import Retry
from redis.backoff import NoBackoff


def main():
    report={'checked_at':time.time(),'checks':{}}
    def check(name,action):
        started=time.monotonic()
        try:
            result=action()
            report['checks'][name]={'passed':True,'result':result,'elapsed_seconds':round(time.monotonic()-started,3)}
        except Exception as error:
            report['checks'][name]={'passed':False,'error':type(error).__name__+': '+str(error)[:500],
                                     'elapsed_seconds':round(time.monotonic()-started,3)}
    check('redis',lambda:redis.Redis.from_url('redis://127.0.0.1:6379/15',socket_connect_timeout=2,socket_timeout=3,retry=Retry(NoBackoff(),0)).ping())
    def request(url):
        with urllib.request.urlopen(url,timeout=3) as response:
            return {'status':response.status,'body':json.loads(response.read(100000))}
    check('ollama',lambda:request('http://127.0.0.1:11434/api/tags'))
    check('postgres_api',lambda:request('http://127.0.0.1:8000/api/ready'))
    def guest():
        result=subprocess.run(['wsl.exe','-d','Ubuntu','--','true'],capture_output=True,timeout=10)
        if result.returncode:
            raise RuntimeError(result.stdout.decode('utf-16-le',errors='replace')[:400])
        return {'returncode':result.returncode}
    check('ubuntu_guest',guest)
    Path('docs/benchmarks/release-services.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    main()
