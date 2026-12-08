"""Verify the published tqdm forwarding fix in Docker, separately from model output."""
import ast
import json
import os
from pathlib import Path

from codepulse.local_runtime import services
from codepulse.verification import verify_candidate
from scripts.diagnose_tqdm_repair import signature_and_return
from scripts.record_bugsinpy import assets, testing_path


def main():
    dataset = Path('datasets/bugsinpy')
    item = json.loads((dataset/'tqdm-1.json').read_text(encoding='utf-8'))
    path = 'tqdm/contrib/__init__.py'
    before = item['sources']['fixed']
    changed = {p: s for p, s in item['sources']['buggy'].items() if not testing_path(p)}
    changed.update({p: s for p, s in before.items() if testing_path(p)})
    original = changed[path]
    old = signature_and_return(original)
    fixed = signature_and_return(before[path])
    assert old['signature_ast'] == fixed['signature_ast']
    assert original.count(old['return_source']) == 1
    corrected = original.replace(old['return_source'], fixed['return_source'], 1)
    ast.parse(corrected)
    with services():
        os.environ['CODEPULSE_RUNNER_IMAGE'] = 'sha256:336d774f071f66cd9c5456c896b5e0d80b8f8f09504af458e9986f8a554fe07d'
        result = verify_candidate(before, changed, path, corrected, ['tqdm/tests/tests_contrib.py'],
                                  approved=True, timeout=120, assets=assets(dataset/item['archive_paths']['fixed']))
    report = {'scope': 'Published reference return-statement fix; not model-generated repair or autonomous reasoning.',
              'buggy': old, 'reference': fixed, 'signature_preserved': True, 'verification': result}
    Path('docs/benchmarks/recovered-tqdm-reference.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps({'verified': result['verified'], 'regressions': result['regressions'], 'scope': report['scope']}))
    raise SystemExit(0 if result['verified'] else 1)


if __name__ == '__main__':
    main()
