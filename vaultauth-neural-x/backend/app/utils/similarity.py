import numpy as np


def normalize(vector):
    vector = np.asarray(vector, dtype=np.float32).reshape(-1)
    norm = np.linalg.norm(vector)
    if not np.isfinite(vector).all() or norm < 1e-8:
        raise ValueError("Invalid embedding")
    return vector / norm


def cosine(a, b):
    return float(np.clip(np.dot(normalize(a), normalize(b)), -1, 1))
