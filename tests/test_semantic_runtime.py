"""Opt-in validation uses actual local weights; no fake encoder or network download."""
import os
import pytest
import numpy as np

pytestmark = pytest.mark.skipif(os.getenv('CODEPULSE_VALIDATE_SEMANTIC') != '1',
                                reason='Approved semantic dependencies/local weights are not provisioned.')


def test_real_code_embeddings_and_persistent_vector_retrieval(tmp_path, monkeypatch):
    from codepulse.retrieval import encoder, semantic_scores, search
    from codepulse.vector_store import VectorStore
    model = os.environ['CODEPULSE_EMBEDDING_MODEL']
    monkeypatch.setenv('CODEPULSE_VECTOR_PATH', str(tmp_path/'vectors.db'))
    files = {'billing.py': 'def invoice_total(prices):\n return sum(prices)',
             'image.py': 'def image_dimensions(image):\n return image.width, image.height'}
    from codepulse.retrieval import chunks
    documents = chunks(files)
    first = semantic_scores(documents, 'calculate invoice amount', model)
    assert first.shape == (len(documents),) and np.isfinite(first).all()
    assert np.any(np.abs(first) > 0)
    second = semantic_scores(documents, 'calculate invoice amount', model)
    assert np.allclose(first, second, atol=1e-6)
    evidence, info = search(files, 'calculate invoice amount')
    assert info['semantic_available'] and evidence
    store = VectorStore(tmp_path/'vectors.db')
    with store.connect() as db:
        assert db.execute('SELECT COUNT(*) FROM vectors').fetchone()[0] == len(documents)
