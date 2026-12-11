"""Contract tests use explicit model stubs; these are not real inference validation."""
import json
import pytest
from codepulse.workflow import investigate, agent_steps

FILES = {'a.py': 'def f(): return 1\ndef caller(): return f()',
         'test_a.py': 'from a import caller\ndef test_caller(): assert caller()==1'}


def test_agent_allowlist_rejects_unsupported_tool_before_actions(monkeypatch):
    from codepulse import inference
    monkeypatch.setattr(inference, 'generate', lambda *a, **kw: {
        'text': json.dumps({'steps': [{'tool': 'source', 'symbol': 'a.f'}, {'tool': 'shell', 'question': 'unsafe'}]})})
    trace = []
    import time
    with pytest.raises(ValueError):
        agent_steps(FILES, 'a.f', 'investigate', trace, time.monotonic()+30)
    assert not trace


def test_agent_records_real_allowlisted_results(monkeypatch):
    from codepulse import inference
    monkeypatch.setattr(inference, 'generate', lambda *a, **kw: {
        'text': json.dumps({'steps': [{'tool': 'dependencies', 'symbol': 'a.caller'}]})})
    monkeypatch.delenv('CODEPULSE_OLLAMA_MODEL', raising=False)
    result = investigate(FILES, 'a.f', 'caller', agentic=True)
    assert result['agent_status'] == 'completed'
    assert result['actions'] == 5
    step = next(s for s in result['trace'] if s['action'] == 'dependencies')
    assert step['detail']['calls'] == ['a.f']
    assert result['repository_modified'] is False


def test_missing_model_retains_observed_evidence(monkeypatch):
    from codepulse import workflow
    def unavailable(*args,**kwargs):
        raise RuntimeError('unavailable')
    monkeypatch.setattr(workflow, 'assistant', unavailable)
    result = investigate(FILES, 'a.f', 'caller')
    assert result['evidence']
    assert result['tests']
    assert result['trace'][-1]['status'] == 'unavailable'


def test_agent_observations_reach_the_final_explanation(monkeypatch):
    from codepulse import workflow, inference
    monkeypatch.setattr(inference, 'generate', lambda *a, **kw: {
        'text': json.dumps({'steps': [{'tool': 'dependencies', 'symbol': 'a.caller'}]}), 'provider':'test stub'})
    observed = []
    def explain(files, question, timeout, observations, prepared):
        assert prepared[0][0]['symbol']=='a.f'
        assert prepared[0][0]['selection']=='explicit function focus'
        observed.extend(observations)
        return {'answer': 'Explicit contract stub', 'mode': 'retrieval only'}
    monkeypatch.setattr(workflow, 'assistant', explain)
    result = investigate(FILES, 'a.f', 'caller', agentic=True)
    assert any(step['detail'].get('calls') == ['a.f'] for step in observed)
    assert result['planning_generation']['provider'] == 'test stub'


def test_local_transport_requires_complete_bounded_generation(monkeypatch):
    from codepulse import inference
    monkeypatch.setenv('CODEPULSE_RUNTIME_PROFILE', 'transport-contract-test')
    monkeypatch.delenv('CODEPULSE_OLLAMA_MODEL', raising=False)
    with pytest.raises(inference.ModelUnavailable):
        inference.generate('question')
    monkeypatch.setenv('CODEPULSE_OLLAMA_MODEL', 'test-only-transport')
    with pytest.raises(ValueError):
        inference.generate('x'*100001)
