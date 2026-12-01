"""Download hourly PM2.5 for station ORN04 (Kutaisi) from the NEA air-quality portal.

The responses are saved unchanged in data/raw/. Parameters follow the portal
web page and the georgia-mcp client (pkg/nea/client.go, v1.1.2).
"""
from pathlib import Path
import datetime as dt
import hashlib
import json
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT/"data"/"raw"
URL = "https://air.gov.ge/api/get_data_1hour/"
PERIODS = {"full": ("2026-10-03T00:00:00", "2026-12-01T23:00:00"),
           "oct": ("2026-10-03T00:00:00", "2026-10-31T23:00:00"),
           "nov": ("2026-11-01T00:00:00", "2026-11-30T23:00:00"),
           "dec": ("2026-12-01T00:00:00", "2026-12-01T23:00:00")}

def download(start, end):
    query = {"from_date_time": start, "to_date_time": end, "station_code": "ORN04",
             "municipality_id": "all", "substance": "PM2.5", "last_data": "false",
             "chart": "false", "format": "json"}
    url = URL + "?" + urllib.parse.urlencode(query)
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=180) as response:
        return url, response.status, dict(response.headers), response.read()

def main():
    RAW.mkdir(parents=True, exist_ok=True)
    log = {"source": "NEA, air.gov.ge", "endpoint": URL, "station_code": "ORN04",
           "substance": "PM2.5", "downloads": []}
    for name, (start, end) in PERIODS.items():
        time_utc = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
        url, status, headers, body = download(start, end)
        (RAW/f"nea_ORN04_PM25_{name}.json").write_bytes(body)
        (RAW/f"nea_ORN04_PM25_{name}.headers.json").write_text(
            json.dumps({"status": status, "headers": headers}, indent=2))
        n = len(json.loads(body)[0]["stationequipment_set"][0]["data1hour_set"])
        log["downloads"].append({"name": name, "url": url, "http_status": status,
                                 "retrieved_utc": time_utc, "bytes": len(body),
                                 "sha256": hashlib.sha256(body).hexdigest(),
                                 "n_records": n, "file": f"nea_ORN04_PM25_{name}.json"})
        print(f"{name}: HTTP {status}, {n} hourly values")
    (RAW/"download_metadata.json").write_text(json.dumps(log, indent=2))

if __name__ == "__main__":
    main()
