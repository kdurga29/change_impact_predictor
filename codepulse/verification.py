"""Differential patch verification. All execution delegates to the guarded Docker runner."""
from codepulse.validation import validate
from pathlib import PurePosixPath


def compare_runs(baseline, changed, corrected):
    def observations(run):
        values = {(test.get('class'), test['name']): test['state'] for test in run['tests']}
        if len(values) != len(run['tests']):
            raise ValueError('Duplicate test identities make verification ambiguous.')
        return values
    before, after, fixed = map(observations, (baseline, changed, corrected))
    same_tests = bool(before) and before.keys() == after.keys() == fixed.keys()
    regressions = [key for key in before if before[key] == 'passed' and after.get(key) == 'failed']
    recovered = [key for key in regressions if fixed.get(key) == 'passed']
    verified = (same_tests and bool(regressions) and baseline['exit_code'] == corrected['exit_code'] == 0 and changed['exit_code']==1
                and all(value == 'passed' for value in before.values())
                and all(value == 'passed' for value in fixed.values()))
    return {'verified': verified, 'same_test_inventory': same_tests,
            'regressions': [list(key) for key in regressions], 'recovered': [list(key) for key in recovered],
            'reason': 'Reproduced regressions pass after the candidate.' if verified else
                      'Verification requires identical test inventories, a passing baseline, a reproduced regression and passing corrected tests.',
            'runs': {'baseline': baseline, 'changed': changed, 'corrected': corrected}}


def verify_candidate(before, changed, path, corrected, tests, *, approved=False, timeout=60, assets=None):
    if not approved:
        raise ValueError('Explicit candidate approval is required before verification.')
    validate(before)
    validate(changed)
    if path not in changed or not tests:
        raise ValueError('Select an existing source file and relevant tests.')
    parts=PurePosixPath(path).parts
    if 'tests' in parts or PurePosixPath(path).name.startswith(('test_','conftest.')):
        raise ValueError('Selected tests must remain unchanged; a test/fixture edit cannot verify a source correction.')
    patched = dict(changed)
    patched[path] = corrected
    validate(patched)
    # An agent must not make the verifier pass by editing/removing the selected tests.
    for test in tests:
        if not (test in before and test in changed and before[test] == changed[test] == patched[test]):
            raise ValueError('Use the same unchanged selected tests for all three revisions.')
    from codepulse.sandbox import run
    baseline_run = run(before, tests, timeout, assets=assets)
    changed_run = run(changed, tests, timeout, assets=assets)
    corrected_run = run(patched, tests, timeout, assets=assets)
    return compare_runs(baseline_run, changed_run, corrected_run)
