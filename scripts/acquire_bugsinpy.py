"""Acquire pinned public regression inputs as data, without executing repository code.

Triggering tests supplied by BugsInPy are dataset claims, not newly observed outcomes.
Non-Python fixtures/dependencies must be provisioned in a container before execution.
"""
import hashlib
import argparse
import io
import json
import re
import zipfile
from pathlib import Path
from codepulse.integrations import github_archive
from codepulse.validation import unpack

REVISION = '11c5f1eea954a42132cfd06bf257766a7963e0fd'
PROJECTS = {'PySnooper': 'cool-RR/PySnooper', 'tqdm': 'tqdm/tqdm', 'cookiecutter': 'cookiecutter/cookiecutter'}


def acquire(output, bugs=(1,)):
    output.mkdir(parents=True, exist_ok=True)
    metadata = (output/'metadata.zip').read_bytes() if (output/'metadata.zip').exists() else github_archive('https://github.com/soarsmu/BugsInPy', REVISION)
    if hashlib.sha256(metadata).hexdigest() != '88bc8fbaa2f347e318c5c585f89ec844ca27f7dd6761c3e66d63f4261a08fad1':
        raise ValueError('Unexpected pinned BugsInPy metadata archive.')
    (output/'metadata.zip').write_bytes(metadata)
    archive = zipfile.ZipFile(io.BytesIO(metadata))
    root = archive.namelist()[0].split('/')[0]
    samples = []
    total_bytes = len(metadata)
    for project, repository, bug in [(p,r,b) for p,r in PROJECTS.items() for b in bugs]:
        prefix = f'{root}/projects/{project}/bugs/{bug}/'
        info = archive.read(prefix+'bug.info').decode('utf-8')
        values = dict(re.findall(r'^(\w+)="([^"\n]*)"', info, re.M))
        sources, hashes, paths = {}, {}, {}
        for state in ('buggy', 'fixed'):
            commit = values[state+'_commit_id']
            if not re.fullmatch('[a-f0-9]{40}', commit):
                raise ValueError('Unexpected dataset revision.')
            path = output/(f'{project}-{state}.zip' if bug==1 else f'{project}-{bug}-{state}.zip')
            raw = path.read_bytes() if path.exists() else github_archive('https://github.com/'+repository, commit)
            total_bytes += len(raw)
            if total_bytes > 200*1024*1024:
                raise ValueError('Initial dataset download budget exceeded.')
            hashes[state] = hashlib.sha256(raw).hexdigest()
            path.write_bytes(raw)
            paths[state] = path.name
            sources[state] = unpack(raw)
        record = {'repository': repository, 'bug': bug, 'dataset_revision': REVISION,
                  'bug_info': values, 'published_test_command': archive.read(prefix+'run_test.sh').decode('utf-8'),
                  'archive_sha256': hashes, 'archive_paths': paths, 'sources': sources,
                  'execution_status': 'NOT EXECUTED; no observed passing/failing labels',
                  'scope': 'Python source snapshots only. ZIPs retain additional fixture assets for future isolated staging.'}
        (output/f'{project}-{bug}.json').write_text(json.dumps(record, indent=2), encoding='utf-8')
        samples.append({k: v for k, v in record.items() if k != 'sources'})
        print(project, bug, {k: len(v) for k,v in sources.items()}, flush=True)
    report = {'dataset': 'BugsInPy', 'revision': REVISION, 'metadata_sha256': hashlib.sha256(metadata).hexdigest(),
              'downloaded_bytes': total_bytes, 'samples': samples, 'observed_labels': 0}
    Path('docs/benchmarks/bugsinpy-inputs.json').write_text(json.dumps(report, indent=2), encoding='utf-8')


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--bugs',nargs='+',type=int,choices=[1,2,3],default=[1])
    args=parser.parse_args()
    acquire(Path('datasets/bugsinpy'),args.bugs)
