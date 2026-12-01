"""Generate a reproducible synthetic Kutaisi-like hourly PM2.5 time series.

IMPORTANT: These are simulated observations, not measurements from a Kutaisi
monitoring station. The data are designed for method testing only.
"""
from pathlib import Path
import numpy as np
import pandas as pd

SEED = 20261201

def generate_data(output_path: str | Path, days: int = 60) -> pd.DataFrame:
    rng = np.random.default_rng(SEED)
    n = days * 24
    t = np.arange(n, dtype=float)
    timestamps = pd.date_range("2025-01-01", periods=n, freq="h")
    hour = t % 24
    day = t / 24
    # Background, daily traffic-like cycle, slow multi-day variation.
    background = 8.5 + 1.4 * np.sin(2*np.pi*day/18.0)
    diurnal = 1.7*np.sin(2*np.pi*(hour-7)/24) + 0.8*np.sin(4*np.pi*(hour-6)/24)
    weekly = 0.9*np.cos(2*np.pi*day/7.0)
    # Distinct pollution episodes with smooth shoulders.
    episodes = np.zeros(n)
    for center, amp, width in [(8.5, 9.0, 1.1), (23.0, 6.5, 1.6),
                               (39.5, 11.0, 1.3), (51.0, 7.5, 1.8)]:
        episodes += amp*np.exp(-0.5*((day-center)/width)**2)
    noise = rng.normal(0, 0.75, n)
    pm25 = np.clip(background + diurnal + weekly + episodes + noise, 1.0, None)
    df = pd.DataFrame({"timestamp": timestamps, "pm25_ug_m3": pm25})
    df["data_status"] = "synthetic_simulation"
    return df

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="data/kutaisi_pm25_synthetic.csv")
    args = parser.parse_args()
    df = generate_data(args.output)
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.output, index=False)
    print(f"Saved {len(df)} synthetic hourly records to {args.output}")
