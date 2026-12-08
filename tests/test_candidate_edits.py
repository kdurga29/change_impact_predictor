"""Edit validation contracts; no claim of model inference from these tests."""
import pytest
from codepulse.local_model import Edit, apply_edits


def test_exact_unique_model_edits_preserve_the_rest():
    assert apply_edits('def f():\n return 1\n',[Edit(old='return 1',new='return 2')])=='def f():\n return 2\n'
    with pytest.raises(ValueError,match='unique'):
        apply_edits('x=1\ny=1',[Edit(old='1',new='2')])
    with pytest.raises(ValueError):
        apply_edits('return 1',[Edit(old='return 2',new='return 3')])
    with pytest.raises(ValueError):
        apply_edits('return 1',[Edit(old='return 1',new='return 1')])


def test_named_function_repair_rejects_edits_to_an_unrelated_function(monkeypatch):
    import json
    from codepulse import inference
    from codepulse.local_model import candidate
    def generated(*args,**kwargs):
        choices=kwargs['schema']['$defs']['Edit']['properties']['old']['enum']
        assert ' return 9' not in choices
        return {'text':json.dumps({'edits':[{'old':' return 9','new':' return 10'}],'explanation':'Explicit out-of-scope contract stub'})}
    monkeypatch.setattr(inference,'generate',generated)
    with pytest.raises(RuntimeError,match='outside the requested function'):
        candidate({'core.py':'def total(a,b):\n return a-b\ndef unrelated():\n return 9\n'},'core.py','Fix total for correct addition')


def test_function_focused_statement_contract_rejects_whole_signature_replacement(monkeypatch):
    import json
    from codepulse import inference
    from codepulse.local_model import candidate
    source='def indexed(items, start=0):\n    return list(enumerate(items))\n'
    def generated(*args,**kwargs):
        choices=kwargs['schema']['$defs']['Edit']['properties']['old']['enum']
        assert choices==['    return list(enumerate(items))']
        return {'text':json.dumps({'edits':[{'old':source.rstrip(),'new':source.replace('start=0','start=42').rstrip()}],
                                  'explanation':'Contract stub reproducing the historical broad-edit mistake.'})}
    monkeypatch.setattr(inference,'generate',generated)
    with pytest.raises(RuntimeError,match='outside the requested function'):
        candidate({'core.py':source},'core.py','Fix indexed argument forwarding without changing its signature')
