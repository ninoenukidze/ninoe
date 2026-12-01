# Reconstructing Missing Air-Quality Readings in Kutaisi
### Spline Interpolation and Clustering of Pollution Regimes — Numerical Programming, Project 1 (Nino Enukidze)

This project reconstructs hidden hourly PM2.5 values at the Kutaisi air-quality station **ORN04** with a
from-scratch **natural cubic spline**. It quantifies the error against hidden real observations
(L2 / L∞), studies sensitivity to missing data, gap length, noise and floating-point precision,
analyses numerical differentiation, and finds daily pollution regimes with a from-scratch **k-means**.

## Data — real measurements only

| | |
|---|---|
| Source | Georgian National Environmental Agency (NEA), <https://air.gov.ge/> |
| Endpoint | `https://air.gov.ge/api/get_data_1hour/` (undocumented; parameters from the portal JS and `abgeo/georgia-mcp` v1.1.2 `pkg/nea/client.go`) |
| Station / pollutant | ORN04, Kutaisi (Ninoshvili St. × Aghmashenebeli Ave., urban background) / PM2.5, µg/m³ |
| Period | 2026-10-03 00:00 – 2026-12-01 23:00, Asia/Tbilisi (UTC+4), hourly |
| Records | 1440 of 1440 expected hours. No gaps, duplicates, nulls or negative values |
| Status | **Provisional** near-real-time data (the API exposes no validation flag) |
| Supplementary sources | None. The official API covered the whole period |

**Important caveats** (details in [`data/validation/VALIDATION_REPORT.md`](data/validation/VALIDATION_REPORT.md)):
* NEA publishes PM values as **running means**: the portal states 24-h means for PM10, and PM2.5 behaves identically
  (lag-1 autocorrelation 0.998, versus −0.02 for NO2 at the same station). The series is therefore very smooth, which
  makes interpolation easier than it would be for raw 1-hour concentrations.
* The hour-stamp convention (start or end of the hour) is undocumented. At download time, PM data carried a stamp one hour
  ahead of NO2.
* The daily-means endpoint `api/get_data_daily/` returned HTTP 404, so no daily cross-check was possible.

No value is invented, simulated or interpolated during data collection. The only artificial perturbation in the project
is the explicitly labelled noise-sensitivity experiment, which adds noise to a *copy* of the retained observations.

## Repository layout

```
data_collection/fetch_nea_orn04_pm25.py   download raw API responses (saved byte-for-byte, with SHA-256)
data_collection/validate_and_clean.py     validation checks -> cleaned CSV + validation report
data/raw/                                 original downloaded JSON (+ headers, metadata, probes)
data/clean/kutaisi_ORN04_pm25_hourly.csv  cleaned hourly series (local + UTC time, flags)
data/validation/                          VALIDATION_REPORT.md, validation_summary.json
src/spline.py                             natural cubic spline (Thomas algorithm), any float dtype
src/kmeans.py                             k-means++ / Lloyd, silhouette
src/run_experiments.py                    all experiments, figures, tables, LaTeX number macros
results/                                  CSV/JSON results; results/tex/ = generated tables + numbers.tex
figures/                                  fig01–fig09 (PDF + PNG)
report/report.tex, report/report.pdf      LaTeX report
presentation/slides.tex, slides.pdf       Beamer presentation
```

## Reproduce

```bash
pip install -r requirements.txt
python data_collection/fetch_nea_orn04_pm25.py   # optional: re-download (overwrites data/raw)
python data_collection/validate_and_clean.py
python src/run_experiments.py                    # ~10 s
cd report && latexmk -pdf report.tex && cd ../presentation && latexmk -pdf slides.tex
```

Every number in the report and slides is a LaTeX macro from `results/tex/numbers.tex`, which
`src/run_experiments.py` writes. No number is typed by hand.

## Key results (from `results/numbers.json`)

| Experiment | Result |
|---|---|
| Baseline, 10 % hidden (144 h, 30 masks) | spline RMSE 0.0481, L∞ 0.2234 µg/m³; linear 0.0557 / 0.2547 |
| Missing fraction 5 % → 70 % | spline RMSE 0.0501 → 0.1682 µg/m³; linear 1.12–1.32× worse |
| Gap length 1 h → 48 h | spline RMSE 0.0421 → 1.381 µg/m³ (worst 48-h gap L∞ 8.80) |
| Noise | linear beats spline from σ = 0.05 µg/m³; at σ = 1: 1.210 vs 0.722 |
| float32 vs float64 | max spline difference 6.39e-05 µg/m³; κ₂(T) = 3.000 |
| Numerical differentiation | best central FD error: float64 1.2e-09 (h=1e-05), float32 4.6e-04 (h=1e-02) |
| K-means (daily mean, range, mean \|S′\|) | k = 2 (silhouette 0.674): 55 baseline days, 5 episode days; ARI = 1.000 after reconstructing 30 % of hours |

## Note on the original project

The session repository was empty, so there was no earlier code or synthetic dataset to back up. At the author's request
the project was written from scratch on the real NEA data. No synthetic dataset is used anywhere.
