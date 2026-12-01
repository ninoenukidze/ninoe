#!/usr/bin/env python3
"""Run every numerical experiment of the project on the REAL Kutaisi ORN04 PM2.5
series (NEA air.gov.ge, 2026-10-03 .. 2026-12-01, hourly) and write all
results, figures and LaTeX number/table files.

Ground truth for interpolation errors: valid observations that are artificially
hidden from the interpolant and compared with its prediction. Hidden points are
always interior points (no extrapolation). No synthetic series is used anywhere;
the only artificial perturbation is the explicitly labelled noise experiment,
where Gaussian noise is added to a COPY of the retained observations.

Usage:  python src/run_experiments.py
"""
import json
import pathlib
import sys
import time

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.dates as mdates  # noqa: E402
from scipy.interpolate import CubicSpline  # noqa: E402  (reference check only)
from sklearn.cluster import KMeans as SkKMeans  # noqa: E402  (reference check only)
from sklearn.metrics import adjusted_rand_score  # noqa: E402

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from spline import NaturalCubicSpline  # noqa: E402
from kmeans import kmeans, silhouette  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "clean" / "kutaisi_ORN04_pm25_hourly.csv"
RES = ROOT / "results"
FIG = ROOT / "figures"
TEX = ROOT / "results" / "tex"
for p in (RES, FIG, TEX):
    p.mkdir(parents=True, exist_ok=True)

SEED = 2026
N_REP = 30          # repetitions for random-mask experiments
N_GAP_REP = 200     # random placements per gap length
BASE_FRAC = 0.10    # baseline fraction of hidden observations
FRACS = [0.05, 0.10, 0.20, 0.30, 0.40, 0.50, 0.60, 0.70]
GAPS = [1, 2, 3, 6, 12, 24, 48]
SIGMAS = [0.0, 0.02, 0.05, 0.1, 0.2, 0.5, 1.0]
STEPS = [10.0 ** (-k) for k in range(0, 13)]
K_RANGE = range(2, 7)

C_SPL, C_LIN, C_DATA, C_ACC = "#1f5fa8", "#d9822b", "#555555", "#2a9d6f"
plt.rcParams.update({"figure.dpi": 150, "savefig.bbox": "tight", "font.size": 9,
                     "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.alpha": 0.25})

NUM = {}  # LaTeX macros: every number quoted in the report/slides


def macro(name, value, fmt="{:.3f}"):
    NUM[name] = fmt.format(value) if not isinstance(value, str) else value
    return value


def savefig(fig, name):
    for ax in fig.axes:
        if isinstance(ax.xaxis.get_major_formatter(), (mdates.AutoDateFormatter, mdates.ConciseDateFormatter)):
            ax.xaxis.set_major_locator(mdates.DayLocator(bymonthday=[1, 8, 15, 22]))
            ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    fig.savefig(FIG / f"{name}.pdf")
    fig.savefig(FIG / f"{name}.png", dpi=200)
    plt.close(fig)


def errors(pred, true):
    e = np.asarray(pred, float) - np.asarray(true, float)
    return {"rmse": float(np.sqrt(np.mean(e**2))), "l2": float(np.linalg.norm(e)),
            "linf": float(np.max(np.abs(e))), "mae": float(np.mean(np.abs(e)))}


def reconstruct(t, y, hide, dtype=np.float64, method="spline"):
    keep = np.ones(len(t), bool)
    keep[hide] = False
    if method == "spline":
        return NaturalCubicSpline(t[keep], y[keep], dtype=dtype)(t[hide]).astype(float)
    return np.interp(t[hide], t[keep], y[keep])


def random_hide(n, frac, rng):
    m = int(round(frac * n))
    return np.sort(rng.choice(np.arange(1, n - 1), size=m, replace=False))


def table(path, header, rows, colspec):
    L = [r"\begin{tabular}{" + colspec + "}", r"\toprule", " & ".join(header) + r" \\", r"\midrule"]
    L += [" & ".join(r) + r" \\" for r in rows]
    L += [r"\bottomrule", r"\end{tabular}"]
    (TEX / path).write_text("\n".join(L) + "\n")


