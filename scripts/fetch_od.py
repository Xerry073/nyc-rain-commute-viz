"""Fetch 2024 weekday peak O-D pair aggregates from data.ny.gov (Socrata).

One request per (month, peak) slice, aggregated server-side, ordered by volume.
Output: data/raw/od/od_2024_m{MM}_{am|pm}.json

Requires outbound HTTPS. In this workspace the system python has no working
certificate chain, so we use an unverified SSL context (the endpoint is public
data, no credentials involved).
"""

from __future__ import annotations

import json
import ssl
import time
import urllib.parse
import urllib.request
from pathlib import Path

BASE = "https://data.ny.gov/resource/jsu2-fbtj.json"
OUT = Path(__file__).resolve().parents[1] / "data" / "raw" / "od"
CTX = ssl._create_unverified_context()

SELECT = (
    "origin_station_complex_id,origin_station_complex_name,"
    "origin_latitude,origin_longitude,"
    "destination_station_complex_id,destination_station_complex_name,"
    "destination_latitude,destination_longitude,"
    "sum(estimated_average_ridership) AS riders"
)
GROUP = (
    "origin_station_complex_id,origin_station_complex_name,"
    "origin_latitude,origin_longitude,"
    "destination_station_complex_id,destination_station_complex_name,"
    "destination_latitude,destination_longitude"
)
PEAKS = {"am": (7, 8, 9), "pm": (17, 18, 19)}
DOWS = "('Monday','Tuesday','Wednesday','Thursday','Friday')"


def fetch(params: dict, timeout: int = 300) -> list[dict]:
    url = BASE + "?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=timeout, context=CTX) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_slice(month: int, peak: str, limit: int = 1200) -> list[dict]:
    hours = PEAKS[peak]
    where = (
        f"month={month} AND day_of_week IN{DOWS} "
        f"AND hour_of_day IN({','.join(map(str, hours))})"
    )
    params = {
        "$select": SELECT,
        "$where": where,
        "$group": GROUP,
        "$order": "riders DESC",
        "$limit": limit,
    }
    for attempt in range(3):
        try:
            t0 = time.time()
            rows = fetch(params)
            print(f"  m{month:02d} {peak}: {len(rows)} rows in {time.time()-t0:5.1f}s", flush=True)
            return rows
        except Exception as exc:  # noqa: BLE001
            print(f"  m{month:02d} {peak} attempt {attempt+1} failed: {exc}", flush=True)
            time.sleep(5 * (attempt + 1))
    return []


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for month in range(1, 13):
        for peak in ("am", "pm"):
            dest = OUT / f"od_2024_m{month:02d}_{peak}.json"
            if dest.exists() and dest.stat().st_size > 1000:
                print(f"skip {dest.name}")
                continue
            rows = fetch_slice(month, peak)
            if rows:
                dest.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    files = sorted(OUT.glob("*.json"))
    print(f"done: {len(files)} slice files")


if __name__ == "__main__":
    main()
