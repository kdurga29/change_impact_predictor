"""Measure static analysis of a real public revision; never execute repository code."""
import argparse
import hashlib
import json
import time
import tracemalloc
from pathlib import Path
from codepulse.integrations import fetch, github_archive
from codepulse.validation import unpack
from codepulse_core.engine import index_report, analyze


def benchmark(url, ref, archive=None):
    raw = Path(archive).read_bytes() if archive is not None else github_archive(url, ref)
    files = unpack(raw)
    tracemalloc.start()
    started = time.perf_counter()
    symbols, graph, warnings, unresolved, resolution = index_report(files)
    candidates = sorted(symbols, key=lambda n: (-sum(n in edges for edges in graph.values()), n))
    if not candidates:
        raise ValueError('No functions found.')
    selected = candidates[0]
    result = analyze(files, changed=selected)
    elapsed = time.perf_counter() - started
    _, peak = tracemalloc.get_traced_memory(); tracemalloc.stop()
    return {'repository': url, 'revision': ref, 'archive_sha256': hashlib.sha256(raw).hexdigest(),
            'scope': 'Actual static-analysis measurement; no regression ground truth or test execution',
            'source_files': len(files), 'source_bytes': sum(len(v.encode()) for v in files.values()),
            'functions': len(symbols), 'resolved_edges': sum(map(len,graph.values())), 'unresolved_calls': unresolved,
            'selected_function': selected, 'affected_functions': len(result['affected']), 'discovered_tests': len(result['tests']),
            'linked_tests': sum(t['distance'] is not None for t in result['tests']),
            'elapsed_seconds': elapsed, 'python_peak_bytes': peak, 'warnings': warnings,
            'resolution_summary': {k:v for k,v in resolution.items() if k not in {'resolved_details','unresolved_details'}},
            'unresolved_details': resolution['unresolved_details'],
            'accuracy_metrics': None, 'limitation': 'No observed regressions; precision, recall, F1 and savings cannot be inferred. Python allocation peak excludes native allocations.'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('url'); parser.add_argument('revision'); parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--archive', type=Path, help='Use an existing approved archive instead of downloading source.')
    parser.add_argument('--baseline', type=Path, help='Compare only when source archive SHA-256 exactly matches.')
    args = parser.parse_args()
    report = benchmark(args.url, args.revision, args.archive)
    if args.baseline:
        baseline = json.loads(args.baseline.read_text(encoding='utf-8-sig'))
        if baseline['archive_sha256'] != report['archive_sha256']:
            raise ValueError('Refusing to compare benchmarks from different source archives.')
        report['baseline_comparison'] = {'original_unresolved': baseline['unresolved_calls'],
            'current_unresolved': report['unresolved_calls'], 'original_edges': baseline['resolved_edges'],
            'current_edges': report['resolved_edges']}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2))