def main():
    t0 = time.time()
    rng = np.random.default_rng(SEED)
    df = pd.read_csv(DATA)
    df = df[df.qc_flag == "ok"].copy()
    ts = pd.to_datetime(df.datetime_local.str.slice(0, 19))
    t = ((ts - ts.iloc[0]) / pd.Timedelta(hours=1)).to_numpy(float)
    y = df.pm25_ugm3.to_numpy(float)
    n = len(y)
    summary = {"n": n, "start": str(ts.iloc[0]), "end": str(ts.iloc[-1])}
    macro("Nobs", n, "{:d}")
    macro("Ndays", n // 24, "{:d}")
    macro("PMmin", y.min(), "{:.2f}"); macro("PMmax", y.max(), "{:.2f}")
    macro("PMmean", y.mean(), "{:.2f}"); macro("PMmedian", np.median(y), "{:.2f}")
    macro("PMstd", y.std(ddof=1), "{:.2f}")
    imax = int(np.argmax(y))
    macro("PMmaxTime", ts.iloc[imax].strftime("%-d %b %Y, %H:%M"), "{}")
    macro("PMlagOne", pd.Series(y).autocorr(1), "{:.4f}")
    macro("PMmaxStep", np.abs(np.diff(y)).max(), "{:.2f}")
    daily = pd.Series(y, index=ts).resample("D").mean()
    macro("PMoctMean", y[ts.dt.month == 10].mean(), "{:.2f}")
    macro("PMnovMean", y[ts.dt.month == 11].mean(), "{:.2f}")
    macro("DaysAboveWHO", int((daily > 15).sum()), "{:d}")  # WHO 2021 24-h guideline 15 µg/m3

    # ---------- Figure: data -------------------------------------------------
    fig, ax = plt.subplots(figsize=(7.2, 2.6))
    ax.plot(ts, y, color=C_DATA, lw=0.8, label="NEA hourly value (24-h running mean)")
    ax.plot(daily.index + pd.Timedelta(hours=12), daily.values, "o-", color=C_SPL, ms=2.5, lw=1, label="calendar-day mean")
    ax.axhline(15, color="#b03030", ls="--", lw=0.8, label="WHO 24-h guideline (15 µg/m³)")
    ax.set_ylabel("PM2.5 [µg/m³]"); ax.legend(frameon=False, fontsize=7, loc="upper left")
    ax.set_title("Kutaisi ORN04 PM2.5, 3 Oct – 1 Dec 2026 (NEA, provisional)")
    savefig(fig, "fig01_data")

    # ---------- 1. Spline correctness check ---------------------------------
    S = NaturalCubicSpline(t, y)
    ref = CubicSpline(t, y, bc_type="natural")
    xf = np.linspace(t[0], t[-1], 20 * n)
    dev = np.max(np.abs(S(xf) - ref(xf)))
    macro("SciPyDev", dev, "{:.1e}")
    summary["spline_vs_scipy_maxabs"] = float(dev)
    T = S.system_matrix()
    cond = np.linalg.cond(T)
    macro("CondT", cond, "{:.3f}")
    summary["cond_tridiagonal"] = float(cond)

    # ---------- 2. Baseline: 10 % hidden, spline vs linear -------------------
    base = {"spline": [], "linear": []}
    for r in range(N_REP):
        hide = random_hide(n, BASE_FRAC, rng)
        for m in base:
            base[m].append(errors(reconstruct(t, y, hide, method=m), y[hide]))
    bres = {m: {k: float(np.mean([e[k] for e in v])) for k in v[0]} for m, v in base.items()}
    bstd = {m: {k: float(np.std([e[k] for e in v], ddof=1)) for k in v[0]} for m, v in base.items()}
    summary["baseline"] = {"mean": bres, "std": bstd, "n_hidden": int(round(BASE_FRAC * n)), "reps": N_REP}
    macro("BaseHidden", int(round(BASE_FRAC * n)), "{:d}")
    for m, tag in (("spline", "Spl"), ("linear", "Lin")):
        macro(f"Base{tag}RMSE", bres[m]["rmse"], "{:.4f}")
        macro(f"Base{tag}Linf", bres[m]["linf"], "{:.4f}")
        macro(f"Base{tag}MAE", bres[m]["mae"], "{:.4f}")
        macro(f"Base{tag}LtwoNorm", bres[m]["l2"], "{:.3f}")
        macro(f"Base{tag}RMSEsd", bstd[m]["rmse"], "{:.4f}")
    macro("BaseRelRMSE", 100 * bres["spline"]["rmse"] / y.mean(), "{:.2f}")
    table("tab_baseline.tex", ["Method", r"RMSE ($L_2$)", r"$\|e\|_2$", r"$L_\infty$", "MAE"],
          [[m.capitalize(), f"{bres[m]['rmse']:.4f} $\\pm$ {bstd[m]['rmse']:.4f}", f"{bres[m]['l2']:.3f}",
            f"{bres[m]['linf']:.4f} $\\pm$ {bstd[m]['linf']:.4f}", f"{bres[m]['mae']:.4f}"] for m in base], "lcccc")

    # example figure: one realisation, zoom 10 days
    hide = random_hide(n, 0.2, np.random.default_rng(SEED + 1))
    keep = np.setdiff1d(np.arange(n), hide)
    Sk = NaturalCubicSpline(t[keep], y[keep])
    lo, hi = 24 * 40, 24 * 47
    sel = (t >= lo) & (t <= hi)
    xx = np.linspace(lo, hi, 2000)
    fig, ax = plt.subplots(figsize=(7.2, 2.8))
    ax.plot(t[sel], y[sel], color="#bbbbbb", lw=2.5, label="observed series (truth)")
    ax.plot(xx, Sk(xx), color=C_SPL, lw=1, label="natural cubic spline")
    ax.plot(xx, np.interp(xx, t[keep], y[keep]), color=C_LIN, lw=0.8, ls="--", label="linear")
    hk = hide[(t[hide] >= lo) & (t[hide] <= hi)]
    ax.plot(t[hk], y[hk], "x", color="#b03030", ms=5, label="hidden observation")
    ticks = np.arange(lo, hi + 1, 24)
    ax.set_xticks(ticks); ax.set_xticklabels([(ts.iloc[0] + pd.Timedelta(hours=float(v))).strftime("%d %b") for v in ticks])
    ax.set_ylabel("PM2.5 [µg/m³]"); ax.legend(frameon=False, fontsize=7, ncol=2)
    ax.set_title("Reconstruction with 20 % of hours hidden (one realisation)")
    savefig(fig, "fig02_reconstruction_example")

    # ---------- 3. Missing-data sensitivity ----------------------------------
    rows = []
    for f in FRACS:
        acc = {"spline": [], "linear": []}
        for r in range(N_REP):
            hide = random_hide(n, f, rng)
            for m in acc:
                acc[m].append(errors(reconstruct(t, y, hide, method=m), y[hide]))
        for m in acc:
            rows.append({"frac": f, "method": m, **{k: float(np.mean([e[k] for e in acc[m]])) for k in ("rmse", "linf", "mae")},
                         "rmse_sd": float(np.std([e["rmse"] for e in acc[m]], ddof=1))})
    miss = pd.DataFrame(rows)
    miss.to_csv(RES / "missing_sensitivity.csv", index=False)
    piv = miss.pivot(index="frac", columns="method")
    table("tab_missing.tex", ["Hidden", r"Spline RMSE", r"Spline $L_\infty$", r"Linear RMSE", r"Linear $L_\infty$"],
          [[f"{int(f*100)}\\%", f"{piv.loc[f, ('rmse','spline')]:.4f}", f"{piv.loc[f, ('linf','spline')]:.4f}",
            f"{piv.loc[f, ('rmse','linear')]:.4f}", f"{piv.loc[f, ('linf','linear')]:.4f}"] for f in FRACS], "rcccc")
    macro("MissFiveRMSE", piv.loc[0.05, ("rmse", "spline")], "{:.4f}")
    macro("MissFiftyRMSE", piv.loc[0.5, ("rmse", "spline")], "{:.4f}")
    macro("MissSeventyRMSE", piv.loc[0.7, ("rmse", "spline")], "{:.4f}")
    macro("MissSeventyLinf", piv.loc[0.7, ("linf", "spline")], "{:.3f}")
    macro("MissSeventyLinRMSE", piv.loc[0.7, ("rmse", "linear")], "{:.4f}")
    ratio = piv[("rmse", "linear")] / piv[("rmse", "spline")]
    macro("MissRatioMin", ratio.min(), "{:.2f}"); macro("MissRatioMax", ratio.max(), "{:.2f}")
    fig, axs = plt.subplots(1, 2, figsize=(7.2, 2.6))
    for ax, k, lab in zip(axs, ("rmse", "linf"), ("RMSE (discrete $L_2$) [µg/m³]", "$L_\\infty$ error [µg/m³]")):
        for m, c in (("spline", C_SPL), ("linear", C_LIN)):
            d = miss[miss.method == m]
            ax.plot(100 * d.frac, d[k], "o-", color=c, ms=3, label=m)
        ax.set_xlabel("hidden observations [%]"); ax.set_ylabel(lab); ax.set_yscale("log")
    axs[0].legend(frameon=False)
    fig.suptitle(f"Missing-data sensitivity (random hours, mean of {N_REP} masks)")
    savefig(fig, "fig03_missing_sensitivity")

    # ---------- 4. Gap-length sensitivity ------------------------------------
    rows = []
    for L in GAPS:
        acc = {"spline": [], "linear": []}
        for r in range(N_GAP_REP):
            s0 = rng.integers(1, n - 1 - L)
            hide = np.arange(s0, s0 + L)
            for m in acc:
                acc[m].append(errors(reconstruct(t, y, hide, method=m), y[hide]))
        for m in acc:
            rows.append({"gap_h": L, "method": m,
                         "rmse": float(np.sqrt(np.mean([e["rmse"] ** 2 for e in acc[m]]))),
                         "linf_mean": float(np.mean([e["linf"] for e in acc[m]])),
                         "linf_p95": float(np.percentile([e["linf"] for e in acc[m]], 95)),
                         "linf_max": float(np.max([e["linf"] for e in acc[m]]))})
    gap = pd.DataFrame(rows)
    gap.to_csv(RES / "gap_sensitivity.csv", index=False)
    gp = gap.pivot(index="gap_h", columns="method")
    table("tab_gap.tex", ["Gap [h]", "Spline RMSE", r"Spline $L_\infty$ (P95)", "Linear RMSE", r"Linear $L_\infty$ (P95)"],
          [[str(L), f"{gp.loc[L, ('rmse','spline')]:.4f}", f"{gp.loc[L, ('linf_p95','spline')]:.3f}",
            f"{gp.loc[L, ('rmse','linear')]:.4f}", f"{gp.loc[L, ('linf_p95','linear')]:.3f}"] for L in GAPS], "rcccc")
    macro("GapOneRMSE", gp.loc[1, ("rmse", "spline")], "{:.4f}")
    macro("GapSixRMSE", gp.loc[6, ("rmse", "spline")], "{:.4f}")
    macro("GapTwelveRMSE", gp.loc[12, ("rmse", "spline")], "{:.3f}")
    macro("GapTwentyfourRMSE", gp.loc[24, ("rmse", "spline")], "{:.3f}")
    macro("GapFortyeightRMSE", gp.loc[48, ("rmse", "spline")], "{:.3f}")
    macro("GapFortyeightLinRMSE", gp.loc[48, ("rmse", "linear")], "{:.3f}")
    macro("GapFortyeightLinf", gp.loc[48, ("linf_max", "spline")], "{:.2f}")
    macro("GapFortyeightLinLinf", gp.loc[48, ("linf_max", "linear")], "{:.2f}")
    cross = [L for L in GAPS if gp.loc[L, ("rmse", "linear")] < gp.loc[L, ("rmse", "spline")]]
    macro("GapCross", str(cross[0]) if cross else "none", "{}")
    summary["gap_linear_better_from"] = cross[0] if cross else None
    fig, axs = plt.subplots(1, 2, figsize=(7.2, 2.6))
    for m, c in (("spline", C_SPL), ("linear", C_LIN)):
        d = gap[gap.method == m]
        axs[0].plot(d.gap_h, d.rmse, "o-", color=c, ms=3, label=m)
        axs[1].plot(d.gap_h, d.linf_p95, "o-", color=c, ms=3, label=m)
    for ax, lab in zip(axs, ("RMSE [µg/m³]", "$L_\\infty$, 95th percentile [µg/m³]")):
        ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xticks(GAPS); ax.set_xticklabels(GAPS)
        ax.set_xlabel("contiguous gap length [h]"); ax.set_ylabel(lab)
    axs[0].legend(frameon=False)
    fig.suptitle(f"Gap-length sensitivity ({N_GAP_REP} random gap positions per length)")
    savefig(fig, "fig04_gap_sensitivity")

    # ---------- 5. Noise sensitivity -----------------------------------------
    rows = []
    for sg in SIGMAS:
        acc = {"spline": [], "linear": []}
        for r in range(N_REP):
            hide = random_hide(n, BASE_FRAC, rng)
            keep = np.setdiff1d(np.arange(n), hide)
            yn = y.copy()
            yn[keep] = y[keep] + sg * rng.standard_normal(len(keep))  # perturb a COPY of retained data
            for m in acc:
                acc[m].append(errors(reconstruct(t, yn, hide, method=m), y[hide]))
        for m in acc:
            rows.append({"sigma": sg, "method": m, **{k: float(np.mean([e[k] for e in acc[m]])) for k in ("rmse", "linf")}})
    noise = pd.DataFrame(rows)
    noise.to_csv(RES / "noise_sensitivity.csv", index=False)
    npv = noise.pivot(index="sigma", columns="method")
    table("tab_noise.tex", [r"$\sigma$ [µg/m³]", "Spline RMSE", r"Spline $L_\infty$", "Linear RMSE", r"Linear $L_\infty$"],
          [[f"{s:g}", f"{npv.loc[s, ('rmse','spline')]:.4f}", f"{npv.loc[s, ('linf','spline')]:.4f}",
            f"{npv.loc[s, ('rmse','linear')]:.4f}", f"{npv.loc[s, ('linf','linear')]:.4f}"] for s in SIGMAS], "rcccc")
    amp_s = npv.loc[1.0, ("rmse", "spline")] / 1.0
    amp_l = npv.loc[1.0, ("rmse", "linear")] / 1.0
    macro("NoiseOneSplRMSE", npv.loc[1.0, ("rmse", "spline")], "{:.3f}")
    macro("NoiseOneLinRMSE", npv.loc[1.0, ("rmse", "linear")], "{:.3f}")
    macro("NoiseAmpSpl", amp_s, "{:.2f}"); macro("NoiseAmpLin", amp_l, "{:.2f}")
    crossn = [s for s in SIGMAS if npv.loc[s, ("rmse", "linear")] < npv.loc[s, ("rmse", "spline")]]
    macro("NoiseCross", f"{crossn[0]:g}" if crossn else "none", "{}")
    fig, ax = plt.subplots(figsize=(4.2, 2.8))
    for m, c in (("spline", C_SPL), ("linear", C_LIN)):
        d = noise[noise.method == m]
        ax.plot(d.sigma[d.sigma > 0], d.rmse[d.sigma > 0], "o-", color=c, ms=3, label=m)
        ax.axhline(d.rmse[d.sigma == 0].iloc[0], color=c, lw=0.7, ls=":")
    ss = np.array([s for s in SIGMAS if s > 0])
    ax.plot(ss, ss, color="#999999", lw=0.8, ls="--", label="$y=\\sigma$")
    ax.set_xscale("log"); ax.set_yscale("log"); ax.legend(frameon=False, fontsize=7)
    ax.set_xlabel("added noise $\\sigma$ [µg/m³]"); ax.set_ylabel("RMSE at hidden hours [µg/m³]")
    ax.set_title("Noise sensitivity (10 % hidden; dotted = no noise)")
    savefig(fig, "fig05_noise_sensitivity")

    # ---------- 6. float32 vs float64 ----------------------------------------
    S64 = NaturalCubicSpline(t, y, dtype=np.float64)
    S32 = NaturalCubicSpline(t, y, dtype=np.float32)
    xf = np.linspace(t[0], t[-1], 10 * (n - 1) + 1)
    d = np.abs(S32(xf.astype(np.float32)).astype(np.float64) - S64(xf))
    rel = d / np.abs(S64(xf))
    dM = np.max(np.abs(S32.M.astype(np.float64) - S64.M))
    macro("PrecMaxAbs", d.max(), "{:.2e}"); macro("PrecMaxRel", rel.max(), "{:.2e}")
    macro("PrecMeanAbs", d.mean(), "{:.2e}"); macro("PrecMdiff", dM, "{:.2e}")
    macro("EpsSingle", float(np.finfo(np.float32).eps), "{:.2e}")
    macro("EpsDouble", float(np.finfo(np.float64).eps), "{:.2e}")
    pr = {"spline64": [], "spline32": []}
    prng = np.random.default_rng(SEED + 7)
    for r in range(N_REP):
        hide = random_hide(n, BASE_FRAC, prng)
        pr["spline64"].append(errors(reconstruct(t, y, hide, np.float64), y[hide]))
        pr["spline32"].append(errors(reconstruct(t, y, hide, np.float32), y[hide]))
    p64 = {k: float(np.mean([e[k] for e in pr["spline64"]])) for k in ("rmse", "linf")}
    p32 = {k: float(np.mean([e[k] for e in pr["spline32"]])) for k in ("rmse", "linf")}
    macro("PrecRMSEsixfour", p64["rmse"], "{:.6f}"); macro("PrecRMSEthreetwo", p32["rmse"], "{:.6f}")
    macro("PrecRMSEdiff", abs(p32["rmse"] - p64["rmse"]), "{:.1e}")
    # timing
    tm = {}
    for dt_ in (np.float32, np.float64):
        tt = time.perf_counter()
        for _ in range(5):
            NaturalCubicSpline(t, y, dtype=dt_)
        tm[np.dtype(dt_).name] = (time.perf_counter() - tt) / 5
    summary["precision"] = {"max_abs": float(d.max()), "max_rel": float(rel.max()), "M_maxdiff": float(dM),
                            "hidden_rmse_f64": p64, "hidden_rmse_f32": p32, "build_time_s": tm}
    table("tab_precision.tex", ["Quantity", "Value"],
          [[r"machine $\varepsilon$ float32 / float64", f"{np.finfo(np.float32).eps:.2e} / {np.finfo(np.float64).eps:.2e}"],
           [r"$\max|S_{32}-S_{64}|$ on fine grid [µg/m³]", f"{d.max():.2e}"],
           [r"max relative difference", f"{rel.max():.2e}"],
           [r"$\max|M_{32}-M_{64}|$ (second derivatives)", f"{dM:.2e}"],
           [r"$\kappa_2(T)$ of spline system", f"{cond:.3f}"],
           ["hidden-hour RMSE, float64", f"{p64['rmse']:.6f}"],
           ["hidden-hour RMSE, float32", f"{p32['rmse']:.6f}"]], "lc")
    fig, ax = plt.subplots(figsize=(7.2, 2.2))
    ax.semilogy(ts.iloc[0] + pd.to_timedelta(xf, unit="h"), np.maximum(d, 1e-12), color=C_SPL, lw=0.4)
    ax.axhline(np.finfo(np.float32).eps * y.max(), color="#b03030", ls="--", lw=0.8, label="$\\varepsilon_{32}\\cdot\\max y$")
    ax.set_ylabel("$|S_{32}-S_{64}|$ [µg/m³]"); ax.legend(frameon=False, fontsize=7)
    ax.set_title("float32 vs float64 natural cubic spline on the full series")
    savefig(fig, "fig06_precision")

    # ---------- 7. Numerical differentiation ---------------------------------
    dS = S(t, deriv=1)
    cen = np.full(n, np.nan); cen[1:-1] = (y[2:] - y[:-2]) / 2
    fwd = np.full(n, np.nan); fwd[:-1] = y[1:] - y[:-1]
    inner = slice(1, n - 1)
    macro("DerivMax", np.max(np.abs(dS)), "{:.3f}")
    imd = int(np.argmax(dS)); imn = int(np.argmin(dS))
    macro("DerivMaxUp", dS[imd], "{:.3f}"); macro("DerivMaxUpTime", ts.iloc[imd].strftime("%-d %b %H:%M"), "{}")
    macro("DerivMaxDown", dS[imn], "{:.3f}"); macro("DerivMaxDownTime", ts.iloc[imn].strftime("%-d %b %H:%M"), "{}")
    macro("DerivCenDiff", np.sqrt(np.nanmean((cen[inner] - dS[inner]) ** 2)), "{:.4f}")
    macro("DerivFwdDiff", np.sqrt(np.nanmean((fwd[inner] - dS[inner]) ** 2)), "{:.4f}")
    # step-size study on the spline itself (analytic derivative known)
    xe = t[100:-100:7] + 0.5  # midpoints between knots
    exact = S(xe, deriv=1)
    rows = []
    for dt_ in (np.float64, np.float32):
        Sd = S64 if dt_ is np.float64 else S32
        ex = Sd(xe.astype(dt_), deriv=1).astype(float)
        for h in STEPS:
            xh = xe.astype(dt_)
            hh = dt_(h)
            f_p = Sd(xh + hh).astype(float); f_m = Sd(xh - hh).astype(float); f0 = Sd(xh).astype(float)
            h_eff = ((xh + hh).astype(float) - xh.astype(float))  # actual representable step
            h_eff_c = ((xh + hh).astype(float) - (xh - hh).astype(float)) / 2
            with np.errstate(divide="ignore", invalid="ignore"):
                fw = np.where(h_eff > 0, (f_p - f0) / h_eff, np.nan)
                ce = np.where(h_eff_c > 0, (f_p - f_m) / (2 * h_eff_c), np.nan)
                fwn = (f_p - f0) / h; cen_n = (f_p - f_m) / (2 * h)
            rows.append({"dtype": np.dtype(dt_).name, "h": h,
                         "fwd_err": float(np.nanmax(np.abs(fwn - ex))) if np.all(np.isfinite(fwn)) else np.nan,
                         "cen_err": float(np.nanmax(np.abs(cen_n - ex))) if np.all(np.isfinite(cen_n)) else np.nan})
    fd = pd.DataFrame(rows)
    fd.to_csv(RES / "finite_difference_steps.csv", index=False)
    best = {}
    for (dn, col) in [("float64", "fwd_err"), ("float64", "cen_err"), ("float32", "fwd_err"), ("float32", "cen_err")]:
        sub = fd[fd.dtype == dn].dropna(subset=[col])
        b = sub.loc[sub[col].idxmin()]
        best[(dn, col)] = (b.h, b[col])
    macro("FDbestFwdSixfourH", best[("float64", "fwd_err")][0], "{:.0e}")
    macro("FDbestFwdSixfourE", best[("float64", "fwd_err")][1], "{:.1e}")
    macro("FDbestCenSixfourH", best[("float64", "cen_err")][0], "{:.0e}")
    macro("FDbestCenSixfourE", best[("float64", "cen_err")][1], "{:.1e}")
    macro("FDbestFwdThreetwoH", best[("float32", "fwd_err")][0], "{:.0e}")
    macro("FDbestFwdThreetwoE", best[("float32", "fwd_err")][1], "{:.1e}")
    macro("FDbestCenThreetwoH", best[("float32", "cen_err")][0], "{:.0e}")
    macro("FDbestCenThreetwoE", best[("float32", "cen_err")][1], "{:.1e}")
    table("tab_fd.tex", ["Precision", "Scheme", r"optimal $h$ [h]", r"min.\ max-error [µg/m³/h]"],
          [[dn, "forward" if c == "fwd_err" else "central", f"{best[(dn, c)][0]:.0e}", f"{best[(dn, c)][1]:.1e}"]
           for (dn, c) in best], "llcc")
    summary["fd_best"] = {f"{k[0]}_{k[1]}": v for k, v in best.items()}
    fig, axs = plt.subplots(1, 2, figsize=(7.2, 2.7), gridspec_kw={"width_ratios": [1.5, 1]})
    w = slice(24 * 40, 24 * 47)
    axs[0].plot(ts.iloc[w], dS[w], color=C_SPL, lw=1, label="spline $S'(t)$")
    axs[0].plot(ts.iloc[w], cen[w], ".", color=C_LIN, ms=2.5, label="central difference")
    axs[0].axhline(0, color="#999999", lw=0.6)
    axs[0].set_ylabel("dPM2.5/dt [µg/m³/h]"); axs[0].legend(frameon=False, fontsize=7)
    axs[0].xaxis.set_major_locator(mdates.DayLocator(interval=2)); axs[0].xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    for dn, ls in (("float64", "-"), ("float32", "--")):
        sub = fd[fd.dtype == dn]
        axs[1].loglog(sub.h, sub.fwd_err, ls, marker="o", ms=2.5, color=C_LIN, label=f"forward {dn}")
        axs[1].loglog(sub.h, sub.cen_err, ls, marker="s", ms=2.5, color=C_SPL, label=f"central {dn}")
    axs[1].invert_xaxis(); axs[1].set_xlabel("step $h$ [h]"); axs[1].set_ylabel("max error [µg/m³/h]")
    axs[1].legend(frameon=False, fontsize=6)
    fig.suptitle("Numerical differentiation of the reconstructed series")
    savefig(fig, "fig07_differentiation")

    # ---------- 8. K-means clustering of daily pollution regimes -------------
    s_ser = pd.Series(y, index=ts)
    d_ser = pd.Series(dS, index=ts)
    feats = pd.DataFrame({"mean": s_ser.resample("D").mean(),
                          "range": s_ser.resample("D").max() - s_ser.resample("D").min(),
                          "abs_rate": d_ser.abs().resample("D").mean()})
    feats = feats[s_ser.resample("D").count() == 24]
    mu, sd = feats.mean(), feats.std(ddof=0)
    X = ((feats - mu) / sd).to_numpy()
    krows = []
    for k in K_RANGE:
        lab, C, inertia, _ = kmeans(X, k, seed=SEED)
        sk = SkKMeans(n_clusters=k, n_init=20, random_state=SEED).fit(X)
        krows.append({"k": k, "inertia": inertia, "silhouette": silhouette(X, lab),
                      "sklearn_inertia": float(sk.inertia_), "ari_vs_sklearn": float(adjusted_rand_score(lab, sk.labels_))})
    kdf = pd.DataFrame(krows)
    kdf.to_csv(RES / "kmeans_model_selection.csv", index=False)
    kbest = int(kdf.loc[kdf.silhouette.idxmax(), "k"])
    macro("Kbest", kbest, "{:d}")
    macro("KbestSil", kdf.silhouette.max(), "{:.3f}")
    macro("KariMin", kdf.ari_vs_sklearn.min(), "{:.3f}")
    macro("Ndaysclust", len(feats), "{:d}")
    lab, C, inertia, _ = kmeans(X, kbest, seed=SEED)
    order = np.argsort(C[:, 0])  # relabel clusters by mean level: 0 = cleanest
    remap = {old: new for new, old in enumerate(order)}
    lab = np.array([remap[v] for v in lab])
    Craw = C[order] * sd.to_numpy() + mu.to_numpy()
    feats["cluster"] = lab
    feats.to_csv(RES / "kmeans_daily_regimes.csv")
    names = {2: ["baseline", "episode"], 3: ["low", "moderate", "episode"],
             4: ["clean", "moderate", "elevated", "polluted"]}.get(kbest, [f"regime {i+1}" for i in range(kbest)])
    trows = []
    for j in range(kbest):
        nd = int((lab == j).sum())
        trows.append([names[j], str(nd), f"{Craw[j,0]:.2f}", f"{Craw[j,1]:.2f}", f"{Craw[j,2]:.3f}"])
        macro(f"Clu{'ABCDEF'[j]}Days", nd, "{:d}")
        macro(f"Clu{'ABCDEF'[j]}Mean", Craw[j, 0], "{:.2f}")
    table("tab_kmeans.tex", ["Regime", "Days", r"mean [µg/m³]", r"range [µg/m³]", r"$\overline{|S'|}$ [µg/m³/h]"], trows, "lcccc")
    table("tab_kselect.tex", ["$k$", "inertia (own)", "inertia (sklearn)", "silhouette", "ARI own vs sklearn"],
          [[str(int(r.k)), f"{r.inertia:.3f}", f"{r.sklearn_inertia:.3f}", f"{r.silhouette:.3f}", f"{r.ari_vs_sklearn:.3f}"]
           for r in kdf.itertuples()], "ccccc")
    # regime stability under reconstruction: hide 30 % of hours, rebuild by spline, recluster
    aris = []
    for r in range(N_REP):
        hide = random_hide(n, 0.3, rng)
        keep = np.setdiff1d(np.arange(n), hide)
        Sr = NaturalCubicSpline(t[keep], y[keep])
        yr = y.copy(); yr[hide] = Sr(t[hide])
        sr = pd.Series(yr, index=ts); dr = pd.Series(Sr(t, deriv=1), index=ts)
        fr = pd.DataFrame({"mean": sr.resample("D").mean(), "range": sr.resample("D").max() - sr.resample("D").min(),
                           "abs_rate": dr.abs().resample("D").mean()}).loc[feats.index]
        Xr = ((fr - mu) / sd).to_numpy()
        labr = (((Xr[:, None, :] - C[order][None]) ** 2).sum(-1)).argmin(1)
        aris.append(adjusted_rand_score(lab, labr))
    macro("ReconARI", float(np.mean(aris)), "{:.3f}"); macro("ReconARImin", float(np.min(aris)), "{:.3f}")
    summary["kmeans"] = {"k_best": kbest, "selection": krows, "recon_ari_mean": float(np.mean(aris))}
    pal = ["#2a9d6f", "#e9c46a", "#d9822b", "#b03030", "#6a4c93", "#264653"]
    fig, axs = plt.subplots(1, 3, figsize=(7.2, 2.4))
    axs[0].plot(kdf.k, kdf.inertia, "o-", color=C_SPL, ms=3); axs[0].set_xlabel("$k$"); axs[0].set_ylabel("inertia")
    axs[1].plot(kdf.k, kdf.silhouette, "o-", color=C_ACC, ms=3); axs[1].set_xlabel("$k$"); axs[1].set_ylabel("mean silhouette")
    for j in range(kbest):
        m = lab == j
        axs[2].scatter(feats["mean"][m], feats["range"][m], s=10, color=pal[j], label=names[j])
    axs[2].set_xlabel("daily mean [µg/m³]"); axs[2].set_ylabel("daily range [µg/m³]"); axs[2].legend(frameon=False, fontsize=6)
    fig.suptitle("K-means on daily features (standardised): model selection and regimes")
    fig.tight_layout()
    savefig(fig, "fig08_kmeans_selection")
    fig, ax = plt.subplots(figsize=(7.2, 2.6))
    ax.plot(ts, y, color="#888888", lw=0.6)
    for day, j in zip(feats.index, lab):
        ax.axvspan(day, day + pd.Timedelta(days=1), color=pal[j], alpha=0.25, lw=0)
    for j in range(kbest):
        ax.plot([], [], color=pal[j], lw=6, alpha=0.5, label=f"{names[j]} ({(lab == j).sum()} d)")
    ax.set_ylabel("PM2.5 [µg/m³]"); ax.legend(frameon=False, fontsize=7, ncol=kbest, loc="upper left")
    ax.set_title("Daily pollution regimes found by k-means")
    savefig(fig, "fig09_kmeans_regimes")

    # ---------- write outputs ------------------------------------------------
    summary["runtime_s"] = time.time() - t0
    (RES / "summary.json").write_text(json.dumps(summary, indent=2, default=float))
    lines = ["% AUTO-GENERATED by src/run_experiments.py — do not edit by hand"]
    lines += [f"\\newcommand{{\\{k}}}{{{v}}}" for k, v in NUM.items()]
    (TEX / "numbers.tex").write_text("\n".join(lines) + "\n")
    (RES / "numbers.json").write_text(json.dumps(NUM, indent=2, ensure_ascii=False))
    print(json.dumps(NUM, indent=1, ensure_ascii=False))
    print(f"done in {time.time() - t0:.1f} s")


if __name__ == "__main__":
    main()
