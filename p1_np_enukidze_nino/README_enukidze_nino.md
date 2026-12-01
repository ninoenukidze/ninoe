# Numerical Programming Project 1
## Reconstructing Missing Air-Quality Readings in Kutaisi

**Student:** Nino Enukidze  
**Dataset status:** Real hourly PM2.5 measurements from the Georgian National Environmental Agency (NEA), station ORN04 (Kutaisi), 3 October – 1 December 2026. Provisional data.

## 1. Data
The data come from the official air-quality portal https://air.gov.ge/ (data service `https://air.gov.ge/api/get_data_1hour/`).
- Station: ORN04, Kutaisi (Ninoshvili St. / D. Aghmashenebeli Ave.), urban background station
- Pollutant: PM2.5, unit µg/m³, hourly, local Georgian time (UTC+4)
- Period: 2026-10-03 00:00 to 2026-12-01 23:00, 1,440 hourly values
- `code/download_nea_data.py` downloads the data and saves the original responses unchanged in `data/raw/`
- `code/validate_data.py` checks the data and writes `data/kutaisi_pm25_orn04_nea.csv` and `data/validation/VALIDATION_REPORT.md`

Validation result: all 1,440 hours present, no duplicates, no missing or invalid values, so no values were removed, filled in or changed.

Things to keep in mind:
- The values are **provisional**: NEA publishes them automatically and the data service has no quality flag, so they may still be corrected.
- The series is very smooth. The portal says PM10 values are averages over the last 24 hours, and PM2.5 behaves the same way, so the values are most likely **24-hour running means**. This makes interpolation easier than for raw one-hour readings.
- The original synthetic version of this project is kept unchanged in `../original_backup/` (repository only). It is not used anywhere.

## 2. Methods
- Natural cubic spline interpolation, implemented with a Thomas tridiagonal solver.
- K-means clustering of daily mean, maximum, and standard deviation.
- Supporting concepts: L2 and L-infinity norms, function approximation, numerical differentiation, and float32/float64 arithmetic.

## 3. Environment
Tested with Python 3.13 (the synthetic version was tested with 3.11). Install:
```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux:
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Run from the project root:
```bash
python code/download_nea_data.py   # optional: download the data again (needs internet)
python code/validate_data.py       # checks the raw data, writes the cleaned CSV
python code/main.py                # all experiments, tables, figures
```

## 4. Expected outputs
`code/main.py` reads `data/kutaisi_pm25_orn04_nea.csv`, then writes:
- `results/tables/main_error_metrics.csv`
- `results/tables/missing_rate_sensitivity.csv`
- `results/tables/noise_sensitivity.csv`
- `results/tables/gap_length_sensitivity.csv`
- `results/tables/precision_comparison.csv`
- `results/tables/clustering_metrics.csv`
- `results/tables/reconstruction_series.csv`
- `results/tables/numerical_derivative.csv`
- eight PNG figures in `results/figures/`
- `results/experiment_log.txt`
- `results/report_values.tex` (all numbers and tables used by the report and slides)

All report and slide numbers are read from `results/report_values.tex`, which `code/main.py` writes, so they always match the last run. Random seeds are fixed.

## 5. Runtime
The included run completed in approximately 1.3 seconds in the creation environment. Runtime depends on hardware and installed library versions; the code is designed to remain well below 10 minutes on a normal laptop.

## 6. LaTeX compilation
From `report/`:
```bash
pdflatex p1_np_enukidze_nino_report.tex
pdflatex p1_np_enukidze_nino_report.tex
```
From `presentation/`:
```bash
pdflatex p1_np_enukidze_nino_presentation.tex
pdflatex p1_np_enukidze_nino_presentation.tex
```
The report and presentation figures are referenced from `../results/figures/`.

## 7. Changes from the synthetic version
- `data_generator.py` and the synthetic CSV were removed; `main.py` now loads the real NEA data.
- Added `download_nea_data.py` and `validate_data.py`.
- Hidden test points never include the first or last hour, so the spline never extrapolates.
- Missing-fraction results are averaged over 10 random masks, and each gap length is tested at 10 positions, because single runs depended strongly on where the gaps fell.
- `main.py` writes `results/report_values.tex`, so the report and slides use the computed numbers directly.

## 8. Academic transparency
The AI Usage and Transparency sections in the report and slides are templates. Edit them to accurately describe the tools and assistance you actually used, what you personally checked, and any limitations you identified. Do not submit unverified claims.
