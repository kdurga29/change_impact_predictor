import sqlite3
import numpy as np
import pytest
from codepulse.vector_store import VectorStore


def test_persistence_model_separation_and_invalidation(tmp_path):
    path = tmp_path/'vectors.db'
    store = VectorStore(path)
    store.put('model-digest-a', {'chunk-a': [1, 0], 'chunk-b': [0, 1]})
    restored = VectorStore(path)
    assert np.array_equal(restored.get('model-digest-a', ['chunk-a'])['chunk-a'], [1, 0])
    assert not restored.get('model-digest-b', ['chunk-a'])
    assert not restored.get('model-digest-a', ['changed-chunk'])
    assert restored.delete_model('model-digest-a') == 2
    assert not store.get('model-digest-a', ['chunk-a'])


def test_retention_and_corrupt_vectors(tmp_path):
    store = VectorStore(tmp_path/'vectors.db', capacity=2)
    store.put('a', {'one': [1], 'two': [2], 'three': [3]})
    assert len(store.get('a', ['one','two','three'])) == 2
    with pytest.raises(ValueError):
        store.put('a', {'invalid': [float('nan')]})
    with store.connect() as db:
        db.execute("UPDATE vectors SET dimensions=16385 WHERE digest='three'")
    with pytest.raises(ValueError, match='dimensions'):
        store.get('a', ['three'])
