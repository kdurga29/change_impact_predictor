"""Run every Python test file in a fresh process on memory-constrained hosts.

Opt-in live integrations retain their existing pytest guards. Blocked native-ML
batches are reported as blocked, never counted as passes or synthetic skips.
"""
import argparse
import ctypes
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import xml.etree.ElementTree as ET


def memory():
    if os.name != 'nt':
        return None
    class Status(ctypes.Structure):
        _fields_ = [('length', ctypes.c_ulong), ('load', ctypes.c_ulong),
                    *[(name, ctypes.c_ulonglong) for name in
                      ('total_physical', 'free_physical', 'total_commit', 'free_commit',
                       'total_virtual', 'free_virtual', 'extended')]]
    status = Status()
    status.length = ctypes.sizeof(status)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        raise OSError('Cannot inspect Windows memory budget.')
    return {name + '_mib': round(getattr(status, name) / 1048576)
            for name in ('total_physical', 'free_physical', 'total_commit', 'free_commit')}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=Path('docs/benchmarks/completion-python.json'))
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    os.chdir(root)
    reports = root / '.codepulse/sequential-tests'
    reports.mkdir(exist_ok=True)
    env = dict(os.environ, OMP_NUM_THREADS='1', MKL_NUM_THREADS='1',
               OPENBLAS_NUM_THREADS='1', TOKENIZERS_PARALLELISM='false',
               HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1',
               PYTEST_DISABLE_PLUGIN_AUTOLOAD='1')
    result = {'started_at': time.time(), 'batches': [],
              'counts': dict(tests=0, failures=0, errors=0, skipped=0),
              'scope': 'Every tests/test_*.py file, one process at a time; existing opt-in guards preserved.'}
    for test_file in sorted((root / 'tests').glob('test_*.py')):
        measured = memory()
        batch = {'file': test_file.relative_to(root).as_posix(), 'memory_before': measured}
        # PyTorch/CodeBERT mappings require commit headroom even when RAM is paged.
        native_ml = test_file.name == 'test_gnn.py' or (test_file.name == 'test_semantic_runtime.py' and env.get('CODEPULSE_VALIDATE_SEMANTIC') == '1')
        if native_ml and measured and measured['free_commit_mib'] < 2048:
            batch.update(status='blocked', reason='Less than 2048 MiB system commit headroom for native ML.')
        else:
            junit = reports / (test_file.stem + '.xml')
            junit.unlink(missing_ok=True)
            log = reports / (test_file.stem + '.log')
            started = time.monotonic()
            try:
                with log.open('w', encoding='utf-8') as output:
                    run = subprocess.run([sys.executable, '-m', 'pytest', str(test_file), '-q', '--tb=short',
                                          f'--junitxml={junit}'], env=env, stdout=output, stderr=subprocess.STDOUT,
                                         timeout=600, creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
                batch.update(status='passed' if run.returncode == 0 else 'failed', exit_code=run.returncode,
                             duration_seconds=round(time.monotonic()-started, 2), output=log.read_text(encoding='utf-8'))
                if junit.exists():
                    tree = ET.parse(junit).getroot()
                    for suite in ([tree] if tree.tag == 'testsuite' else tree.findall('testsuite')):
                        for key in result['counts']:
                            result['counts'][key] += int(suite.get(key, 0))
            except subprocess.TimeoutExpired:
                batch.update(status='failed', reason='Batch exceeded 600-second deadline.')
        result['batches'].append(batch)
        print(batch['file'], batch['status'], flush=True)
        args.output.write_text(json.dumps(result, indent=2), encoding='utf-8')
    result['finished_at'] = time.time()
    result['complete'] = all(b['status'] == 'passed' for b in result['batches'])
    args.output.write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps({k: v for k, v in result.items() if k != 'batches'}))
    return 0 if result['complete'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
