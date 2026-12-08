"""Optional GraphSAGE/GAT/GCN experiment. Never selected by production inference by default."""
import argparse
import csv
import json
import hashlib
import time
from pathlib import Path
import numpy as np
import torch
from torch import nn
from torch_geometric.nn import SAGEConv, GATConv, GCNConv
from sklearn.metrics import average_precision_score
from codepulse_core.evaluation import split_rows, metrics
from codepulse_core.model import FEATURES


class ImpactNetwork(nn.Module):
    def __init__(self, architecture='sage', hidden=32):
        super().__init__()
        convolution = {'sage': SAGEConv, 'gat': GATConv, 'gcn': GCNConv}[architecture]
        self.first = convolution(5, hidden)
        self.second = convolution(hidden, hidden)
        self.output = nn.Linear(hidden, 1)

    def forward(self, x, edges):
        # Normalize raw structural features; include reverse edges for change propagation.
        x = torch.log1p(x.clamp(min=0))
        edges = torch.cat([edges, edges.flip(0)], dim=1)
        return self.output(self.second(self.first(x, edges).relu(), edges).relu()).squeeze(-1)


def load_graph(directory, item):
    path = (directory / item['file']).resolve()
    if path.parent != directory.resolve() or path.suffix != '.npz':
        raise ValueError('Unsafe graph path.')
    with np.load(path, allow_pickle=False) as archive:
        x, edges, y, mask = [archive[name].copy() for name in ('x','edges','y','mask')]
    n = len(x)
    if (x.shape != (n, len(FEATURES)) or edges.ndim != 2 or edges.shape[0] != 2
            or y.shape != (n,) or mask.shape != (n,) or mask.dtype != np.bool_
            or not np.issubdtype(edges.dtype, np.integer)
            or not np.isfinite(x).all() or (x < 0).any()
            or not set(y.tolist()) <= {0, 1}
            or (edges.size and (edges.min() < 0 or edges.max() >= n))):
        raise ValueError('Invalid graph arrays, labels or edge indices.')
    if len(item['node_ids']) != n or len(set(item['node_ids'])) != n:
        raise ValueError('Graph node identities do not match arrays.')
    return [torch.tensor(x, dtype=torch.float32), torch.tensor(edges, dtype=torch.long),
            torch.tensor(y, dtype=torch.float32), torch.tensor(mask, dtype=torch.bool)]


def train(directory, output, architecture='sage', epochs=80, *, split_seed=42, training_seed=42):
    if not 1 <= epochs <= 1000:
        raise ValueError('epochs must be 1–1000')
    started = time.perf_counter()
    torch.manual_seed(training_seed)
    torch.set_num_threads(1)
    manifest = json.loads((directory / 'manifest.json').read_text(encoding='utf-8'))
    entries = manifest['graphs']
    observations_path = directory/'observations.csv'
    observations = {}
    if observations_path.exists():
        with observations_path.open(encoding='utf-8', newline='') as stream:
            for row in csv.DictReader(stream):
                key = (row['repository'], row['change_id'], row['test_id'])
                if key in observations:
                    raise ValueError('Duplicate observed test identity.')
                observations[key] = row
    tr, va, te = split_rows(entries, 'repository', seed=split_seed)
    graphs = [load_graph(directory, item) for item in entries]
    model = ImpactNetwork(architecture)
    optimizer = torch.optim.Adam(model.parameters(), lr=.005, weight_decay=1e-4)
    if any(not any(graphs[i][3].any() for i in part) for part in (tr, va, te)):
        raise ValueError('Each partition requires observed tests.')
    if set(torch.cat([graphs[i][2][graphs[i][3]] for i in tr]).tolist()) != {0, 1}:
        raise ValueError('Training partition requires both regression classes.')
    def score(indices):
        ys, ps, rows = [], [], []
        model.eval()
        with torch.no_grad():
            for i in indices:
                x, edges, y, mask = graphs[i]
                if mask.any():
                    ys.extend(y[mask].tolist()); ps.extend(model(x, edges)[mask].sigmoid().tolist())
                    for j in torch.where(mask)[0].tolist():
                        row = {'repository': entries[i]['repository'], 'change_id': entries[i]['change_id'],
                               'test_id': entries[i]['node_ids'][j]}
                        if observations_path.exists():
                            observed = observations.get((row['repository'], row['change_id'], row['test_id']))
                            if observed is None or float(observed['failed']) != float(y[j]):
                                raise ValueError('Graph labels do not match observed CSV.')
                            row['duration_seconds'] = float(observed.get('duration_seconds', 0))
                        rows.append(row)
        if set(ys) != {0, 1}:
            raise ValueError('Validation/test partitions require both regression classes.')
        return float(average_precision_score(ys, ps)), rows, np.array(ys), np.array(ps)
    output.mkdir(parents=True, exist_ok=True)
    best = -1
    for epoch in range(epochs):
        model.train()
        for i in tr:
            x, edges, y, mask = graphs[i]
            if not mask.any():
                continue
            optimizer.zero_grad()
            loss = nn.functional.binary_cross_entropy_with_logits(model(x, edges)[mask], y[mask])
            loss.backward(); optimizer.step()
        validation_ap, _, _, _ = score(va)
        if validation_ap > best:
            best = validation_ap
            torch.save(model.state_dict(), output / 'weights.pt')
    model.load_state_dict(torch.load(output / 'weights.pt', weights_only=True, map_location='cpu'))
    _, validation_rows, validation_y, validation_scores = score(va)
    threshold = max(np.linspace(.05, .95, 19), key=lambda t: metrics(
        validation_rows, validation_y, validation_scores, t)['f1'])
    test_ap, test_rows, test_y, test_scores = score(te)
    report = {'architecture': architecture, 'seed': training_seed, 'split_seed': split_seed, 'epochs': epochs, 'validation_ap': best,
              'test_average_precision': test_ap, 'test_labels': len(test_y), 'split': 'repository',
              'metrics': metrics(test_rows, test_y, test_scores, threshold),
              'partitions': {name: sorted({entries[i]['repository'] + ':' + entries[i]['change_id'] for i in part})
                             for name, part in zip(('train','validation','test'), (tr,va,te))},
              'manifest_sha256': hashlib.sha256((directory/'manifest.json').read_bytes()).hexdigest(),
              'dataset_sha256': hashlib.sha256(observations_path.read_bytes()).hexdigest() if observations_path.exists() else None,
              'checkpoint_sha256': hashlib.sha256((output/'weights.pt').read_bytes()).hexdigest(),
              'torch_version': torch.__version__, 'elapsed_seconds': time.perf_counter()-started,
              'predictions': [dict(row, failed=int(y), score=float(p)) for row,y,p in zip(test_rows,test_y,test_scores)],
              'production_enabled': False, 'limitation': 'Experimental uncalibrated scores; compare identical test partitions to static and conventional ML baselines.'}
    (output / 'report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('directory', type=Path); parser.add_argument('output', type=Path)
    parser.add_argument('--architecture', choices=['sage','gat','gcn'], default='sage')
    parser.add_argument('--epochs', type=int, default=80)
    args = parser.parse_args()
    if not 1 <= args.epochs <= 1000:
        parser.error('epochs must be 1–1000')
    print(json.dumps(train(args.directory, args.output, args.architecture, args.epochs)))
