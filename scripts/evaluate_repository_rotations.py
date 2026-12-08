"""Measure all six train/validation/test assignments of the three observed repos.

Reuses genuine recorded outcomes; never executes imported source or makes labels.
Training randomness stays fixed; only the independently chosen partitions change.
"""
import argparse
import csv
import hashlib
import itertools
import json
import statistics
import time
from pathlib import Path
from codepulse_core.compare_models import compare
from codepulse_core.evaluation import split_rows


def partition_plan(rows):
    repositories=sorted({row['repository'] for row in rows})
    if len(repositories)!=3:
        raise ValueError('This exhaustive protocol requires exactly three repositories.')
    expected=set(itertools.permutations(repositories))
    plan={}
    for seed in range(1000):
        parts=split_rows(rows,seed=seed)
        assignment=tuple(next(iter({rows[i]['repository'] for i in part})) for part in parts)
        plan.setdefault(assignment,seed)
        if set(plan)==expected:
            return [{'split_seed':seed,**dict(zip(('train','validation','test'),assignment))}
                    for assignment,seed in sorted(plan.items())]
    raise RuntimeError('Could not enumerate every partition.')


def evaluate(directory,output,epochs=80):
    started=time.monotonic()
    raw=(directory/'observations.csv').read_bytes()
    rows=list(csv.DictReader(raw.decode('utf-8-sig').splitlines()))
    graph_count=len(json.loads((directory/'manifest.json').read_text(encoding='utf-8'))['graphs'])
    plan=partition_plan(rows)
    print('Predeclared partition plan:',json.dumps(plan),flush=True)
    runs=[]
    for item in plan:
        measured=compare(directory,output/f"split-{item['split_seed']}",epochs=epochs,split_seed=item['split_seed'])
        conventional=measured['conventional']
        scores={name:metrics['average_precision'] for name,metrics in conventional['models'].items()}
        scores.update({name:result['metrics']['average_precision'] for name,result in measured['gnn'].items()})
        runs.append({'assignment':item,'average_precision':scores,'comparison':measured})
        print(json.dumps({'assignment':item,'average_precision':scores}),flush=True)
    summary={name:{'macro_average_precision':statistics.mean(run['average_precision'][name] for run in runs),
                   'minimum':min(run['average_precision'][name] for run in runs),
                   'maximum':max(run['average_precision'][name] for run in runs)} for name in runs[0]['average_precision']}
    report={'dataset_sha256':hashlib.sha256(raw).hexdigest(),'graphs':graph_count,'unique_observations':len(rows),
            'unique_positive_observations':sum(int(row['failed']) for row in rows),'epochs':epochs,'training_seed':42,
            'protocol':'All six train/validation/test repository assignments chosen before evaluation; validation-only checkpoint/threshold selection.',
            'runs':runs,'summary':summary,'elapsed_seconds':time.monotonic()-started,'production_enabled':False,
            'limitations':[f'Same {len(rows)} observations reused across assignments; these are not six independent datasets.',
                           f'Only three projects/{graph_count} usable paired graphs. Repeated test revisions and tiny training/validation subsets limit generalization.',
                           'No architecture selection, production promotion or statistical superiority claim.']}
    output.mkdir(parents=True,exist_ok=True)
    (output/'rotations.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('directory',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--epochs',type=int,default=80)
    args=parser.parse_args()
    evaluate(args.directory,args.output,args.epochs)
