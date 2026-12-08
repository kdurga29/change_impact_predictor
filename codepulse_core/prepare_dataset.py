"""Convert recorded paired executions into function graphs and supervised ranking rows.

Input is JSON with provenance and samples. This tool never runs imported code.
Only tests passing at baseline are eligible regression labels.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import numpy as np
from codepulse.validation import validate
from codepulse_core.engine import analyze, index
from codepulse_core.model import FEATURES


def prepare(document, output):
    if not document.get('provenance'):
        raise ValueError('Provide dataset provenance, including runner and source revisions.')
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    rows, manifest = [], []
    excluded_deleted_tests = 0
    excluded_changed_tests = 0
    identities = set()
    for sample in document['samples']:
        identity = (sample['repository'], sample['change_id'])
        if identity in identities:
            raise ValueError('Duplicate change identity.')
        identities.add(identity)
        validate(sample['before']); validate(sample['after'])
        result = analyze(sample['after'], before=sample['before'])
        symbols, graph, _, _ = index(sample['after'])
        old_symbols, old_graph, _, _ = index(sample['before'])
        ids = sorted(symbols)
        positions = {name: i for i, name in enumerate(ids)}
        # Match the static baseline's conservative before/after edge union,
        # restricted to nodes represented in this graph.
        graph = {name: (graph[name] | old_graph.get(name, set())) & positions.keys() for name in ids}
        affected = {n['id']: n for n in result['affected']}
        dependents = {n: sum(n in targets for targets in graph.values()) for n in ids}
        x = np.array([affected[n]['features'] if n in affected else [99, dependents[n], symbols[n]['complexity'], 0, 0] for n in ids], dtype='float32')
        edges = np.array([[positions[a], positions[b]] for a in ids for b in sorted(graph[a])], dtype='int64').reshape(-1, 2).T
        y, mask = np.zeros(len(ids), dtype='float32'), np.zeros(len(ids), dtype='bool')
        for test in result['tests']:
            actual = sample['outcomes'].get(test['id'])
            if not actual or actual['baseline'] != 'passed' or actual['changed'] not in {'passed', 'failed'}:
                continue
            if test['id'] not in positions:
                excluded_deleted_tests += 1
                continue
            previous = old_symbols.get(test['id'])
            if not previous or previous['body'] != symbols[test['id']]['body']:
                excluded_changed_tests += 1
                continue
            duration = float(actual.get('duration_seconds', 0))
            if not np.isfinite(duration) or duration < 0:
                raise ValueError('Require finite nonnegative observed durations.')
            failed = int(actual['changed'] == 'failed')
            rows.append(dict(zip(FEATURES, test['features'])) | {
                'repository': sample['repository'], 'timestamp': sample['timestamp'], 'change_id': sample['change_id'],
                'test_id': test['id'], 'failed': failed, 'duration_seconds': duration})
            if test['id'] in positions:
                y[positions[test['id']]], mask[positions[test['id']]] = failed, True
        key = hashlib.sha256(json.dumps(sample, sort_keys=True).encode()).hexdigest()
        np.savez_compressed(output / (key + '.npz'), x=x, edges=edges, y=y, mask=mask)
        manifest.append({'file': key + '.npz', 'repository': sample['repository'], 'timestamp': sample['timestamp'],
                         'change_id': sample['change_id'], 'node_ids': ids})
    if not rows:
        raise ValueError('No observed baseline-passing test outcomes.')
    with (output / 'observations.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
    (output / 'manifest.json').write_text(json.dumps({'provenance': document['provenance'], 'graphs': manifest,
        'excluded_deleted_tests': excluded_deleted_tests,
        'excluded_changed_tests': excluded_changed_tests,
        'feature_schema': 'structural-v2-line-churn',
        'graph_policy': 'Before/after edge union restricted to changed-revision nodes; unchanged baseline-passing tests only.',
        'observation_trust': 'Supplied observations; preparation does not execute tests or independently certify outcomes.',
        'sample_digest': hashlib.sha256(json.dumps(document, sort_keys=True).encode()).hexdigest()}, indent=2), encoding='utf-8')
    return {'graphs': len(manifest), 'observed_tests': len(rows)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('recorded_outcomes', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    print(json.dumps(prepare(json.loads(args.recorded_outcomes.read_text(encoding='utf-8')), args.output)))
