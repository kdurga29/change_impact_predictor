"""Exercise real semantic retrieval through a fresh local HTTP server, then stop it."""
import argparse
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path


def validate(model, output):
    root = Path(__file__).resolve().parents[1]
    started = time.monotonic()
    with socket.socket() as listener:
        listener.bind(('127.0.0.1', 0))
        port = listener.getsockname()[1]
    (root/'.codepulse').mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='semantic-api-', dir=root/'.codepulse') as temporary:
        directory = Path(temporary)
        env = dict(os.environ, CODEPULSE_ENV='development', CODEPULSE_DATABASE_URL='sqlite:///'+str(directory/'app.db'),
                   CODEPULSE_REDIS_URL='', CODEPULSE_OLLAMA_MODEL='', CODEPULSE_EMBEDDING_BACKEND='transformers',
                   CODEPULSE_EMBEDDING_MODEL=str(model.resolve()), CODEPULSE_VECTOR_PATH=str(directory/'vectors.db'))
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with (directory/'server.log').open('w+b') as log:
            process = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'codepulse.api:app', '--host', '127.0.0.1',
                                        '--port', str(port)], cwd=root, env=env, stdout=log, stderr=subprocess.STDOUT,
                                       creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
            try:
                url = f'http://127.0.0.1:{port}'
                deadline = time.monotonic()+90
                while True:
                    try:
                        with opener.open(url+'/api/ready', timeout=2) as response:
                            assert response.status == 200
                        break
                    except OSError:
                        if process.poll() is not None or time.monotonic() >= deadline:
                            log.flush(); log.seek(0)
                            raise RuntimeError('Semantic HTTP startup failed: '+log.read().decode(errors='replace')[-4000:])
                        time.sleep(.2)
                startup_seconds = time.monotonic()-started
                payload = {'files': {'billing.py':'def invoice_total(prices):\n return sum(prices)',
                                     'image.py':'def image_dimensions(image):\n return image.width, image.height'},
                           'query':'calculate invoice amount'}
                request = urllib.request.Request(url+'/api/explain', data=json.dumps(payload).encode(),
                                                 headers={'Content-Type':'application/json'})
                tick = time.monotonic()
                with opener.open(request, timeout=60) as response:
                    result = json.load(response)
                assert result['retrieval']['semantic_available'] and result['evidence']
                report = {'transport':'actual loopback HTTP /api/explain', 'status':'passed',
                          'startup_seconds':startup_seconds, 'request_seconds':time.monotonic()-tick,
                          'retrieval':result['retrieval'], 'returned_symbols':[x['symbol'] for x in result['evidence']],
                          'model_inference':'Embedding inference only; no coding model configured.',
                          'temporary_database':True, 'imported_source_execution':False}
                output.parent.mkdir(parents=True, exist_ok=True)
                output.write_text(json.dumps(report, indent=2), encoding='utf-8')
                print(json.dumps(report))
            finally:
                if process.poll() is None:
                    if os.name == 'nt':
                        subprocess.run(['taskkill', '/PID', str(process.pid), '/T', '/F'], capture_output=True, timeout=20)
                    else:
                        process.terminate()
                    process.wait(timeout=20)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('model', type=Path)
    parser.add_argument('--output', type=Path, default=Path('docs/benchmarks/semantic-http.json'))
    args = parser.parse_args()
    validate(args.model, args.output)
