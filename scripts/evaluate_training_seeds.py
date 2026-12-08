"""Measure initialization sensitivity on all predeclared repository assignments."""
import argparse
import csv
import hashlib
import json
import statistics
import time
from pathlib import Path
from scripts.evaluate_repository_rotations import partition_plan
from codepulse_core.compare_models import compare


def evaluate(directory,output,epochs=80):
    started=time.monotonic()
    raw=(directory/'observations.csv').read_bytes()
    rows=list(csv.DictReader(raw.decode('utf-8-sig').splitlines()))
    plan=partition_plan(rows)
    seeds=[42,43,44]
    print(json.dumps({'predeclared_training_seeds':seeds,'repository_assignments':plan}),flush=True)
    runs=[]
    for seed in seeds:
        for assignment in plan:
            result=compare(directory,output/f"seed-{seed}-split-{assignment['split_seed']}",epochs=epochs,
                           split_seed=assignment['split_seed'],training_seed=seed)
            scores={name:item['average_precision'] for name,item in result['conventional']['models'].items()}
            scores.update({name:item['metrics']['average_precision'] for name,item in result['gnn'].items()})
            runs.append({'training_seed':seed,'assignment':assignment,'average_precision':scores,'comparison':result})
            print(json.dumps({'training_seed':seed,'assignment':assignment,'average_precision':scores}),flush=True)
    summary={name:{'mean_ap_over_assignments_and_seeds':statistics.mean(run['average_precision'][name] for run in runs),
                   'minimum_ap':min(run['average_precision'][name] for run in runs),
                   'maximum_ap':max(run['average_precision'][name] for run in runs),
                   'macro_ap_by_training_seed':{str(seed):statistics.mean(run['average_precision'][name] for run in runs if run['training_seed']==seed) for seed in seeds}}
             for name in runs[0]['average_precision']}
    report={'dataset_sha256':hashlib.sha256(raw).hexdigest(),'unique_observations':len(rows),
            'unique_positives':sum(int(row['failed']) for row in rows),'training_seeds':seeds,'epochs':epochs,
            'protocol':'All six repository assignments, all three predeclared training seeds; validation-only checkpoint/threshold selection.',
            'runs':runs,'summary':summary,'elapsed_seconds':time.monotonic()-started,'production_enabled':False,
            'limitations':['These runs reuse the same observations and three projects; they are correlated, not 18 independent datasets.',
                           'Ranges describe partition/initialization sensitivity, not statistical confidence intervals.',
                           'No best seed, architecture or threshold was selected using test results; no production promotion.']}
    output.mkdir(parents=True,exist_ok=True)
    (output/'training-seeds.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('directory',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--epochs',type=int,default=80)
    args=parser.parse_args()
    evaluate(args.directory,args.output,args.epochs)
