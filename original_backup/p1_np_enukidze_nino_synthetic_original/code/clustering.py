"""Daily feature extraction and deterministic K-means clustering."""
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import silhouette_score, adjusted_rand_score

def daily_features(values):
    s = pd.Series(np.asarray(values, dtype=float))
    groups = s.groupby(np.arange(len(s)) // 24)
    return np.column_stack([groups.mean().to_numpy(),
                            groups.max().to_numpy(),
                            groups.std(ddof=0).to_numpy()])

def fit_regimes(values, n_clusters=3, seed=20261201):
    features = daily_features(values)
    scaler = StandardScaler()
    z = scaler.fit_transform(features)
    model = KMeans(n_clusters=n_clusters, random_state=seed, n_init=20)
    labels = model.fit_predict(z)
    # Order labels by mean PM2.5 centroid, for readable low-to-high labels.
    order = np.argsort(model.cluster_centers_[:, 0])
    remap = {old: new for new, old in enumerate(order)}
    ordered_labels = np.array([remap[v] for v in labels])
    centers = scaler.inverse_transform(model.cluster_centers_[order])
    sil = float(silhouette_score(z, labels)) if len(set(labels)) > 1 else float("nan")
    return features, ordered_labels, centers, sil

def agreement(reference_labels, candidate_labels):
    return float(adjusted_rand_score(reference_labels, candidate_labels))
