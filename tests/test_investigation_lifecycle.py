"""Control/ownership contracts. These stubs are not AI acceptance evidence."""
import json
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import numpy as np
import pytest

FILES = {'pkg.py':'import json\ndef send(payload):\n return json.dumps(payload)\ndef unused():\n return 1\n',
         'tests/test_pkg.py':'from pkg import send\ndef test_send():\n assert send({}) == "{}"\n'}


def test_repository_question_without_function_and_call_categories(monkeypatch):
    monkeypatch.delenv('CODEPULSE_OLLAMA_MODEL', raising=False)
    monkeypatch.delenv('CODEPULSE_EMBEDDING_MODEL', raising=False)
    from codepulse.workflow import investigate
    from codepulse_core.engine import analyze
    result = investigate(FILES, None, 'How does send serialize payload?')
    assert result['scope'] == 'Entire repository' and result['evidence']
    result = analyze(FILES, changed='pkg.unused')
    assert result['dependency_context']['callers'] == 0
    assert result['call_coverage']['external'] == 1
    assert sum(result['call_coverage'].values()) == result['resolution_summary']['total_calls']
    assert 'not been validated' in result['ranking_explanation'] or 'none has been validated' in result['ranking_explanation']


def test_semantic_reranking_is_bounded_before_encoding(monkeypatch):
    from codepulse import retrieval
    monkeypatch.setenv('CODEPULSE_EMBEDDING_MODEL', 'explicit-contract-test')
    observed = []
    def encode(documents, query, model):
        observed.append(len(documents))
        return np.ones(len(documents))
    monkeypatch.setattr(retrieval, 'semantic_scores', encode)
    files = {'many.py':'\n'.join(f'def target_{i}():\n return {i}\n' for i in range(90))}
    result, info = retrieval.search(files, 'target_50')
    assert result and observed == [12]
    assert info['total_chunks'] >= 90 and info['semantic_candidates'] == 12
    assert 'shortlist' in info['semantic_scope']


def test_cancellation_closes_actual_upstream_stream(monkeypatch):
    from codepulse import inference
    monkeypatch.setenv('CODEPULSE_RUNTIME_PROFILE', 'transport-contract-test')
    from codepulse.investigation_control import InvestigationControl, InvestigationStopped
    ready, closed = threading.Event(), threading.Event()
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass
        def do_POST(self):
            self.rfile.read(int(self.headers['Content-Length']))
            self.send_response(200)
            self.end_headers()
            try:
                for _ in range(100):
                    self.wfile.write(b'{"response":"x","done":false}\n')
                    self.wfile.flush()
                    ready.set()
                    time.sleep(.03)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                closed.set()
    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    original = inference.http.client.HTTPConnection
    monkeypatch.setattr(inference.http.client, 'HTTPConnection', lambda host, port, **kwargs:original(host, server.server_port, **kwargs))
    monkeypatch.setenv('CODEPULSE_OLLAMA_MODEL', 'transport-contract-test')
    control, errors = InvestigationControl(10), []
    def run():
        try:
            inference.generate('transport test', control=control)
        except Exception as error:
            errors.append(error)
    serving, worker = threading.Thread(target=server.serve_forever, daemon=True), threading.Thread(target=run)
    serving.start()
    try:
        worker.start()
        assert ready.wait(3)
        control.cancelled.set()
        worker.join(2)
        assert not worker.is_alive()
        assert errors and isinstance(errors[0], InvestigationStopped)
        assert closed.wait(2)
    finally:
        server.shutdown()
        server.server_close()


def test_task_deadline_and_cancellation_are_terminal(monkeypatch):
    from codepulse import investigations, workflow
    def wait(files, symbol, question, agentic, control):
        while True:
            control.check()
            time.sleep(.01)
    monkeypatch.setattr(workflow, 'investigate', wait)
    owner = uuid.uuid4().hex
    task = investigations.start(owner, 'project', FILES, None, 'question', False, seconds=.05)
    for _ in range(100):
        if task.state in investigations.TERMINAL:
            break
        time.sleep(.01)
    assert task.state == 'timed_out' and task.error
    task = investigations.start(owner, 'project', FILES, None, 'question', False)
    assert investigations.get(task.id, 'another-user', 'project') is None
    assert investigations.get(task.id, owner, 'another-project') is None
    assert investigations.cancel(task)['state'] == 'cancelled'
    time.sleep(.05)
    assert task.state == 'cancelled' and task.result is None
