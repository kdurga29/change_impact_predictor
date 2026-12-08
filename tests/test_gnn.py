"""Actual PyTorch/PyG runtime checks on explicitly synthetic graphs, not accuracy evidence."""
import json
import numpy as np
import pytest

torch = pytest.importorskip('torch')
pytest.importorskip('torch_geometric')
from codepulse_core.gnn import ImpactNetwork, load_graph, train


@pytest.mark.parametrize('architecture', ['sage', 'gat', 'gcn'])
def test_actual_message_passing_and_gradients(architecture):
    torch.manual_seed(42)
    torch.set_num_threads(1)
    model = ImpactNetwork(architecture)
    x = torch.tensor([[0., 2, 1, 3, 0], [1., 1, 2, 3, 0], [99., 0, 1, 0, 0]])
    edges = torch.tensor([[0, 1], [1, 2]])
    output = model(x, edges)
    assert output.shape == (3,) and torch.isfinite(output).all()
    torch.nn.functional.binary_cross_entropy_with_logits(output, torch.tensor([1., 1., 0.])).backward()
    assert model.first.lin_l.weight.grad is not None if architecture == 'sage' else model.output.weight.grad is not None


def test_training_checkpoint_and_comparable_partitions(tmp_path):
    entries = []
    for repo in range(3):
        path = f'graph-{repo}.npz'
        np.savez(tmp_path/path, x=np.array([[1,0,1,2,0], [99,0,1,0,0]], dtype='float32'),
                 edges=np.array([[0], [1]], dtype='int64'), y=np.array([1,0], dtype='float32'),
                 mask=np.array([True,True]))
        entries.append({'file': path, 'node_ids': ['test_fails', 'test_passes'],
                        'repository': str(repo), 'change_id': 'synthetic'})
    (tmp_path/'manifest.json').write_text(json.dumps({'graphs':entries}), encoding='utf-8')
    report = train(tmp_path, tmp_path/'output', epochs=2)
    assert len(report['predictions']) == 2
    assert report['checkpoint_sha256'] and report['production_enabled'] is False
    assert report['metrics']['observed_duration_savings'] is None
    np.savez(tmp_path/'bad.npz', x=np.zeros((2,5)), edges=np.array([[0],[8]]),
             y=np.array([1,0]), mask=np.array([True,True]))
    with pytest.raises(ValueError, match='Invalid graph'):
        load_graph(tmp_path, dict(entries[0], file='bad.npz'))


def test_comparison_enforces_common_observations_and_measured_durations(tmp_path):
    from codepulse_core.prepare_dataset import prepare
    from codepulse_core.compare_models import compare
    tests = 'from core import f\ndef test_f(): assert f()==1\ndef test_independent(): assert 1==1'
    samples = [{'repository': f'synthetic-{i}', 'change_id':'fixture', 'timestamp':'2025-01-01T00:00:00Z',
                'before': {'core.py':'def f(): return 1', 'test_core.py':tests},
                'after': {'core.py':'def f(): return 2', 'test_core.py':tests},
                'outcomes': {'test_core.test_f':{'baseline':'passed', 'changed':'failed','duration_seconds':.01},
                             'test_core.test_independent':{'baseline':'passed','changed':'passed','duration_seconds':.02}}}
               for i in range(3)]
    prepare({'provenance':'SYNTHETIC unit-test observations; not real-world accuracy', 'samples':samples}, tmp_path)
    result = compare(tmp_path, tmp_path/'comparison', epochs=2, include_xgboost=True, training_seed=43)
    assert set(result['conventional']['models']) == {'static_distance','logistic','gradient_boosting','xgboost'}
    for report in result['gnn'].values():
        assert report['seed']==result['conventional']['seed']==43
        assert report['dataset_sha256'] == result['dataset_sha256']
        assert report['metrics']['observed_duration_savings'] is not None
