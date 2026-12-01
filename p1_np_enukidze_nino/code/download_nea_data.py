#!/usr/bin/env python3
"""Download hourly PM2.5 for station ORN04 (Kutaisi) from the Georgian National
Environmental Agency (NEA) air-quality portal, https://air.gov.ge/.

Endpoint (unofficial, undocumented by NEA; parameters as used by the portal's own
front-end and by abgeo/georgia-mcp v1.1.2, pkg/nea/client.go):

    GET https://air.gov.ge/api/get_data_1hour/
        ?from_date_time=YYYY-MM-DDTHH:MM:SS   (local Tbilisi time)
        &to_date_time=YYYY-MM-DDTHH:MM:SS
        &station_code=ORN04&municipality_id=all&substance=PM2.5
        &last_data=false&chart=false&format=json

The script saves the response bytes EXACTLY as received (no parsing or rewriting),
plus the response headers and a metadata file recording URL, retrieval time and
SHA-256. Nothing is interpolated, simulated or modified here.

Usage (from the project root):  python code/download_nea_data.py
"""
import argparse
import datetime as dt
import hashlib
import json
import pathlib
import urllib.parse
import urllib.request

BASE = "https://air.gov.ge/api/get_data_1hour/"
STATION = "ORN04"
SUBSTANCE = "PM2.5"
# Requested study period (local Tbilisi time, inclusive hours)
WINDOWS = {
    "full": ("2026-10-03T00:00:00", "2026-12-01T23:00:00"),
    # Monthly chunks, downloaded independently as a consistency check
    "oct": ("2026-10-03T00:00:00", "2026-10-31T23:00:00"),
    "nov": ("2026-11-01T00:00:00", "2026-11-30T23:00:00"),
    "dec": ("2026-12-01T00:00:00", "2026-12-01T23:00:00"),
}


def fetch(frm: str, to: str):
    params = {
        "from_date_time": frm,
        "to_date_time": to,
        "station_code": STATION,
        "municipality_id": "all",
        "substance": SUBSTANCE,
        "last_data": "false",
        "chart": "false",
        "format": "json",
    }
    url = BASE + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"Accept": "application/json",
                                               "User-Agent": "university-np-project/1.0"})
    with urllib.request.urlopen(req, timeout=180) as r:
        body = r.read()
        return url, r.status, dict(r.headers), body


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(pathlib.Path(__file__).resolve().parents[1] / "data" / "raw"))
    a = ap.parse_args()
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    meta = {"source": "Georgian National Environmental Agency (NEA), air.gov.ge",
            "endpoint": BASE, "station_code": STATION, "substance": SUBSTANCE,
            "downloads": []}
    for name, (frm, to) in WINDOWS.items():
        retrieved = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
        url, status, headers, body = fetch(frm, to)
        fn = out / f"nea_ORN04_PM25_{name}.json"
        fn.write_bytes(body)
        (out / f"nea_ORN04_PM25_{name}.headers.json").write_text(
            json.dumps({"status": status, "headers": headers}, indent=2))
        n = len(json.loads(body)[0]["stationequipment_set"][0]["data1hour_set"])
        meta["downloads"].append({"name": name, "url": url, "http_status": status,
                                  "retrieved_utc": retrieved, "bytes": len(body),
                                  "sha256": hashlib.sha256(body).hexdigest(),
                                  "n_records": n, "file": fn.name})
        print(f"{name}: HTTP {status}, {len(body)} bytes, {n} hourly records -> {fn}")
    (out / "download_metadata.json").write_text(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
