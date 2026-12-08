"""Record genuine BugsInPy paired outcomes, exclusively through the attested runner."""
import argparse
import hashlib
import json
import stat
import subprocess
import urllib.request
import zipfile
from collections import defaultdict
from pathlib import Path
from codepulse.sandbox import run, require_validation
from codepulse.validation import safe_path, SKIP
from codepulse_core.engine import index
from codepulse_core.prepare_dataset import prepare


def testing_path(path):
    parts=Path(path).parts
    return 'tests' in parts or Path(path).name.startswith(('test_','conftest.'))


def assets(path):
    result={}
    with zipfile.ZipFile(path) as archive:
        for entry in archive.infolist():
            parts=entry.filename.split('/')[1:]
            if not parts or entry.is_dir() or SKIP.intersection(parts):
                continue
            name='/'.join(parts)
            safe_path(name)
            if name.endswith(('.py','.js','.jsx','.ts','.tsx')):
                continue
            if stat.S_ISLNK(entry.external_attr>>16) or entry.flag_bits&1 or entry.file_size>500000:
                continue
            result[name]=archive.read(entry)
    return result


def grouped(result):
    groups=defaultdict(list)
    for test in result['tests']:
        key=(test.get('class') or '')+'.'+test['name'].split('[')[0]
        groups[key].append(test)
    return groups


def record(directory, prepared, bugs):
    attestation=require_validation()
    samples, reports=[], []
    for project in ('PySnooper','tqdm','cookiecutter'):
        for bug in bugs:
            item=json.loads((directory/f'{project}-{bug}.json').read_text(encoding='utf-8'))
            before=item['sources']['fixed']
            after=dict(item['sources']['buggy'])
            # Standard paired replay: run the fixed revision's unchanged tests
            # against both source revisions. Test code is never changed by a model.
            after={p:s for p,s in after.items() if not testing_path(p)}
            after.update({p:s for p,s in before.items() if testing_path(p)})
            fixed_assets=assets(directory/item['archive_paths']['fixed'])
            changed_assets=assets(directory/item['archive_paths']['buggy'])
            changed_assets.update({p:v for p,v in fixed_assets.items() if testing_path(p)})
            selected=[p.strip() for p in item['bug_info']['test_file'].split(';') if p.strip()]
            if project=='PySnooper' and 'tests/test_pysnooper.py' in before:
                selected.append('tests/test_pysnooper.py')
            selected=sorted(set(selected))
            report={'repository':item['repository'],'bug':bug,'selected_test_files':selected,
                    'source_revisions':item['bug_info'],'archive_sha256':item['archive_sha256']}
            try:
                baseline=run(before,selected,120,assets=fixed_assets)
                changed=run(after,selected,120,assets=changed_assets)
                report.update(baseline=baseline,changed=changed)
                if baseline['exit_code'] not in (0,1) or changed['exit_code'] not in (0,1):
                    raise RuntimeError('Collection/infrastructure exit code; not eligible regression observations.')
                base_groups, changed_groups=grouped(baseline), grouped(changed)
                symbols,_,_,_=index(after)
                outcomes={}
                exclusions=defaultdict(int)
                for test_id, actual in base_groups.items():
                    altered=changed_groups.get(test_id,[])
                    if test_id not in symbols:
                        exclusions['not_statically_mapped']+=1; continue
                    if any(t['state']!='passed' for t in actual):
                        exclusions['baseline_not_passing']+=1; continue
                    identities=lambda ts:{(t.get('class'),t['name']) for t in ts}
                    if identities(actual)!=identities(altered) or any(t['state']=='skipped' for t in altered):
                        exclusions['changed_inventory_or_skipped']+=1; continue
                    outcomes[test_id]={'baseline':'passed','changed':'failed' if any(t['state']=='failed' for t in altered) else 'passed',
                                       'duration_seconds':sum(t['duration_seconds'] for t in altered)}
                commit=item['bug_info']['buggy_commit_id']
                url=f'https://api.github.com/repos/{item["repository"]}/commits/{commit}'
                request=urllib.request.Request(url,headers={'User-Agent':'CodePulse-validation'})
                with urllib.request.urlopen(request,timeout=30) as response:
                    timestamp=json.load(response)['commit']['committer']['date']
                sample={'repository':item['repository'],'change_id':item['bug_info']['fixed_commit_id']+'..'+commit,'timestamp':timestamp,
                        'before':before,'after':after,'outcomes':outcomes}
                report.update(baseline=baseline,changed=changed,eligible_function_labels=len(outcomes),
                              positive_function_labels=sum(o['changed']=='failed' for o in outcomes.values()), exclusions=dict(exclusions))
                if outcomes:
                    samples.append(sample)
                print(project,bug,len(outcomes),'labels',report['positive_function_labels'],'regressions',flush=True)
            except (OSError,RuntimeError,ValueError,TimeoutError,subprocess.SubprocessError) as error:
                report['infrastructure_error']=type(error).__name__+': '+str(error)
                print(project,bug,report['infrastructure_error'],flush=True)
            reports.append(report)
            (directory/'execution-checkpoint.json').write_text(json.dumps(reports,indent=2),encoding='utf-8')
    Path('docs/benchmarks/bugsinpy-executions.json').write_text(json.dumps(reports,indent=2),encoding='utf-8')
    document={'provenance':{'dataset':'BugsInPy','revision':'11c5f1eea954a42132cfd06bf257766a7963e0fd',
                            'runner_attestation':attestation,'label_policy':'Actual paired container executions; unchanged fixed tests. Baseline failures/skips and mismatched inventories excluded. Parametrized cases aggregate to function labels.'},
              'samples':samples}
    raw=json.dumps(document,indent=2).encode()
    (directory/'recorded-outcomes.json').write_bytes(raw)
    print(json.dumps({'recorded_sha256':hashlib.sha256(raw).hexdigest(),**prepare(document,prepared)}),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--bugs',nargs='+',type=int,choices=[1,2,3],default=[1,2,3])
    args=parser.parse_args()
    record(Path('datasets/bugsinpy'),Path('datasets/prepared'),args.bugs)
