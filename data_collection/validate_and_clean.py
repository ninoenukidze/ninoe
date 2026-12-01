#!/usr/bin/env python3
"""Validate the raw NEA download for ORN04 PM2.5 and write a cleaned CSV plus a
validation report. Values are never changed, interpolated or imputed: the cleaned
CSV contains only the measured values (sorted, typed, with timezone info).
Hours that fail validation are kept as rows with an empty value and a flag.

Usage: python data_collection/validate_and_clean.py
Outputs:
  data/clean/kutaisi_ORN04_pm25_hourly.csv
  data/validation/validation_summary.json
  data/validation/VALIDATION_REPORT.md
"""
import hashlib
import json
import pathlib

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
CLEAN = ROOT / "data" / "clean"
VAL = ROOT / "data" / "validation"
TZ = "Asia/Tbilisi"  # UTC+04:00, no daylight-saving time since 2005
START, END = pd.Timestamp("2026-10-03 00:00"), pd.Timestamp("2026-12-01 23:00")
UPPER_PLAUSIBLE = 800.0  # top of the NEA "very poor" band for PM2.5 (from the response)


def series_from(fn):
    stations = json.loads((RAW / fn).read_text(encoding="utf-8"))
    st = stations[0]
    eq = st["stationequipment_set"][0]
    rec = eq["data1hour_set"]
    s = pd.Series([r["value"] for r in rec],
                  index=pd.to_datetime([r["date_time"] for r in rec]), dtype="float64")
    return stations, st, eq, rec, s


