"""Actual containment probes. Only this script may attest a local runner deployment."""
import argparse
import json
import os
import subprocess
import tempfile
import time
import uuid
from pathlib import Path
from codepulse.sandbox import _execute, create_arguments, docker_command, daemon_info, policy_hash

PROBE = '''import os, socket, resource
from pathlib import Path
def test_isolation():
    assert os.geteuid() == 65532
    status = Path('/proc/self/status').read_text()
    assert 'NoNewPrivs:\\t1' in status
    assert 'Seccomp:\\t2' in status
    assert int(next(x.split(':')[1].strip() for x in status.splitlines() if x.startswith('CapEff:')), 16) == 0
    assert not Path('/var/run/docker.sock').exists()
    assert sorted(Path('/sys/class/net').iterdir()) == [Path('/sys/class/net/lo')]
    assert Path('/sys/fs/cgroup/memory.max').read_text().strip() == '268435456'
    assert Path('/sys/fs/cgroup/pids.max').read_text().strip() == '64'
    quota, period = map(int, Path('/sys/fs/cgroup/cpu.max').read_text().split())
    assert quota == period
    assert resource.getrlimit(resource.RLIMIT_NOFILE)[0] == 128
    for target in ('/workspace/forbidden.txt','/forbidden.txt'):
        try: Path(target).write_text('blocked')
        except OSError: pass
        else: raise AssertionError('Read-only mount/root allowed a write')
    with socket.socket() as s:
        s.settimeout(.3)
        try: s.connect(('1.1.1.1', 443))
        except OSError: pass
        else: raise AssertionError('Network connection escaped')
    Path('/tmp/scratch.txt').write_text('allowed scratch')
    assert not os.path.samefile('/workspace', os.getcwd())
'''


def validate(image, output, default=False):
    started = time.monotonic()
    info = daemon_info()
    assert info['OSType']=='linux' and 'name=userns' in info['SecurityOptions']
    assert any(s.startswith('name=seccomp') for s in info['SecurityOptions'])
    assert all(info[k] for k in ('MemoryLimit','SwapLimit','CpuCfsQuota','PidsLimit'))
    os.environ['CODEPULSE_RUNNER_IMAGE'] = image
    result = _execute({'test_isolation.py':PROBE, 'pytest.py':"raise RuntimeError('Untrusted pytest shadow loaded')"}, ['test_isolation.py'])
    assert result['verified'], result
    # Enforce a real wall-clock timeout and ensure cleanup of that exact container.
    timed_out = False
    tick = time.monotonic()
    try:
        _execute({'test_timeout.py':'import time\ndef test_timeout(): time.sleep(60)'}, ['test_timeout.py'], timeout=2)
    except subprocess.TimeoutExpired:
        timed_out = True
    assert timed_out and time.monotonic()-tick < 45
    # Exercise actual cgroup OOM enforcement in a separate trusted probe.
    name = 'codepulse-test-'+uuid.uuid4().hex
    with tempfile.TemporaryDirectory(prefix='codepulse-oom-') as directory:
        Path(directory,'test_oom.py').write_text('def test_oom():\n data=bytearray(512*1024*1024)\n assert data\n')
        try:
            subprocess.run(create_arguments(name,directory,image,['test_oom.py']),check=True,capture_output=True,timeout=20)
            subprocess.run(docker_command('start',name),check=True,capture_output=True,timeout=20)
            subprocess.run(docker_command('wait',name),check=True,capture_output=True,timeout=30)
            inspected=json.loads(subprocess.check_output(docker_command('inspect',name),timeout=20))[0]
            assert inspected['State']['OOMKilled'] and inspected['State']['ExitCode']==137
        finally:
            subprocess.run(docker_command('rm','--force',name),capture_output=True,timeout=20)
    leftovers=subprocess.check_output(docker_command('ps','-aq','--filter','name=codepulse-test-'),timeout=20).strip()
    assert not leftovers, 'Sandbox containers leaked after probes.'
    path=Path(os.getenv('CODEPULSE_SANDBOX_ATTESTATION','.codepulse/sandbox-attestation.json'))
    record={'daemon_id':info['ID'],'policy_sha256':policy_hash(),'validated_at':time.time(),'images':{image:True},'default_image':image}
    if path.exists():
        previous=json.loads(path.read_text(encoding='utf-8'))
        if previous.get('daemon_id')==record['daemon_id'] and previous.get('policy_sha256')==record['policy_sha256']:
            record['images'].update(previous['images'])
            if not default:
                record['default_image']=previous.get('default_image',next(iter(previous['images'])))
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(record,indent=2),encoding='utf-8')
    report={'status':'passed','attestation':record,'engine_version':info['ServerVersion'],
            'kernel':info['KernelVersion'],'security_options':info['SecurityOptions'],
            'isolation_run':result,'timeout_enforced':True,'oom_enforced':True,'cleanup_verified':True,
            'elapsed_seconds':time.monotonic()-started,
            'limitation':'Measured local containment checks, not an exhaustive kernel/container escape audit.'}
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k not in ('isolation_run','attestation')}))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('image')
    parser.add_argument('--output',type=Path,default=Path('docs/benchmarks/sandbox-runtime.json'))
    parser.add_argument('--default',action='store_true',help='Use this attested image in the local development profile.')
    args=parser.parse_args()
    validate(args.image,args.output,args.default)
