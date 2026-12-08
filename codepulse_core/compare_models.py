"""Compare all model families on identical observed tests and repository partitions.

Requires prepare_dataset output containing genuinely recorded test outcomes.
Does not execute source, generate labels, select a winning architecture, or promote models.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from codepulse_core.evaluation import evaluate, split_rows


def compare(directory, output, epochs=80, include_xgboost=True, *, split_seed=42, training_seed=42):
    from codepulse_core.gnn import train
    raw = (directory/'observations.csv').read_bytes()
    rows = list(csv.DictReader(raw.decode('utf-8-sig').splitlines()))
    conventional = evaluate(rows, xgboost=include_xgboost, split_seed=split_seed, training_seed=training_seed)
    _, _, te = split_rows(rows, seed=split_seed)
    identities = {(rows[i]['repository'], rows[i]['change_id'], rows[i]['test_id']): int(rows[i]['failed']) for i in te}
    output.mkdir(parents=True, exist_ok=True)
    graphs = {}
    for architecture in ('sage', 'gat', 'gcn'):
        result = train(directory, output/architecture, architecture=architecture, epochs=epochs, split_seed=split_seed, training_seed=training_seed)
        if result['partitions'] != conventional['partitions']:
            raise ValueError('GNN and conventional partitions differ.')
        observed = {(r['repository'], r['change_id'], r['test_id']): r['failed'] for r in result['predictions']}
        if observed != identities or len(result['predictions']) != len(identities):
            raise ValueError('GNN and conventional held-out test identities/labels differ.')
        graphs[architecture] = result
    report = {'dataset_sha256': hashlib.sha256(raw).hexdigest(), 'conventional': conventional, 'gnn': graphs,
              'comparison_verified': 'Identical held-out test identities, labels and repository partitions.',
              'production_enabled': False,
              'limitation': 'Dataset provenance and observed outcomes remain essential. Architecture results are all reported without held-out selection or promotion.'}
    (output/'comparison.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('directory', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--epochs', type=int, default=80)
    parser.add_argument('--without-xgboost', action='store_true')
    parser.add_argument('--split-seed',type=int,default=42)
    parser.add_argument('--training-seed',type=int,default=42)
    args = parser.parse_args()
    compare(args.directory, args.output, args.epochs, not args.without_xgboost, split_seed=args.split_seed, training_seed=args.training_seed)
