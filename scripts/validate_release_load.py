"""Bounded local API/PostgreSQL load probe; not a sustained multi-tenant claim."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import statistics
import time
import urllib.request


def main():
    # Fixed local transport must not consult host proxy discovery/credentials.
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    def probe(i):
        started=time.monotonic()
        url='http://127.0.0.1:8000/api/'+('ready' if i%2 else 'health')
        try:
            with opener.open(url,timeout=10) as response:
                body=json.load(response)
                return {'status':response.status,'elapsed_ms':round((time.monotonic()-started)*1000,2),'body':body}
        except Exception as error:
            return {'status':0,'elapsed_ms':round((time.monotonic()-started)*1000,2),'error':str(error)}
    started=time.monotonic()
    with ThreadPoolExecutor(max_workers=8) as pool:
        requests=list(pool.map(probe,range(120)))
    times=sorted(r['elapsed_ms'] for r in requests)
    p95=times[int(.95*(len(times)-1))]
    http_passed=all(r['status']==200 for r in requests)
    report={'scope':'Local HTTP API plus restricted-role PostgreSQL readiness. Redis/AI/container load is NOT validated by this probe.',
            'transport':'Fixed loopback HTTP; environment/system proxies disabled',
            'requests':len(requests),'concurrency':8,'elapsed_seconds':round(time.monotonic()-started,3),
            'passed':http_passed and p95<=1000,'http_passed':http_passed,'latency_target_p95_ms':1000,
            'p50_ms':statistics.median(times),'p95_ms':p95,
            'maximum_ms':max(times),'errors':[r for r in requests if r['status']!=200],
            'sustained_capacity_or_production_certified':False}
    Path('docs/benchmarks/release-load.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2))
    raise SystemExit(0 if report['passed'] else 1)


if __name__=='__main__':
    main()
