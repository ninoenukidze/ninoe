"""Create report-ready figures from generated experiment results."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import numpy as np
import pandas as pd
from pathlib import Path
from clustering import fit_regimes

def make_figures(df, results, out_dir):
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    x = pd.to_datetime(df.timestamp)
    truth, pred, mask = results["truth"], results["pred"], results["mask"]

    fig, ax = plt.subplots(figsize=(10,3.6))
    ax.plot(x, truth, lw=0.8, label="Measured series (NEA, ORN04)")
    ax.scatter(x[~mask], truth[~mask], s=8, color="tab:red", label="Hidden test points")
    ax.set(title="Kutaisi PM2.5 (station ORN04, 3 Oct - 1 Dec 2026) with hidden observations",
           ylabel="PM2.5 (µg/m³)", xlabel="Time")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    ax.legend(); fig.tight_layout(); fig.savefig(out/"01_original_missing_data.png", dpi=160); plt.close(fig)

    fig, ax = plt.subplots(figsize=(10,3.6))
    # Zoom on one week so the individual hidden points are visible.
    week = (x >= "2026-11-12") & (x < "2026-11-19")
    ax.plot(x[week], truth[week], lw=2.5, color="0.75", label="Measured (reference)")
    ax.plot(x[week], pred[week], lw=1, ls="--", color="tab:blue", label="Spline reconstruction")
    hid = week & ~mask
    ax.scatter(x[hid], pred[hid], s=14, color="tab:red", zorder=3, label="Estimated hidden values")
    ax.set(title="Natural cubic spline reconstruction (one-week zoom, 12-19 Nov 2026)", ylabel="PM2.5 (µg/m³)")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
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
    ax.set(title="Central finite-difference estimate of PM2.5 rate of change (reconstructed series)",
           ylabel="dPM2.5/dt (µg/m³/hour)", xlabel="Time")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    fig.tight_layout(); fig.savefig(out/"08_numerical_derivative.png", dpi=160); plt.close(fig)
