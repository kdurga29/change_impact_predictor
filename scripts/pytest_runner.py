"""Trusted container entry point. This file belongs to the pinned runner image."""
import os
import sys
import shutil
import base64

if __name__ == '__main__':
    # Import the image's pytest before adding untrusted repository modules.
    import pytest
    os.environ['PYTEST_DISABLE_PLUGIN_AUTOLOAD'] = '1'
    # The host bind stays read-only. Tests may write only in the bounded scratch
    # filesystem, which also accommodates repositories with writable fixtures.
    scratch = '/tmp/repository'
    shutil.copytree('/workspace', scratch)
    os.chdir(scratch)
    sys.path.insert(0, scratch)
    arguments = [a.replace('--rootdir=/workspace', '--rootdir='+scratch) for a in sys.argv[1:]]
    status = pytest.main(arguments)
    with open('/tmp/results.xml', 'rb') as report:
        xml = report.read(512001)
    if len(xml)>512000:
        raise RuntimeError('JUnit report exceeds output budget.')
    # tmpfs vanishes when a container stops. Transfer the bounded report while
    # still running; never grant a writable host mount for repository output.
    payload = b'\nCODEPULSE_JUNIT_V1:'+base64.b64encode(xml)+b'\n'
    while payload:
        payload=payload[os.write(1,payload):]
    raise SystemExit(status)
