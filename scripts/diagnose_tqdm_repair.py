"""Audit recorded model repairs as data. Never import or execute benchmark code."""
import ast
import json
from pathlib import Path


def signature_and_return(source):
    function=next(node for node in ast.walk(ast.parse(source))
                  if isinstance(node,ast.FunctionDef) and node.name=='tenumerate')
    returned=function.body[-1]
    call=returned.value
    return {'signature_ast':ast.dump(function.args,include_attributes=False),
            'return_source':ast.get_source_segment(source,returned),
            'enumerate_positional_arguments':len(call.args),
            'progress_positional_arguments':len(call.args[0].args)}


def diagnose():
    item=json.loads(Path('datasets/bugsinpy/tqdm-1.json').read_text(encoding='utf-8'))
    measured=json.loads(Path('docs/benchmarks/llm-patch-verification.json').read_text(encoding='utf-8'))
    path='tqdm/contrib/__init__.py'
    buggy=signature_and_return(item['sources']['buggy'][path])
    fixed=signature_and_return(item['sources']['fixed'][path])
    attempts=[]
    for attempt in measured['attempts']:
        observed={'attempt':attempt['attempt'],'recorded_error':attempt.get('error'),
                  'generation':attempt.get('generation'),'verified':attempt.get('verification',{}).get('verified',False)}
        if attempt.get('proposal'):
            observed['unchanged_edits']=sum(edit['old']==edit['new'] for edit in attempt['proposal']['edits'])
        if attempt.get('corrected'):
            proposed=signature_and_return(attempt['corrected'])
            observed.update(proposed=proposed,signature_changed=proposed['signature_ast']!=buggy['signature_ast'],
                            buggy_return_preserved=proposed['return_source']==buggy['return_source'])
        attempts.append(observed)
    report={'scope':'Static audit of actual recorded attempts and published paired source; no execution or new inference.',
            'buggy':buggy,'published_fixed_reference':fixed,'attempts':attempts,
            'findings':['Buggy code forwards start into tqdm_class, leaving enumerate with one positional argument.',
                        'The published fixed reference forwards start into enumerate, preserving the public signature.',
                        'Recorded attempt 1 is a no-op. Attempt 2 changes the default start to 42 and leaves the defective return unchanged.',
                        'The explanation reverses the real forwarding error; it is not trustworthy reasoning.',
                        'Current candidate validation excludes whole function-definition spans. It rejects the old broad edits, but new actual model inference and Docker verification remain necessary.'],
            'source_execution_performed':False,'new_model_inference_performed':False,'verified':False}
    Path('docs/benchmarks/tqdm-repair-diagnosis.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    diagnose()