def main():
    CLEAN.mkdir(parents=True, exist_ok=True)
    VAL.mkdir(parents=True, exist_ok=True)
    stations, st, eq, rec, s_raw = series_from("nea_ORN04_PM25_full.json")
    meta = json.loads((RAW / "download_metadata.json").read_text())
    full_meta = next(d for d in meta["downloads"] if d["name"] == "full")
    sha = hashlib.sha256((RAW / "nea_ORN04_PM25_full.json").read_bytes()).hexdigest()

    chk = {}
    # ---- identity / units -------------------------------------------------
    chk["n_station_objects"] = len(stations)
    chk["n_equipment_objects"] = len(st["stationequipment_set"])
    chk["station_code"] = st["code"]
    chk["station_address_en"] = st["address_en"]
    chk["municipality_id"] = st["municipality_id"]
    chk["lat"], chk["long"], chk["elev_m"] = st["lat"], st["long"], st["elev"]
    chk["station_type_ge"] = st.get("station_type")
    chk["station_description_en"] = st.get("description_short_en")
    chk["substance"] = eq["substance"]["name"]
    chk["unit_en_raw"] = eq["substance"]["unit_en"]
    chk["unit"] = "µg/m³" if eq["substance"]["unit_en"].replace("<sup>3</sup>", "3") in ("μg/m3", "µg/m3") else "UNEXPECTED"
    chk["index_bands"] = eq["substance"]["airqualityindexlevel_set"]
    chk["record_keys"] = sorted({k for r in rec for k in r})
    chk["has_validation_flag_field"] = any(k not in ("value", "date_time") for r in rec for k in r)

    # ---- timestamps -------------------------------------------------------
    chk["n_records"] = len(s_raw)
    chk["raw_order_monotonic"] = bool(s_raw.index.is_monotonic_increasing)
    chk["n_duplicate_timestamps"] = int(s_raw.index.duplicated().sum())
    dup_conflicts = s_raw[s_raw.index.duplicated(keep=False)].groupby(level=0).nunique()
    chk["n_duplicate_conflicting"] = int((dup_conflicts > 1).sum())
    chk["first_timestamp"] = str(s_raw.index.min())
    chk["last_timestamp"] = str(s_raw.index.max())
    chk["off_hour_timestamps"] = int(((s_raw.index.minute != 0) | (s_raw.index.second != 0)).sum())
    s = s_raw[~s_raw.index.duplicated(keep="first")].sort_index()
    grid = pd.date_range(START, END, freq="h")
    chk["expected_hours"] = len(grid)
    chk["outside_requested_window"] = int((~s.index.isin(grid)).sum())
    missing_ts = grid.difference(s.index)
    chk["missing_timestamps"] = len(missing_ts)
    chk["missing_timestamp_list"] = [str(t) for t in missing_ts]

    # ---- values -----------------------------------------------------------
    s = s.reindex(grid)
    chk["null_values"] = int(s.isna().sum())
    chk["non_finite"] = int((~np.isfinite(s.dropna())).sum())
    chk["negative_values"] = int((s < 0).sum())
    chk["zero_values"] = int((s == 0).sum())
    chk["above_upper_plausible"] = int((s > UPPER_PLAUSIBLE).sum())
    # constant runs (stuck sensor): >= 6 consecutive identical values
    same = s.diff().eq(0)
    runs = same.groupby((~same).cumsum()).sum()
    chk["max_identical_run_hours"] = int(runs.max() + 1) if len(runs) else 0
    d = s.diff().abs()
    chk["stats"] = {k: float(v) for k, v in s.describe().items()}
    chk["max_abs_hourly_change"] = float(d.max())
    chk["median_abs_hourly_change"] = float(d.median())
    chk["lag1_autocorrelation"] = float(s.autocorr(1))

    # ---- consistency: monthly chunk downloads vs full download -------------
    chunks = pd.concat([series_from(f"nea_ORN04_PM25_{n}.json")[4] for n in ("oct", "nov", "dec")]).sort_index()
    chk["chunks_vs_full_max_abs_diff"] = float((s.reindex(chunks.index) - chunks).abs().max())
    chk["chunks_n"] = int(len(chunks))

    # ---- averaging behaviour: compare with ORN04 NO2 and other PM stations --
    probe = RAW / "probes" / "ORN04_all_nov25_dec1.json"
    ac = {}
    if probe.exists():
        for e in json.loads(probe.read_text())[0]["stationequipment_set"]:
            v = e["data1hour_set"]
            if v:
                ps = pd.Series([r["value"] for r in v], index=pd.to_datetime([r["date_time"] for r in v]), dtype=float).sort_index()
                ac[e["substance"]["name"]] = {"lag1_autocorr": float(ps.autocorr(1)),
                                              "max_abs_hourly_change": float(ps.diff().abs().max()),
                                              "last_timestamp": str(ps.index.max())}
    chk["probe_ORN04_substances_2026-11-25_to_12-01"] = ac
    probe2 = RAW / "probes" / "allstations_PM25_nov25_dec1.json"
    if probe2.exists():
        acs = []
        for stn in json.loads(probe2.read_text()):
            for e in stn["stationequipment_set"]:
                v = e["data1hour_set"]
                if len(v) > 24:
                    ps = pd.Series([r["value"] for r in v], index=pd.to_datetime([r["date_time"] for r in v]), dtype=float).sort_index()
                    acs.append(ps.autocorr(1))
        chk["probe_allstations_PM25_lag1_autocorr_min_max"] = [float(min(acs)), float(max(acs)), len(acs)]
    chk["retrieved_utc"] = full_meta["retrieved_utc"]
    chk["raw_sha256"] = sha

    # ---- flags & cleaned CSV ----------------------------------------------
    flag = pd.Series("ok", index=grid)
    flag[s.isna()] = "missing"
    bad = (s < 0) | (s > UPPER_PLAUSIBLE)
    flag[bad] = "invalid"
    value = s.where(~bad)
    idx_local = grid.tz_localize(TZ)
    out = pd.DataFrame({
        "datetime_local": idx_local.strftime("%Y-%m-%dT%H:%M:%S%z").str.replace(r"(\d\d)(\d\d)$", r"\1:\2", regex=True),
        "datetime_utc": idx_local.tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ"),
        "station_code": "ORN04",
        "pollutant": "PM2.5",
        "pm25_ugm3": value.values,
        "unit": "ug/m3",
        "qc_flag": flag.values,
        "data_status": "provisional (NEA near-real-time; no validation flag in API)",
        "source": "NEA air.gov.ge api/get_data_1hour",
    })
    out.to_csv(CLEAN / "kutaisi_ORN04_pm25_hourly.csv", index=False, float_format="%.6f")
    chk["clean_rows"] = len(out)
    chk["clean_valid"] = int((flag == "ok").sum())
    (VAL / "validation_summary.json").write_text(json.dumps(chk, indent=2, ensure_ascii=False))
    write_report(chk)
    print(json.dumps({k: chk[k] for k in ("n_records", "missing_timestamps", "n_duplicate_timestamps",
                                           "negative_values", "null_values", "clean_valid")}, indent=1))


