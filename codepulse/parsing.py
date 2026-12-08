"""Bound native source parsing in a disposable trusted subprocess."""
import json
import os
import subprocess
import sys
import threading

gate=threading.BoundedSemaphore(2)


def index(files):
    if os.getenv('CODEPULSE_JOB_BACKEND')!='redis' and os.getenv('CODEPULSE_ENV')!='production':
        from codepulse_core.engine import index as local_index
        return local_index(files)
    from codepulse.validation import validate
    validate(files)
    if not gate.acquire(blocking=False):
        raise ValueError('Source parser is busy. Retry shortly.')
    try:
        process=subprocess.Popen([sys.executable,'-m','codepulse.parsing'],stdin=subprocess.PIPE,
                                 stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                                 creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        containment=None
        if os.name=='nt':
            from codepulse.process_limits import contain
            containment=contain(process._handle)
        try:
            output,_=process.communicate(json.dumps(files).encode(),timeout=15)
        except subprocess.TimeoutExpired:
            process.kill();process.communicate(timeout=5)
            raise ValueError('Source parsing exceeded its hard 15-second process deadline.')
        finally:
            if containment is not None:
                from codepulse.process_limits import release
                release(containment)
        if process.returncode or len(output)>32*1024*1024:
            raise ValueError('Source parsing could not complete within its resource budget.')
        symbols,graph,warnings,unresolved=json.loads(output)
        return symbols,{name:set(edges) for name,edges in graph.items()},warnings,unresolved
    finally:
        gate.release()


if __name__=='__main__':
    from codepulse.validation import validate
    from codepulse_core.engine import index as build
    files=json.loads(sys.stdin.buffer.read(24*1024*1024+1))
    validate(files)
    symbols,graph,warnings,unresolved=build(files)
    output=json.dumps([symbols,{name:sorted(edges) for name,edges in graph.items()},warnings,unresolved])
    if len(output.encode())>32*1024*1024:
        raise ValueError('Index exceeds its output budget')
    sys.stdout.write(output)
