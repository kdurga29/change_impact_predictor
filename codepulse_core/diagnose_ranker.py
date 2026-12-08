"""Explain the bundled ranker's measured deficit without tuning on held-out labels."""
import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path
import numpy as np
from sklearn.metrics import average_precision_score
from sklearn.model_selection import GroupShuffleSplit
from codepulse_core.model import FEATURES, load_csv, train


def diagnose(rows):
    model, original = train(rows)
    X = np.array([[float(row[k]) for k in FEATURES] for row in rows])
    y = np.array([int(row['failed']) for row in rows])
    groups = np.array([row['change_id'] for row in rows])
    training, heldout = next(GroupShuffleSplit(n_splits=1, test_size=.3, random_state=42).split(X, y, groups))
    predictions = model.predict_proba(X[heldout])[:, 1]
    static = np.where(X[heldout,0] >= 99, 0, 1/(1+X[heldout,0]))
    collisions = defaultdict(list)
    for i, row in enumerate(rows):
        collisions[tuple(X[i])].append({'change_id': row['change_id'], 'failed': int(y[i]),
                                       'partition': 'training' if i in training else 'heldout'})
    contradictory = [{'features': dict(zip(FEATURES, key)), 'observations': values}
                     for key, values in sorted(collisions.items()) if len({v['failed'] for v in values}) > 1]
    changes = []
    for change in sorted(set(groups[heldout])):
        indices = np.flatnonzero(groups[heldout] == change)
        actual = y[heldout][indices]
        changes.append({'change_id': str(change), 'tests': len(indices), 'failures': int(actual.sum()),
                        'learned_average_precision': float(average_precision_score(actual, predictions[indices])) if actual.any() else None,
                        'static_average_precision': float(average_precision_score(actual, static[indices])) if actual.any() else None})
    inversions = []
    for positive in np.flatnonzero(y[heldout] == 1):
        for negative in np.flatnonzero(y[heldout] == 0):
            if predictions[negative] > predictions[positive]:
                inversions.append({'failing_observation': int(heldout[positive]), 'passing_observation': int(heldout[negative]),
                                   'same_change': bool(groups[heldout[positive]] == groups[heldout[negative]]),
                                   'failing_score': float(predictions[positive]), 'passing_score': float(predictions[negative])})
    macro = lambda name: float(np.mean([c[name] for c in changes if c[name] is not None]))
    return {'scope': 'Post-hoc diagnosis of the existing controlled mutation fixture only; no new accuracy estimate.',
            'original_metrics': original, 'training_rows': len(training), 'heldout_rows': len(heldout),
            'training_positives': int(y[training].sum()), 'heldout_positives': int(y[heldout].sum()),
            'unique_feature_values': {name: int(len(set(X[:,i]))) for i, name in enumerate(FEATURES)},
            'contradictory_feature_groups': contradictory, 'heldout_changes': changes,
            'mean_positive_change_ap': {'learned': macro('learned_average_precision'), 'static': macro('static_average_precision')},
            'pooled_ranking_inversions': inversions,
            'production_ranker': 'static distance baseline',
            'interpretation': [
                'Identical structural features with opposite observed outcomes establish information loss; no structural classifier can separate those observations.',
                'Pooled average precision also compares scores between unrelated changes. Per-change test ranking is a separate evaluation and is reported explicitly.',
                'The training set is small and contains only one arithmetic fixture; feature correlations cannot establish generalization to other repositories.',
                'No hyperparameter or model was selected using these held-out labels. This analysis diagnoses the existing model; it does not promote a replacement.']}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--dataset', type=Path, default=Path('demo/mutation_results.csv'))
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    raw = args.dataset.read_bytes()
    report = diagnose(load_csv(raw.decode('utf-8-sig')))
    report['dataset_sha256'] = hashlib.sha256(raw).hexdigest()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding='utf-8')
