"""Generate a real model patch for a public regression and test it only in Docker."""
import json
import os
from pathlib import Path
from codepulse.local_model import candidate
from codepulse.verification import verify_candidate
from scripts.record_bugsinpy import assets, testing_path


def validate():
    dataset=Path('datasets/bugsinpy')
    item=json.loads((dataset/'tqdm-1.json').read_text(encoding='utf-8'))
    before=item['sources']['fixed']
    changed={p:s for p,s in item['sources']['buggy'].items() if not testing_path(p)}
    changed.update({p:s for p,s in before.items() if testing_path(p)})
    fixtures=assets(dataset/item['archive_paths']['fixed'])
    executions=json.loads(Path('docs/benchmarks/bugsinpy-executions.json').read_text())
    observation=next(r for r in executions if r['repository']=='tqdm/tqdm' and r['bug']==1)
    failures=[t for t in observation['changed']['tests'] if t['state']=='failed']
    excerpts=[dict(name=t['name'],traceback=t['traceback'][:800]+'\n...\n'+t['traceback'][-1600:]) for t in failures]
    question=('Fix the regression in tenumerate using the observed failing test. Preserve the function signature, progress wrapper, tqdm_kwargs and numpy behavior. '
              'test_enumerate supplies start=42 and the traceback shows prefix=42 in format_meter: investigate argument forwarding. '
              'Repair guidance: start is the enumerate starting index; pass it to Python enumerate rather than to tqdm_class. '
              'Do not edit tests. Observed failure excerpts:\n'+json.dumps(excerpts)[:4000])
    path='tqdm/contrib/__init__.py'
    report={'repository':'tqdm/tqdm','bug':1,'path':path,'attempts':[],
            'source_revisions':item['bug_info'],'model':os.environ['CODEPULSE_OLLAMA_MODEL'],
            'scope':'Real public paired regression; only unchanged tests_contrib.py is the verification scope.'}
    report['repair_guidance']='The request supplies an argument-forwarding hypothesis based on the observed prefix=42 traceback. This is guided repair, not autonomous root-cause accuracy.'
    for attempt in range(2):
        record={'attempt':attempt+1}
        try:
            proposed=candidate(changed,path,question)
            record.update(proposed)
            result=verify_candidate(before,changed,path,proposed['corrected'],['tqdm/tests/tests_contrib.py'],
                                    approved=True,timeout=120,assets=fixtures)
            record['verification']=result
            report['verified']=result['verified']
            if not result['verified']:
                question+='\nPrevious candidate failed. Correct the original file using these actual outcomes: '+json.dumps(result['runs']['corrected']['tests'])[:6000]
        except (ValueError,RuntimeError,OSError) as error:
            record['error']=type(error).__name__+': '+str(error)
            if getattr(error,'generation',None) is not None:
                record['generation']=error.generation
            record['proposal']=getattr(error,'proposal',None)
            report['verified']=False
            question+='\nThe previous response was rejected: '+str(error)+'. Use exact unique old/new spans from the original file.'
        report['attempts'].append(record)
        Path('docs/benchmarks/llm-patch-verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
        print('attempt',attempt+1,'verified',report['verified'],record.get('error',''),flush=True)
        if report['verified']:
            break
    if not report['verified']:
        raise RuntimeError('The measured model did not produce a verified patch within the attempt budget.')


if __name__=='__main__':
    validate()
