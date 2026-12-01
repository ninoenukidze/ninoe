"""Error norms, finite differences, and reproducible sensitivity experiments."""
import numpy as np
import pandas as pd
from interpolation import reconstruct_series
from clustering import fit_regimes, agreement

SEED = 20261201

def error_metrics(truth, estimate):
    e = np.asarray(estimate, float) - np.asarray(truth, float)
    return {"L2_RMSE_ug_m3": float(np.sqrt(np.mean(e**2))),
            "Linf_max_abs_ug_m3": float(np.max(np.abs(e))),
            "mean_abs_error_ug_m3": float(np.mean(np.abs(e)))}

def central_difference(y, dt_hours=1.0):
    y = np.asarray(y, float)
    d = np.empty_like(y)
    d[1:-1] = (y[2:] - y[:-2])/(2*dt_hours)
    d[0] = (y[1]-y[0])/dt_hours
    d[-1] = (y[-1]-y[-2])/dt_hours
    return d

def random_mask(n, fraction, rng):
    """Hide a random set of interior points. The first and last hour are always
    kept, so the spline only interpolates and never extrapolates."""
    mask = np.ones(n, dtype=bool)
    chosen = rng.choice(np.arange(1, n-1), size=int(round(n*fraction)), replace=False)
    mask[chosen] = False
    return mask

N_REPEATS = 10    # random masks per missing fraction
GAP_STARTS = 10   # different positions per gap length

def run_experiments(df, results_dir):
    from pathlib import Path
    results_dir = Path(results_dir)
    rng = np.random.default_rng(SEED)
    truth = df["pm25_ug_m3"].to_numpy(dtype=np.float64)
    t = np.arange(len(truth))
    # Main reproducible holdout.
    mask = random_mask(len(truth), 0.20, rng)
    pred = reconstruct_series(truth, mask, np.float64)
    main_metrics = error_metrics(truth[~mask], pred[~mask])
    main_metrics.update({"missing_fraction": 0.20, "observations": len(truth),
                         "hidden_points": int((~mask).sum())})
    pd.DataFrame([main_metrics]).to_csv(results_dir/"tables/main_error_metrics.csv", index=False)

    # Save main reconstruction data.
    pd.DataFrame({"timestamp": df.timestamp, "truth": truth,
                  "observed": np.where(mask, truth, np.nan),
                  "reconstructed": pred, "is_hidden": ~mask}).to_csv(
                      results_dir/"tables/reconstruction_series.csv", index=False)

    # Missing fraction experiment (average of N_REPEATS random masks).
    rows = []
    for frac in [0.05, 0.10, 0.20, 0.30, 0.40]:
        frac_rng = np.random.default_rng(SEED+int(frac*1000))
        runs = []
        for _ in range(N_REPEATS):
            m = random_mask(len(truth), frac, frac_rng)
            p = reconstruct_series(truth, m, np.float64)
            runs.append(error_metrics(truth[~m], p[~m]))
        r = {k: float(np.mean([run[k] for run in runs])) for k in runs[0]}
        rows.append({"missing_fraction": frac, **r, "repeats": N_REPEATS})
    missing_df = pd.DataFrame(rows)
    missing_df.to_csv(results_dir/"tables/missing_rate_sensitivity.csv", index=False)

    # Noise experiment: add Gaussian noise to retained measurements only.
    rows = []
    for sigma in [0.0, 0.25, 0.5, 1.0, 2.0]:
        m = random_mask(len(truth), 0.20, np.random.default_rng(SEED+7))
        noisy = truth.copy()
        noise_rng = np.random.default_rng(SEED+int(sigma*100))
        noisy[m] += noise_rng.normal(0, sigma, m.sum())
        p = reconstruct_series(noisy, m, np.float64)
        rows.append({"noise_sd_ug_m3": sigma, **error_metrics(truth[~m], p[~m])})
    noise_df = pd.DataFrame(rows)
    noise_df.to_csv(results_dir/"tables/noise_sensitivity.csv", index=False)

    # Parameter experiment: contiguous gap length. Each gap length is placed at
    # GAP_STARTS evenly spaced positions, because the error depends a lot on
    # where the gap falls (e.g. inside a pollution episode or a quiet period).
    rows = []
    starts = np.linspace(100, len(truth)-150, GAP_STARTS).astype(int)
    for gap in [3, 6, 12, 24, 36, 48]:
        hidden_truth, hidden_pred = [], []
        for start in starts:
            m = np.ones(len(truth), dtype=bool)
            m[start:start+gap] = False
            p = reconstruct_series(truth, m, np.float64)
            hidden_truth.append(truth[~m]); hidden_pred.append(p[~m])
        r = error_metrics(np.concatenate(hidden_truth), np.concatenate(hidden_pred))
        rows.append({"gap_length_hours": gap, **r, "positions": GAP_STARTS})
    gap_df = pd.DataFrame(rows)
    gap_df.to_csv(results_dir/"tables/gap_length_sensitivity.csv", index=False)

    # Precision comparison with identical missing locations.
    m = random_mask(len(truth), 0.20, np.random.default_rng(SEED+3))
    rows = []
    for dtype in [np.float32, np.float64]:
        p = reconstruct_series(truth.astype(dtype), m, dtype)
        rows.append({"precision": np.dtype(dtype).name,
                     **error_metrics(truth[~m], p[~m]),
                     "max_difference_from_float64": float(
                         np.max(np.abs(p.astype(np.float64) -
                                       reconstruct_series(truth, m, np.float64))))})
    precision_df = pd.DataFrame(rows)
    precision_df.to_csv(results_dir/"tables/precision_comparison.csv", index=False)

    # Compare clusters on full known signal and reconstructed signal.
    _, labels_true, centers_true, sil_true = fit_regimes(truth, 3)
    _, labels_rec, centers_rec, sil_rec = fit_regimes(pred, 3)
    regime_days = np.bincount(labels_true, minlength=3)
    cluster_df = pd.DataFrame([
        {"series": "complete_reference", "silhouette": sil_true, "ARI_vs_reference": 1.0},
        {"series": "spline_reconstructed", "silhouette": sil_rec,
         "ARI_vs_reference": agreement(labels_true, labels_rec)}
    ])
    cluster_df.to_csv(results_dir/"tables/clustering_metrics.csv", index=False)
    pd.DataFrame(centers_true, columns=["daily_mean","daily_max","daily_std"]).assign(
        regime=["low","moderate","elevated"], days=regime_days).to_csv(
            results_dir/"tables/reference_cluster_centroids.csv", index=False)

    # Derivative output.
    deriv = central_difference(pred)
    pd.DataFrame({"timestamp": df.timestamp, "pm25_reconstructed": pred,
                  "dPM25_dt_ug_m3_per_hour": deriv}).to_csv(
                      results_dir/"tables/numerical_derivative.csv", index=False)
    return {"main": main_metrics, "missing": missing_df, "noise": noise_df,
            "gap": gap_df, "precision": precision_df, "clusters": cluster_df,
            "truth": truth, "pred": pred, "mask": mask, "derivative": deriv,
            "centers": centers_true, "regime_days": regime_days,
            "silhouette": sil_true, "ari": agreement(labels_true, labels_rec)}
