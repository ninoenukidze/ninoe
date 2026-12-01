# Numerical Programming Project 1
## Reconstructing Missing Air-Quality Readings in Kutaisi

**Student:** Nino Enukidze  
**Dataset status:** Real hourly PM2.5 measurements, NEA station ORN04 (Kutaisi), 3 October – 1 December 2026. Provisional data.

## 1. Data
Source: Georgian National Environmental Agency (NEA), https://air.gov.ge/, data service `https://air.gov.ge/api/get_data_1hour/`.
- Station ORN04, Kutaisi (Ninoshvili St. / D. Aghmashenebeli Ave.), urban background station
- PM2.5 in µg/m³, hourly, local time (UTC+4), 1,440 values
- `code/download_nea_data.py` saves the original responses in `data/raw/`
- `code/validate_data.py` writes `data/kutaisi_pm25_orn04_nea.csv` and `data/validation/VALIDATION_REPORT.md`

All 1,440 hours are present and valid; no value was removed, changed or filled in.

Data limitations:
- The values are provisional and have no quality flag.
- The series is very smooth. The portal states that PM10 values are 24-hour means, and PM2.5 behaves the same way, so the values are most likely 24-hour running means. This makes interpolation easier than for raw one-hour readings.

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
- `results/report_values.tex`

All report and slide numbers are read from `results/report_values.tex`. Random seeds are fixed.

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
- The synthetic generator was replaced by the NEA data (`download_nea_data.py`, `validate_data.py`).
- The first and last hour are never hidden, so there is no extrapolation.
- Missing-fraction results are averaged over 10 masks, and each gap length is tested at 10 positions.
- `main.py` writes the report numbers to `results/report_values.tex`.

## 8. Academic transparency
The AI Usage and Transparency sections of the report and slides list the AI tools used (ChatGPT for the first version, Claude for the update to real data), the tasks they helped with, and my own checks.