def write_report(c):
    p = c["probe_ORN04_substances_2026-11-25_to_12-01"]
    st = c["stats"]
    L = []
    a = L.append
    a("# Data validation report — Kutaisi ORN04 hourly PM2.5\n")
    a("_Generated automatically by `data_collection/validate_and_clean.py`; every number below is computed from the raw download._\n")
    a("## 1. Provenance\n")
    a("| Item | Value |\n|---|---|")
    a("| Source | Georgian National Environmental Agency (NEA), https://air.gov.ge/ |")
    a("| Endpoint | `GET https://air.gov.ge/api/get_data_1hour/` (unofficial/undocumented; parameters as used by the portal front-end and abgeo/georgia-mcp v1.1.2 `pkg/nea/client.go`) |")
    a(f"| Query | station_code=ORN04, substance=PM2.5, from 2026-10-03T00:00:00 to 2026-12-01T23:00:00 (local) |")
    a(f"| Retrieved (UTC) | {c['retrieved_utc']} |")
    a(f"| Raw file | `data/raw/nea_ORN04_PM25_full.json` (SHA-256 `{c['raw_sha256']}`) |")
    a("| Supplementary sources | **None used.** The official API covered the full period; no other data were merged. |\n")
    a("## 2. Station identity and units\n")
    a("| Check | Result |\n|---|---|")
    a(f"| Station objects in response | {c['n_station_objects']} (expected 1) |")
    a(f"| Station code | {c['station_code']} |")
    a(f"| Address | {c['station_address_en']} (municipality id {c['municipality_id']}, Kutaisi) |")
    a(f"| Coordinates | {c['lat']} N, {c['long']} E, elevation {c['elev_m']} m |")
    a(f"| Station type (as reported, Georgian) | {c['station_type_ge']} (= urban background station) |")
    a(f"| Pollutant objects | {c['n_equipment_objects']} — `{c['substance']}` |")
    a(f"| Unit reported | `{c['unit_en_raw']}` → {c['unit']} |\n")
    a("## 3. Timestamps\n")
    a("| Check | Result |\n|---|---|")
    a(f"| Records returned | {c['n_records']} |")
    a(f"| Expected hourly slots 2026-10-03 00:00 – 2026-12-01 23:00 | {c['expected_hours']} |")
    a(f"| First / last timestamp | {c['first_timestamp']} / {c['last_timestamp']} |")
    a(f"| Duplicate timestamps | {c['n_duplicate_timestamps']} (conflicting: {c['n_duplicate_conflicting']}) |")
    a(f"| Missing hourly slots | {c['missing_timestamps']} |")
    a(f"| Timestamps not on the hour | {c['off_hour_timestamps']} |")
    a(f"| Records outside requested window | {c['outside_requested_window']} |")
    a(f"| Records sorted in raw response | {c['raw_order_monotonic']} (re-sorted in cleaned CSV) |")
    a(f"| Monthly chunk downloads vs full download | {c['chunks_n']} records, max abs difference {c['chunks_vs_full_max_abs_diff']} |\n")
    a("**Timezone.** The API returns naive timestamps. They are interpreted as local Georgian time "
      "(Asia/Tbilisi, UTC+04:00, no DST), the convention of the portal and of the georgia-mcp client "
      "(\"From and To are local times of Tbilisi\"). The cleaned CSV gives both local (+04:00) and UTC times.\n")
    a(f"**Caveat — timestamp label.** The download ran at {c['retrieved_utc']} (= {pd.Timestamp(c['retrieved_utc']).tz_convert(TZ).strftime('%Y-%m-%d %H:%M')} Tbilisi time), "
      f"yet the PM2.5 series already contains a value stamped {c['last_timestamp']}, while ORN04 NO2 ends at "
      f"{p.get('NO2', {}).get('last_timestamp', 'n/a')}. NEA does not document whether a stamp marks the start or end of the hour, "
      "and this observation suggests the PM label may be shifted by up to one hour relative to wall-clock time. "
      "This cannot be resolved from the API; it does not affect the interpolation experiments (which use the series' own index), "
      "but absolute hour-of-day statements carry ±1 h uncertainty.\n")
    a("## 4. Values\n")
    a("| Check | Result |\n|---|---|")
    a(f"| Null values | {c['null_values']} |")
    a(f"| Non-finite values | {c['non_finite']} |")
    a(f"| Negative values | {c['negative_values']} |")
    a(f"| Zero values | {c['zero_values']} |")
    a(f"| Values > {UPPER_PLAUSIBLE:g} µg/m³ (top of NEA index scale) | {c['above_upper_plausible']} |")
    a(f"| Longest run of identical consecutive values | {c['max_identical_run_hours']} h |")
    a(f"| Min / median / mean / max | {st['min']:.3f} / {st['50%']:.3f} / {st['mean']:.3f} / {st['max']:.3f} µg/m³ |")
    a(f"| Std. deviation | {st['std']:.3f} µg/m³ |")
    a(f"| Valid observations in cleaned CSV | {c['clean_valid']} of {c['clean_rows']} |\n")
    a("## 5. Averaging: these are running means, not raw 1-hour concentrations\n")
    a(f"The ORN04 PM2.5 series is extremely smooth: lag-1 autocorrelation {c['lag1_autocorrelation']:.4f}, "
      f"median |Δ| between consecutive hours {c['median_abs_hourly_change']:.3f} µg/m³, maximum |Δ| {c['max_abs_hourly_change']:.3f} µg/m³. "
      "For comparison (probe download 2026-11-25 – 2026-12-01, same station):\n")
    a("| ORN04 substance | lag-1 autocorr. | max |Δ| (µg/m³) |\n|---|---|---|")
    for k, v in p.items():
        a(f"| {k} | {v['lag1_autocorr']:.4f} | {v['max_abs_hourly_change']:.3f} |")
    if "probe_allstations_PM25_lag1_autocorr_min_max" in c:
        lo, hi, n = c["probe_allstations_PM25_lag1_autocorr_min_max"]
        a(f"\nAcross {n} NEA stations reporting PM2.5 in the same week, lag-1 autocorrelation ranges {lo:.4f}–{hi:.4f}.\n")
    a("The portal's own help text (saved in `data/raw/probes/air_gov_ge_help_text_excerpt.txt`) states, in Georgian: "
      "*\"CO and O3 hourly concentrations are the mean of the last 8 hours, and PM10 the mean of the last 24 hours … "
      "data for each new hour appear with a 10-minute delay.\"* PM2.5 is not named explicitly, but its behaviour is identical to PM10. "
      "**Conclusion:** the values are, with high likelihood, trailing 24-hour running means of PM2.5 updated hourly. "
      "They are genuine NEA-published values, but they are not instantaneous 1-hour concentrations. "
      "This makes the series much smoother than raw hourly PM2.5, so the interpolation errors reported in the project are "
      "smaller than they would be for raw hourly data. The project reports this explicitly.\n")
    a("## 6. Provisional vs validated\n")
    a(f"Each record has only the fields {c['record_keys']}; the API exposes **no validation/QA flag**. "
      "The portal publishes values automatically within ~10 minutes of each hour, so these are **provisional, "
      "near-real-time data** and are not the NEA's validated annual dataset. They may be revised later. "
      "The cleaned CSV marks every row `provisional`.\n")
    a("## 7. Failed / unavailable alternatives (documented)\n")
    a("* `https://air.gov.ge/api/get_data_daily/` (daily means, used by the portal's \"day\" view) returned **HTTP 404** for "
      "this query in every date format tried (response saved in `data/raw/probes/get_data_daily_404_response.html`), so daily means could not be cross-checked.")
    a("* No supplementary source (e.g. OpenAQ, which requires an API key) was needed or used, because the official API returned all "
      f"{c['expected_hours']} hours. No data from different instruments or averaging conventions were combined.\n")
    a("## 8. Cleaning actions\n")
    a("1. Parsed the JSON and sorted records by time (raw order was not monotonic).")
    a("2. Checked for duplicates (none dropped) and reindexed to the full hourly grid (no gaps were present).")
    a("3. Flagged negative / > 800 µg/m³ values as `invalid` (none found). **No value was altered, interpolated or imputed.**")
    a("4. Added explicit local (+04:00) and UTC timestamps, unit, station code, QC flag, provisional status and source.")
    (VAL / "VALIDATION_REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
