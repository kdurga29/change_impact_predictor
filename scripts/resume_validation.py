"""Run local acceptance commands while keeping the recovered WSL guest alive."""
import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from codepulse.local_runtime import services


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=['probe', 'four', 'suite', 'browser', 'platform', 'repair', 'sandbox'])
    args = parser.parse_args()
    with services():
        # Give Windows localhost forwarding time to attach to the running guest.
        time.sleep(3)
        if args.mode == 'probe':
            import redis
            import urllib.request
            from codepulse.sandbox import daemon_info
            info = daemon_info()
            result = {'checked_at': datetime.now(timezone.utc).isoformat(),
                      'redis': redis.Redis.from_url('redis://127.0.0.1:6379/15', socket_connect_timeout=5).ping(),
                      'docker': {key: info[key] for key in ('ID', 'ServerVersion', 'KernelVersion', 'SecurityOptions')}}
            with urllib.request.urlopen('http://127.0.0.1:11434/api/tags', timeout=5) as response:
                result['ollama'] = json.load(response)
            if os.name == 'nt':
                prefix = ['wsl', '-d', os.getenv('CODEPULSE_WSL_DISTRIBUTION', 'Ubuntu'), '--']
                result['services'] = subprocess.check_output(
                    prefix + ['systemctl', 'is-active', 'docker', 'redis-server', 'codepulse-ollama'],
                    text=True, timeout=20)
                result['ollama_service_account'] = subprocess.check_output(
                    prefix + ['systemctl', 'show', 'codepulse-ollama', '-p', 'User', '-p', 'MemoryMax', '-p', 'MemorySwapMax'],
                    text=True, timeout=20)
            Path('docs/benchmarks/recovered-services.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
            print(json.dumps(result), flush=True)
            return
        os.environ.update(CODEPULSE_VALIDATE_RUNTIME='1', CODEPULSE_VALIDATE_SEMANTIC='1',
                          CODEPULSE_TEST_REDIS_URL='redis://127.0.0.1:6379/15',
                          HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1')
        # Keep CodeBERT out of the inference-only checks on this low-memory host.
        if args.mode in ('four', 'repair'):
            os.environ.pop('CODEPULSE_EMBEDDING_MODEL', None)
        commands = {
            'four': [sys.executable, '-m', 'pytest', 'tests/test_runtime_integrations.py', 'tests/test_redis_runtime.py', '-q', '--junitxml=docs/benchmarks/recovered-four-live.xml'],
            'suite': [sys.executable, '-m', 'scripts.validate_postgres', '--bin', 'C:/Program Files/PostgreSQL/18/bin', '--all-tests', '--isolate-ml', '--output', os.getenv('CODEPULSE_VALIDATION_OUTPUT', 'docs/benchmarks/recovered-complete-suite.json')],
            'repair': [sys.executable, '-m', 'scripts.validate_llm_patch'],
            'browser': ['npm.cmd', 'run', 'test:e2e', '--', '--reporter=list,junit'],
            'platform': ['npm.cmd', 'run', 'test:e2e', '--', '--reporter=list,junit'],
            'sandbox': [sys.executable, '-m', 'scripts.validate_sandbox', 'sha256:336d774f071f66cd9c5456c896b5e0d80b8f8f09504af458e9986f8a554fe07d', '--output', 'docs/benchmarks/recovered-sandbox-benchmark.json'],
        }
        if args.mode == 'repair':
            os.environ['CODEPULSE_RUNNER_IMAGE'] = 'sha256:336d774f071f66cd9c5456c896b5e0d80b8f8f09504af458e9986f8a554fe07d'
        if args.mode in ('browser', 'platform'):
            os.environ.update(CODEPULSE_E2E_RUNTIME='1' if args.mode == 'browser' else '0',
                              CODEPULSE_E2E_PRODUCTION='1', CODEPULSE_EMBEDDING_MODEL='',
                              PLAYWRIGHT_JUNIT_OUTPUT_FILE=os.getenv('CODEPULSE_BROWSER_JUNIT_OUTPUT', f'docs/benchmarks/recovered-{args.mode}-browser.xml'))
        command = commands[args.mode]
        # cmd is needed only to launch the fixed npm batch executable on Windows.
        if args.mode in ('browser', 'platform') and os.name == 'nt':
            command = ['cmd.exe', '/c', *command]
        raise SystemExit(subprocess.call(command))


if __name__ == '__main__':
    main()
