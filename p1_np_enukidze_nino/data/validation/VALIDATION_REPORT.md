# Data validation report — Kutaisi ORN04 hourly PM2.5

_Generated automatically by `code/validate_data.py`; every number below is computed from the raw download._

## 1. Provenance

| Item | Value |
|---|---|
| Source | Georgian National Environmental Agency (NEA), https://air.gov.ge/ |
| Endpoint | `GET https://air.gov.ge/api/get_data_1hour/` (unofficial/undocumented; parameters as used by the portal front-end and abgeo/georgia-mcp v1.1.2 `pkg/nea/client.go`) |
| Query | station_code=ORN04, substance=PM2.5, from 2026-10-03T00:00:00 to 2026-12-01T23:00:00 (local) |
| Retrieved (UTC) | 2026-12-01T18:23:08+00:00 |
| Raw file | `data/raw/nea_ORN04_PM25_full.json` (SHA-256 `4df600c2dbda211c1e08f0152e64de088ce383c99ca4aa0c935ed63534d52f54`) |
| Supplementary sources | **None used.** The official API covered the full period; no other data were merged. |

## 2. Station identity and units

| Check | Result |
|---|---|
| Station objects in response | 1 (expected 1) |
| Station code | ORN04 |
| Address | Kutaisi-Ninoshvili Street and D.Aghmashenebeli Ave. (municipality id 52, Kutaisi) |
| Coordinates | 42.262504 N, 42.692266 E, elevation 146.0 m |
| Station type (as reported, Georgian) | ქალაქის ფონური სადგური (= urban background station) |
| Pollutant objects | 1 — `PM2.5` |
| Unit reported | `μg/m<sup>3</sup>` → µg/m³ |

## 3. Timestamps

| Check | Result |
|---|---|
| Records returned | 1440 |
| Expected hourly slots 2026-10-03 00:00 – 2026-12-01 23:00 | 1440 |
| First / last timestamp | 2026-10-03 00:00:00 / 2026-12-01 23:00:00 |
| Duplicate timestamps | 0 (conflicting: 0) |
| Missing hourly slots | 0 |
| Timestamps not on the hour | 0 |
| Records outside requested window | 0 |
| Records sorted in raw response | False (re-sorted in cleaned CSV) |
| Monthly chunk downloads vs full download | 1440 records, max abs difference 0.0 |

**Timezone.** The API returns naive timestamps. They are interpreted as local Georgian time (Asia/Tbilisi, UTC+04:00, no DST), the convention of the portal and of the georgia-mcp client ("From and To are local times of Tbilisi"). The cleaned CSV gives both local (+04:00) and UTC times.

**Caveat — timestamp label.** The download ran at 2026-12-01T18:23:08+00:00 (= 2026-12-01 22:23 Tbilisi time), yet the PM2.5 series already contains a value stamped 2026-12-01 23:00:00, while ORN04 NO2 ends at 2026-12-01 22:00:00. NEA does not document whether a stamp marks the start or end of the hour, and this observation suggests the PM label may be shifted by up to one hour relative to wall-clock time. This cannot be resolved from the API; it does not affect the interpolation experiments (which use the series' own index), but absolute hour-of-day statements carry ±1 h uncertainty.

## 4. Values

| Check | Result |
|---|---|
| Null values | 0 |
| Non-finite values | 0 |
| Negative values | 0 |
| Zero values | 0 |
| Values > 800 µg/m³ (top of NEA index scale) | 0 |
| Longest run of identical consecutive values | 1 h |
| Min / median / mean / max | 0.801 / 5.402 / 6.055 / 22.239 µg/m³ |
| Std. deviation | 2.953 µg/m³ |
| Valid observations in cleaned CSV | 1440 of 1440 |

## 5. Averaging: these are running means, not raw 1-hour concentrations

The ORN04 PM2.5 series is extremely smooth: lag-1 autocorrelation 0.9978, median |Δ| between consecutive hours 0.084 µg/m³, maximum |Δ| 1.231 µg/m³. For comparison (probe download 2026-11-25 – 2026-12-01, same station):

| ORN04 substance | lag-1 autocorr. | max |Δ| (µg/m³) |
|---|---|---|
| PM10 | 0.9977 | 2.184 |
| PM2.5 | 0.9978 | 1.231 |
| NO2 | -0.0188 | 0.282 |

Across 18 NEA stations reporting PM2.5 in the same week, lag-1 autocorrelation ranges 0.9929–0.9989.

The portal's own help text (saved in `data/raw/probes/air_gov_ge_help_text_excerpt.txt`) states, in Georgian: *"CO and O3 hourly concentrations are the mean of the last 8 hours, and PM10 the mean of the last 24 hours … data for each new hour appear with a 10-minute delay."* PM2.5 is not named explicitly, but its behaviour is identical to PM10. **Conclusion:** the values are, with high likelihood, trailing 24-hour running means of PM2.5 updated hourly. They are genuine NEA-published values, but they are not instantaneous 1-hour concentrations. This makes the series much smoother than raw hourly PM2.5, so the interpolation errors reported in the project are smaller than they would be for raw hourly data. The project reports this explicitly.

## 6. Provisional vs validated

Each record has only the fields ['date_time', 'value']; the API exposes **no validation/QA flag**. The portal publishes values automatically within ~10 minutes of each hour, so these are **provisional, near-real-time data** and are not the NEA's validated annual dataset. They may be revised later. The cleaned CSV marks every row `provisional`.

## 7. Failed / unavailable alternatives (documented)

* `https://air.gov.ge/api/get_data_daily/` (daily means, used by the portal's "day" view) returned **HTTP 404** for this query in every date format tried (response saved in `data/raw/probes/get_data_daily_404_response.html`), so daily means could not be cross-checked.
* No supplementary source (e.g. OpenAQ, which requires an API key) was needed or used, because the official API returned all 1440 hours. No data from different instruments or averaging conventions were combined.

## 8. Cleaning actions

1. Parsed the JSON and sorted records by time (raw order was not monotonic).
2. Checked for duplicates (none dropped) and reindexed to the full hourly grid (no gaps were present).
3. Flagged negative / > 800 µg/m³ values as `invalid` (none found). **No value was altered, interpolated or imputed.**
4. Wrote `data/kutaisi_pm25_orn04_nea.csv` with local (UTC+4) and UTC timestamps, value in µg/m³, station code, QC flag and provisional status.
