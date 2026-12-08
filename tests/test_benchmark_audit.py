import io
import zipfile
from codepulse_core.repository_benchmark import benchmark


def test_offline_archive_audit_never_executes_source(tmp_path):
    archive = tmp_path/'source.zip'
    marker = tmp_path/'must-not-exist'
    with zipfile.ZipFile(archive, 'w') as stream:
        stream.writestr('repo/a.py', f'raise RuntimeError("must never execute")\ndef f(): return len([])')
    report = benchmark('https://github.com/example/fixture', 'test-only-source', archive=archive)
    assert report['functions'] == 1
    assert report['resolution_summary']['categories']['builtin'] == 1
    assert report['accuracy_metrics'] is None
    assert not marker.exists()
