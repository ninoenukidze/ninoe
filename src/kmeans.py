"""K-means clustering (Lloyd's algorithm with k-means++ seeding), from scratch."""
import numpy as np


def kmeans_pp_init(X, k, rng):
    n = len(X)
    centers = [X[rng.integers(n)]]
    for _ in range(1, k):
        d2 = np.min(((X[:, None, :] - np.array(centers)[None]) ** 2).sum(-1), axis=1)
        centers.append(X[rng.choice(n, p=d2 / d2.sum())])
    return np.array(centers)


def kmeans(X, k, n_init=100, max_iter=300, tol=1e-10, seed=0):
    """Return (labels, centers, inertia, n_iter) of the best of n_init runs."""
    rng = np.random.default_rng(seed)
    best = None
    for _ in range(n_init):
        C = kmeans_pp_init(X, k, rng)
        for it in range(1, max_iter + 1):
            d2 = ((X[:, None, :] - C[None]) ** 2).sum(-1)
            lab = d2.argmin(1)
            Cn = np.array([X[lab == j].mean(0) if np.any(lab == j) else C[j] for j in range(k)])
            shift = np.abs(Cn - C).max()
            C = Cn
            if shift < tol:
                break
        d2 = ((X[:, None, :] - C[None]) ** 2).sum(-1)
        lab = d2.argmin(1)
        inertia = float(d2[np.arange(len(X)), lab].sum())
        if best is None or inertia < best[2] - 1e-12:
            best = (lab, C, inertia, it)
    return best


def silhouette(X, lab):
    """Mean silhouette coefficient (Rousseeuw 1987)."""
    D = np.sqrt(((X[:, None, :] - X[None]) ** 2).sum(-1))
    ks = np.unique(lab)
    s = np.zeros(len(X))
    for i in range(len(X)):
        own = lab == lab[i]
        if own.sum() <= 1:
            s[i] = 0.0
            continue
        a = D[i, own].sum() / (own.sum() - 1)
        b = min(D[i, lab == j].mean() for j in ks if j != lab[i])
        s[i] = (b - a) / max(a, b)
    return float(s.mean())
