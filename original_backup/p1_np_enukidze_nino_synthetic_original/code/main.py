"""Run the complete deterministic project pipeline."""
from pathlib import Path
import sys, time
import pandas as pd
from data_generator import generate_data
from numerical_analysis import run_experiments
from visualisation import make_figures
from clustering import daily_features

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT/"data"/"kutaisi_pm25_synthetic.csv"
RESULTS = ROOT/"results"

def main():
    start = time.perf_counter()
    for folder in ["tables", "figures"]:
        (RESULTS/folder).mkdir(parents=True, exist_ok=True)
    df = generate_data(DATA)
    df.to_csv(DATA, index=False)
    result = run_experiments(df, RESULTS)
    result["features"] = daily_features(result["pred"])
    make_figures(df, result, RESULTS/"figures")
    summary = pd.DataFrame([result["main"]])
    summary.to_csv(RESULTS/"tables/run_summary.csv", index=False)
    elapsed = time.perf_counter()-start
    (RESULTS/"experiment_log.txt").write_text(
        "Dataset: synthetic hourly Kutaisi-like PM2.5, not observed station data\n"
        f"Rows: {len(df)}\nSeed: 20261201\nRuntime_seconds: {elapsed:.3f}\n"
        f"Main L2 RMSE: {result['main']['L2_RMSE_ug_m3']:.6f}\n"
        f"Main L-infinity: {result['main']['Linf_max_abs_ug_m3']:.6f}\n",
        encoding="utf-8")
    print(summary.to_string(index=False))
    print(f"Completed in {elapsed:.2f} seconds. Results: {RESULTS}")

if __name__ == "__main__":
    main()
