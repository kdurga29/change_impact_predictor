"""Opt-in configuration for this machine's free, locally provisioned services."""
import json
import os
import subprocess
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def services():
    """Keep WSL alive for the API lifetime; close only our own stdin helper."""
    helper=None
    try:
        if os.name=='nt':
            distribution=os.getenv('CODEPULSE_WSL_DISTRIBUTION','Ubuntu')
            helper=subprocess.Popen(['wsl','-d',distribution,'--','cat'],
                                    stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                                    creationflags=subprocess.CREATE_NO_WINDOW)
            # Cold guest startup can exceed the Docker attestation probe's
            # 20-second timeout. Wait for the guest before checking the daemon;
            # this does not start services or bypass attestation.
            subprocess.run(['wsl','-d',distribution,'--','true'],check=True,
                           capture_output=True,timeout=60,creationflags=subprocess.CREATE_NO_WINDOW)
        yield configure()
    finally:
        if helper is not None:
            helper.stdin.close()
            try:
                helper.wait(timeout=5)
            except subprocess.TimeoutExpired:
                helper.terminate()
                helper.wait(timeout=5)


def configure():
    if os.getenv('CODEPULSE_ENV','development')!='development':
        raise RuntimeError('The local integration profile is for development only.')
    # This opt-in profile shares a small Windows/WSL host with the browser.
    # Bound native BLAS pools before the API/encoder imports NumPy/PyTorch.
    for name in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
        os.environ.setdefault(name,'1')
    root=Path(__file__).resolve().parents[1]
    path=root/'.codepulse/sandbox-attestation.json'
    record=json.loads(path.read_text(encoding='utf-8'))
    if not record.get('images'):
        raise RuntimeError('Validate a pinned Docker runner before enabling local integrations.')
    settings={'CODEPULSE_DOCKER_BACKEND':'wsl' if os.name=='nt' else 'native',
              'CODEPULSE_SANDBOX_ATTESTATION':str(path),'CODEPULSE_SANDBOX_VALIDATED':'1',
              'CODEPULSE_RUNNER_IMAGE':record.get('default_image',next(iter(record['images']))),
              'CODEPULSE_OLLAMA_MODEL':'qwen2.5-coder:1.5b-instruct-q4_K_M',
              'CODEPULSE_REDIS_URL':'redis://127.0.0.1:6379/0',
              'CODEPULSE_EMBEDDING_BACKEND':'transformers',
              'CODEPULSE_EMBEDDING_MODEL':str(root/'models/codebert-base'),
              'CODEPULSE_RUNTIME_PROFILE':'full-ai','CODEPULSE_MAX_ACTIVE_WORKERS':'1',
              'CODEPULSE_OLLAMA_KEEP_ALIVE':'15s'}
    for name,value in settings.items():
        os.environ.setdefault(name,value)
    from codepulse.sandbox import require_validation
    require_validation()
    return settings
