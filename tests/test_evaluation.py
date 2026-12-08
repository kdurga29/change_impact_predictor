import pytest
from codepulse_core.evaluation import split_rows, evaluate
from codepulse_core.prepare_dataset import prepare


def observed_rows():
    # Test-only synthetic observations validate the pipeline, not product accuracy.
    return [{'repository': f'repo-{repo}', 'timestamp': f'2025-01-{repo+1:02d}T00:00:00Z',
             'change_id': f'change-{change}', 'test_id': f'test-{test}', 'failed': test % 2,
             'distance': test+1, 'dependents': 2, 'complexity': 3, 'churn': change+1, 'breaking': 0}
            for repo in range(5) for change in range(3) for test in range(4)]


def test_repository_split_no_leakage_and_evaluation():
    rows = observed_rows()
    tr, va, te = split_rows(rows)
    repositories = [{rows[i]['repository'] for i in indices} for indices in (tr, va, te)]
    assert not repositories[0] & repositories[1] and not repositories[0] & repositories[2]
    report = evaluate(rows)
    assert report['rows'] == 60
    assert set(report['models']) == {'static_distance', 'logistic', 'gradient_boosting'}
    assert report['models']['static_distance']['observed_duration_savings'] is None


def test_exhaustive_repository_rotation_plan_keeps_roles_disjoint():
    from scripts.evaluate_repository_rotations import partition_plan
    rows=[row for row in observed_rows() if row['repository'] in {'repo-0','repo-1','repo-2'}]
    plan=partition_plan(rows)
    assert len(plan)==6
    assert len({(item['train'],item['validation'],item['test']) for item in plan})==6
    for item in plan:
        assert len({item['train'],item['validation'],item['test']})==3
        report=evaluate(rows,split_seed=item['split_seed'])
        assert report['split_seed']==item['split_seed']
        assert {identity.split(':')[0] for identity in report['partitions']['test']}=={item['test']}


def test_chronological_overlap_and_duplicates_rejected():
    rows = observed_rows()
    for row in rows:
        row['timestamp'] = '2025-01-01T00:00:00Z'
    with pytest.raises(ValueError, match='overlaps'):
        split_rows(rows, 'chronological')
    with pytest.raises(ValueError, match='Duplicate'):
        evaluate(rows + [rows[0]])

@pytest.mark.parametrize('field,value', [('failed', .5), ('distance', -1), ('duration_seconds', -1)])
def test_invalid_observation_values_rejected(field, value):
    rows = observed_rows()
    rows[0][field] = value
    with pytest.raises(ValueError):
        evaluate(rows)


def test_prepare_observed_regressions_only(tmp_path):
    sample = {'repository': 'observed', 'change_id': 'one', 'timestamp': '2025-01-01T00:00:00Z',
              'before': {'test_a.py': 'def f(): return 1\ndef test_f(): assert f()==1'},
              'after': {'test_a.py': 'def f(): return 2\ndef test_f(): assert f()==1'},
              'outcomes': {'test_a.test_f': {'baseline': 'passed', 'changed': 'failed', 'duration_seconds': .1}}}
    result = prepare({'provenance': 'unit-test fixture; not a real-world benchmark', 'samples': [sample]}, tmp_path)
    assert result == {'graphs': 1, 'observed_tests': 1}
    assert (tmp_path/'manifest.json').exists() and (tmp_path/'observations.csv').exists()

def test_changed_tests_are_not_regression_labels(tmp_path):
    sample = {'repository': 'fixture', 'change_id': 'test-edit', 'timestamp': '2025-01-01T00:00:00Z',
              'before': {'test_a.py': 'def test_f(): assert 1==1'},
              'after': {'test_a.py': 'def test_f(): assert 1==2'},
              'outcomes': {'test_a.test_f': {'baseline': 'passed', 'changed': 'failed'}}}
    with pytest.raises(ValueError, match='No observed'):
        prepare({'provenance': 'synthetic contract test', 'samples': [sample]}, tmp_path)
