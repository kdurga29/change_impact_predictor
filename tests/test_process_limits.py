"""Actual OS process containment, independent of imported-code/Docker tests."""
import os
import subprocess
import sys
import pytest


@pytest.mark.skipif(os.name!='nt',reason='Windows Job Object contract; Linux deployment uses container limits')
def test_closing_supervisor_job_kills_its_actual_child(tmp_path):
    from codepulse.process_limits import contain,release
    marker=tmp_path/'completed.txt'
    child=subprocess.Popen([sys.executable,'-c','import time,pathlib,sys; time.sleep(30); pathlib.Path(sys.argv[1]).write_text("completed")',str(marker)])
    handle=None
    try:
        handle=contain(child._handle)
        assert child.poll() is None
        release(handle);handle=None
        child.wait(timeout=5) # Windows KILL_ON_JOB_CLOSE may report exit code zero.
        assert not marker.exists() # The trusted 30-second operation did not complete.
    finally:
        if handle is not None:
            release(handle)
        if child.poll() is None:
            child.kill();child.wait(timeout=5)


def test_actual_bounded_source_parser_preserves_resolved_graph(monkeypatch):
    from codepulse.parsing import index
    monkeypatch.setenv('CODEPULSE_JOB_BACKEND','redis')
    symbols,graph,warnings,unresolved=index({'core.py':'def f(): return 1\ndef caller(): return f()'})
    assert symbols['core.f']['line']==1 and graph['core.caller']=={'core.f'}
