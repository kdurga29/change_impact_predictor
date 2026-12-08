"""Persistent bounded numerical embedding storage. No source text or pickle data."""
import sqlite3
import threading
import time
from pathlib import Path
from contextlib import contextmanager
import numpy as np


class VectorStore:
    def __init__(self, path, capacity=6000):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.capacity = capacity
        self.lock = threading.RLock()
        with self.connect() as db:
            db.execute('CREATE TABLE IF NOT EXISTS vectors (model TEXT NOT NULL, digest TEXT NOT NULL, dimensions INTEGER NOT NULL, vector BLOB NOT NULL, touched REAL NOT NULL, PRIMARY KEY(model,digest))')

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=15)
        try:
            db.execute('PRAGMA journal_mode=WAL')
            with db:
                yield db
        finally:
            db.close()

    def get(self, model, digests):
        found = {}
        with self.lock, self.connect() as db:
            for digest in set(digests):
                row = db.execute('SELECT dimensions,vector FROM vectors WHERE model=? AND digest=?', (model, digest)).fetchone()
                if row:
                    dimensions, blob = row
                    if not 1 <= dimensions <= 16384 or len(blob) != dimensions * 4:
                        raise ValueError('Invalid stored embedding dimensions.')
                    vector = np.frombuffer(blob, dtype='<f4').copy()
                    if not np.isfinite(vector).all():
                        raise ValueError('Stored embedding contains non-finite values.')
                    found[digest] = vector
                    db.execute('UPDATE vectors SET touched=? WHERE model=? AND digest=?', (time.time(), model, digest))
        return found

    def put(self, model, vectors):
        with self.lock, self.connect() as db:
            for digest, value in vectors.items():
                vector = np.asarray(value, dtype='<f4')
                if vector.ndim != 1 or not 1 <= len(vector) <= 16384 or not np.isfinite(vector).all():
                    raise ValueError('Require a finite one-dimensional embedding.')
                db.execute('INSERT OR REPLACE INTO vectors VALUES (?,?,?,?,?)',
                           (model, digest, len(vector), vector.tobytes(), time.time()))
            extra = db.execute('SELECT COUNT(*) FROM vectors').fetchone()[0] - self.capacity
            db.execute('DELETE FROM vectors WHERE touched < ?', (time.time()-7*86400,))
            if extra > 0:
                db.execute('DELETE FROM vectors WHERE rowid IN (SELECT rowid FROM vectors ORDER BY touched,model,digest LIMIT ?)', (extra,))

    def delete_model(self, model):
        with self.lock, self.connect() as db:
            return db.execute('DELETE FROM vectors WHERE model=?', (model,)).rowcount
