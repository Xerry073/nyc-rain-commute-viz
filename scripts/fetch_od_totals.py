"""Fetch full origin / destination totals (no top-N truncation), grouped by id.

Grouping by id + sum only is fast (~13 s per slice); grouping by id *and*
float lat/lon was timing out. Ids are mapped to names/coordinates later from
the pair slices in scripts/build_od.py.

Sampled at 4 months (Mar / Jun / Sep / Dec) to keep the number of heavy
Socrata scans low.

Output: data/raw/od/totals_2024_m{MM}_{am|pm}_{o|d}.json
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
PEAKS = {"am": (7, 8, 9), "pm": (17, 18, 19)}
DOWS = "('Monday','Tuesday','Wednesday','Thursday','Friday')"
MONTHS = (3, 6, 9, 12)


def fetch(params: dict, timeout: int = 120) -> list[dict]:
    url = BASE + "?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=timeout, context=CTX) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for month in MONTHS:
        for peak, hours in PEAKS.items():
            for side, col in (("o", "origin"), ("d", "destination")):
                dest = OUT / f"totals_2024_m{month:02d}_{peak}_{side}.json"
                if dest.exists() and dest.stat().st_size > 500:
                    continue
                params = {
                    "$select": f"{col}_station_complex_id AS id,"
                    f"sum(estimated_average_ridership) AS riders",
                    "$where": f"month={month} AND day_of_week IN{DOWS} "
                    f"AND hour_of_day IN({','.join(map(str, hours))})",
                    "$group": f"{col}_station_complex_id",
                    "$limit": 2000,
                }
                for attempt in range(3):
                    try:
                        t0 = time.time()
                        rows = fetch(params)
                        dest.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
                        print(f"{dest.name}: {len(rows)} in {time.time()-t0:5.1f}s", flush=True)
                        break
                    except Exception as exc:  # noqa: BLE001
                        print(f"{dest.name} attempt {attempt+1}: {type(exc).__name__} {exc}", flush=True)
                        time.sleep(8 * (attempt + 1))


if __name__ == "__main__":
    main()
