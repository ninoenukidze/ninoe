"""Create report-ready figures from generated experiment results."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from pathlib import Path
from clustering import fit_regimes

def make_figures(df, results, out_dir):
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    x = pd.to_datetime(df.timestamp)
    truth, pred, mask = results["truth"], results["pred"], results["mask"]

    fig, ax = plt.subplots(figsize=(10,3.6))
    ax.plot(x, truth, lw=0.8, label="Known reference signal")
    ax.scatter(x[~mask], truth[~mask], s=8, label="Hidden test points")
    ax.set(title="Synthetic Kutaisi PM2.5 series with hidden observations",
           ylabel="PM2.5 (µg/m³)", xlabel="Time")
    ax.legend(); fig.tight_layout(); fig.savefig(out/"01_original_missing_data.png", dpi=160); plt.close(fig)

    fig, ax = plt.subplots(figsize=(10,3.6))
    ax.plot(x, truth, lw=1, label="Reference")
    ax.plot(x, pred, lw=0.9, ls="--", label="Spline reconstruction")
    ax.scatter(x[~mask], pred[~mask], s=8, label="Estimated hidden values")
    ax.set(title="Natural cubic spline reconstruction", ylabel="PM2.5 (µg/m³)")
    ax.legend(); fig.tight_layout(); fig.savefig(out/"02_spline_reconstruction.png", dpi=160); plt.close(fig)

    _, labels, centers, sil = fit_regimes(pred, 3)
    fig, ax = plt.subplots(figsize=(7.5,4.4))
    feat = results["features"]
    for k, name in enumerate(["Low","Moderate","Elevated"]):
        sel = labels == k
        ax.scatter(feat[sel,0], feat[sel,1], s=35, alpha=.8, label=name)
    ax.set(title="K-means pollution regimes from reconstructed daily features",
           xlabel="Daily mean PM2.5 (µg/m³)", ylabel="Daily maximum PM2.5 (µg/m³)")
    ax.legend(); fig.tight_layout(); fig.savefig(out/"03_pollution_clusters.png", dpi=160); plt.close(fig)

    for key, filename, xcol, xlabel, title in [
        ("missing","04_missing_rate_sensitivity.png","missing_fraction","Missing fraction","Error versus missing-data fraction"),
        ("noise","05_noise_sensitivity.png","noise_sd_ug_m3","Noise standard deviation (µg/m³)","Error versus measurement noise"),
        ("gap","06_gap_length_sensitivity.png","gap_length_hours","Gap length (hours)","Error versus contiguous gap length")]:
        d = results[key]
        fig, ax = plt.subplots(figsize=(6.8,3.8))
        ax.plot(d[xcol], d["L2_RMSE_ug_m3"], marker="o", label="L2 RMSE")
        ax.plot(d[xcol], d["Linf_max_abs_ug_m3"], marker="s", label="L∞ maximum error")
        ax.set(title=title, xlabel=xlabel, ylabel="Error (µg/m³)")
        ax.legend(); fig.tight_layout(); fig.savefig(out/filename, dpi=160); plt.close(fig)

    d = results["precision"]
    fig, ax = plt.subplots(figsize=(6.5,3.8))
    ax.bar(d["precision"], d["L2_RMSE_ug_m3"])
    ax.set(title="Reconstruction error by floating-point precision",
           xlabel="Numeric precision", ylabel="L2 RMSE (µg/m³)")
    fig.tight_layout(); fig.savefig(out/"07_precision_comparison.png", dpi=160); plt.close(fig)

    fig, ax = plt.subplots(figsize=(10,3.2))
    ax.plot(x, results["derivative"], lw=.8)
    ax.axhline(0, lw=.7)
    ax.set(title="Central finite-difference estimate of PM2.5 rate of change",
           ylabel="dPM2.5/dt (µg/m³/hour)", xlabel="Time")
    fig.tight_layout(); fig.savefig(out/"08_numerical_derivative.png", dpi=160); plt.close(fig)
