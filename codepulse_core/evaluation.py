"""Reproducible ranker evaluation on observed regression CSVs, never invented outcomes."""
import argparse
import csv
import hashlib
import json
import time
import tracemalloc
from datetime import datetime
from pathlib import Path
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, precision_recall_fscore_support, brier_score_loss
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from codepulse_core.model import FEATURES


def split_rows(rows, mode='repository', seed=42):
    if mode == 'repository':
        groups = sorted({r['repository'] for r in rows})
        if len(groups) < 3:
            raise ValueError('Repository-separated evaluation requires at least three repositories.')
        np.random.default_rng(seed).shuffle(groups)
    elif mode == 'chronological':
        times = {}
        for row in rows:
            key = (row['repository'], row['change_id'])
            timestamp = datetime.fromisoformat(row['timestamp'].replace('Z', '+00:00')).timestamp()
            times[key] = min(times.get(key, timestamp), timestamp)
        groups = sorted(times, key=lambda g: (times[g], g))
        if len(groups) < 5:
            raise ValueError('Chronological evaluation requires at least five changes.')
    else:
        raise ValueError('Unknown split.')
    n = max(1, int(len(groups) * .2))
    partitions = [set(groups[:-2*n]), set(groups[-2*n:-n]), set(groups[-n:])]
    get_key = (lambda r: r['repository']) if mode == 'repository' else (lambda r: (r['repository'], r['change_id']))
    splits = [np.array([i for i, row in enumerate(rows) if get_key(row) in partition]) for partition in partitions]
    if mode == 'chronological':
        boundaries = [(min(datetime.fromisoformat(rows[i]['timestamp'].replace('Z', '+00:00')).timestamp() for i in part),
                       max(datetime.fromisoformat(rows[i]['timestamp'].replace('Z', '+00:00')).timestamp() for i in part)) for part in splits]
        if any(boundaries[i][1] >= boundaries[i+1][0] for i in range(2)):
            raise ValueError('Chronological split overlaps timestamps across changes; choose non-overlapping data.')
    return splits


def metrics(rows, y, scores, threshold=.5):
    precision, recall, f1, _ = precision_recall_fscore_support(y, scores >= threshold, average='binary', zero_division=0)
    selected = failures = found = total_duration = selected_duration = 0
    change_ap = []
    groups = sorted({(r['repository'], r['change_id']) for r in rows})
    for group in groups:
        ix = [i for i, r in enumerate(rows) if (r['repository'], r['change_id']) == group]
        order = sorted(ix, key=lambda i: (-float(scores[i]), rows[i]['test_id']))
        chosen = order[:max(1, (len(ix)+1)//2)]
        selected += len(chosen)
        failures += int(y[ix].sum())
        found += int(y[chosen].sum())
        if y[ix].sum():
            change_ap.append(float(average_precision_score(y[ix], scores[ix])))
        total_duration += sum(float(rows[i].get('duration_seconds', 0)) for i in ix)
        selected_duration += sum(float(rows[i].get('duration_seconds', 0)) for i in chosen)
    return {'precision': float(precision), 'recall': float(recall), 'f1': float(f1),
            'average_precision': float(average_precision_score(y, scores)),
            'mean_failing_change_average_precision': float(np.mean(change_ap)) if change_ap else None,
            'false_negatives': int(((scores < threshold) & (y == 1)).sum()),
            'brier_score': float(brier_score_loss(y, scores)), 'decision_threshold': float(threshold),
            'half_budget_failure_recall': found/failures if failures else None,
            'half_budget_selected': selected, 'tests_total': len(rows),
            'observed_duration_savings': 1-selected_duration/total_duration if total_duration else None}


def evaluate(rows, mode='repository', xgboost=False, *, split_seed=42, training_seed=42):
    required = set(FEATURES + ['repository', 'timestamp', 'change_id', 'test_id', 'failed'])
    if not rows or any(not required <= r.keys() for r in rows):
        raise ValueError('Dataset requires ' + ', '.join(sorted(required)))
    identities = [(r['repository'], r['change_id'], r['test_id']) for r in rows]
    if len(set(identities)) != len(rows):
        raise ValueError('Duplicate observed test identity.')
    X = np.array([[float(r[k]) for k in FEATURES] for r in rows])
    raw_y = np.array([float(r['failed']) for r in rows])
    if not np.isfinite(X).all() or (X < 0).any() or not set(raw_y) <= {0, 1}:
        raise ValueError('Require nonnegative finite features and binary outcomes.')
    y = raw_y.astype(int)
    durations = np.array([float(r.get('duration_seconds', 0)) for r in rows])
    if not np.isfinite(durations).all() or (durations < 0).any():
        raise ValueError('Require finite nonnegative durations.')
    tr, va, te = split_rows(rows, mode, seed=split_seed)
    if any(set(y[part]) != {0, 1} for part in (tr, va, te)):
        raise ValueError('Each partition requires positive and negative outcomes.')
    started = time.perf_counter()
    tracemalloc.start()
    models = {'logistic': make_pipeline(StandardScaler(), LogisticRegression(random_state=training_seed)),
              'gradient_boosting': HistGradientBoostingClassifier(max_iter=80, max_leaf_nodes=12, min_samples_leaf=5, random_state=training_seed)}
    if xgboost:
        from xgboost import XGBClassifier
        models['xgboost'] = XGBClassifier(n_estimators=80, max_depth=3, random_state=training_seed, n_jobs=1)
    report = {}
    heldout = [rows[i] for i in te]
    baseline = lambda ix: np.where(X[ix, 0] >= 99, 0, 1/(1 + X[ix, 0]))
    report['static_distance'] = metrics(heldout, y[te], baseline(te))
    for name, estimator in models.items():
        estimator.fit(X[tr], y[tr])
        val = estimator.predict_proba(X[va])[:, 1]
        thresholds = np.linspace(.05, .95, 19)
        # Choose classification threshold using validation data only.
        threshold = max(thresholds, key=lambda t: metrics([rows[i] for i in va], y[va], val, t)['f1'])
        report[name] = metrics(heldout, y[te], estimator.predict_proba(X[te])[:, 1], threshold)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return {'seed': training_seed, 'split_seed': split_seed, 'split': mode, 'rows': len(rows), 'repositories': len({r['repository'] for r in rows}),
            'partition_rows': {'train': len(tr), 'validation': len(va), 'test': len(te)},
            'partitions': {name: sorted({r['repository'] + ':' + r['change_id'] for i, r in enumerate(rows) if i in part})
                           for name, part in zip(('train','validation','test'), (tr,va,te))},
            'models': report, 'elapsed_seconds': time.perf_counter() - started,
            'python_peak_bytes': peak, 'limitations': ['Python allocation peak excludes native ML allocations.',
                'Scores are not calibrated probabilities; Brier score is diagnostic only.',
                'Test execution savings use supplied measured durations; shared setup cost is not modeled.']}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('dataset', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--split', choices=['repository','chronological'], default='repository')
    parser.add_argument('--xgboost', action='store_true')
    args = parser.parse_args()
    raw = args.dataset.read_bytes()
    rows = list(csv.DictReader(raw.decode('utf-8-sig').splitlines()))
    report = evaluate(rows, args.split, args.xgboost)
    report['dataset_sha256'] = hashlib.sha256(raw).hexdigest()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
