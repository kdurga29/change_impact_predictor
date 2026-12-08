"""Measure real local embeddings against a small, disclosed source-navigation probe set.

This is a diagnostic, not a held-out code-search benchmark or model-quality claim.
Downloaded source is parsed as text and is never imported.
"""
import argparse
import hashlib
import json
import os
import time
from pathlib import Path

from codepulse.integrations import github_archive
from codepulse.validation import unpack
from codepulse.retrieval import search, encoder


PROBES = [
    ('send an HTTP GET request', 'requests.api.get'),
    ('send an HTTP POST request', 'requests.api.post'),
    ('HTTP basic authentication header', 'requests.auth._basic_auth_str'),
    ('extract cookies from an HTTP response', 'requests.cookies.extract_cookies_to_jar'),
    ('convert cookie jar into a dictionary', 'requests.utils.dict_from_cookiejar'),
    ('guess JSON encoding from byte content', 'requests.utils.guess_json_utf'),
    ('remove authentication credentials from URL', 'requests.utils.urldefragauth'),
    ('check whether URI has an allowed scheme', 'requests.utils.prepend_scheme_if_needed'),
]


def validate(model, output):
    started = time.perf_counter()
    raw = github_archive('https://github.com/psf/requests', 'v2.32.3')
    files = {p: s for p, s in unpack(raw).items()
             if p in {'src/requests/api.py', 'src/requests/auth.py', 'src/requests/cookies.py', 'src/requests/utils.py'}}
    if len(files) != 4:
        raise ValueError('Unexpected source archive layout.')
    os.environ['CODEPULSE_EMBEDDING_BACKEND'] = 'transformers'
    os.environ['CODEPULSE_VECTOR_PATH'] = str(Path('.codepulse/semantic-validation.db').resolve())
    measurements = {}
    for mode in ('keyword', 'hybrid'):
        os.environ.pop('CODEPULSE_EMBEDDING_MODEL', None)
        if mode == 'hybrid':
            os.environ['CODEPULSE_EMBEDDING_MODEL'] = str(model.resolve())
        results = []
        for question, relevant in PROBES:
            tick = time.perf_counter()
            evidence, info = search(files, question, k=5)
            if mode == 'hybrid' and not info['semantic_available']:
                raise RuntimeError('Real semantic runtime unavailable.')
            order = [item['symbol'] for item in evidence]
            rank = order.index(relevant)+1 if relevant in order else None
            results.append({'question': question, 'relevant_symbol': relevant, 'rank_at_5': rank,
                            'returned_symbols': order, 'seconds': time.perf_counter()-tick})
        measurements[mode] = {'recall_at_5': sum(r['rank_at_5'] is not None for r in results)/len(results),
                              'mrr_at_5': sum(1/r['rank_at_5'] if r['rank_at_5'] else 0 for r in results)/len(results),
                              'queries': results}
    report = {'model': 'microsoft/codebert-base', 'revision': '3b0952feddeffad0063f274080e3c23d75e7eb39',
              'artifact_fingerprint': encoder(str(model.resolve())).fingerprint,
              'source_archive_sha256': hashlib.sha256(raw).hexdigest(), 'source_files': sorted(files),
              'vector_index': 'FAISS IndexFlatIP, normalized mean-pooled embeddings; SQLite persistence',
              'measurements': measurements, 'elapsed_seconds': time.perf_counter()-started,
              'limitation': 'Eight manually authored source-navigation probes; not held out, not a code-search generalization estimate. No parameters tuned on these probes.'}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps({k: {m:v for m,v in data.items() if m!='queries'} for k,data in measurements.items()}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('model', type=Path)
    parser.add_argument('--output', type=Path, default=Path('docs/benchmarks/semantic-runtime.json'))
    args = parser.parse_args()
    validate(args.model, args.output)
