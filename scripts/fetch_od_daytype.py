"""Pull complete-ish O-D tables for chosen "day types".

The O-D table has no calendar dates: each row is a (month, day_of_week, hour)
average with a representative timestamp.  So "a Monday in March" is the finest
day-level unit the data offers.

For every month we take Monday (weekday proxy) and Saturday (weekend proxy),
for the morning peak (7-9) and evening peak (17-19), and keep the top 20,000
O-D pairs by volume plus the exact slice total.  Enough to characterise the
distribution (the head is what ranks) while staying a few tens of MB.

Output: data/raw/od/daytype/od_2024_m{MM}_{mon|sat}_{am|pm}.json
        {"month", "dow", "peak", "total", "kept", "rows": [[oid, did, v], ...]}
"""
from __future__ import annotations

import json
import ssl
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "raw" / "od" / "daytype"
BASE = "https://data.ny.gov/resource/jsu2-fbtj.json"
CTX = ssl._create_unverified_context()

HOURS = {"am": "('7','8','9')", "pm": "('17','18','19')"}
DOWS = [("Monday", "mon"), ("Saturday", "sat")]
MONTHS = (3, 6, 9, 12)   # one month per season is enough to characterise day types
KEEP = 5000


def query(params: dict, timeout: int = 300, attempts: int = 4) -> list[dict]:
    url = BASE + "?" + urllib.parse.urlencode(params, safe="$,:()'")
    last = None
    for i in range(attempts):
        try:
            with urllib.request.urlopen(url, context=CTX, timeout=timeout) as resp:
                return json.load(resp)
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(2 + 3 * i)
    raise RuntimeError(f"query failed: {last}")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for month in MONTHS:
        for dow, tag in DOWS:
            for peak, hours in HOURS.items():
                path = OUT / f"od_2024_m{month:02d}_{tag}_{peak}.json"
                if path.exists():
                    print(f"skip {path.name}")
                    continue
                where = f"month='{month}' AND day_of_week='{dow}' AND hour_of_day IN{hours}"
                t0 = time.time()
                try:
                    rows = query({
                        "$select": "origin_station_complex_id,destination_station_complex_id,"
                                   "sum(estimated_average_ridership)",
                        "$where": where,
                        "$group": "origin_station_complex_id,destination_station_complex_id",
                        "$order": "sum_estimated_average_ridership DESC",
                        "$limit": str(KEEP),
                    })
                    total = query({
                        "$select": "sum(estimated_average_ridership)",
                        "$where": where,
                    })
                except Exception as exc:  # noqa: BLE001 - keep going, resume next run
                    print(f"{path.name}: FAILED ({exc}); will retry on next run")
                    continue
                tot = float(total[0]["sum_estimated_average_ridership"]) if total else 0.0
                pairs = [
                    [r["origin_station_complex_id"], r["destination_station_complex_id"],
                     round(float(r["sum_estimated_average_ridership"]), 3)]
                    for r in rows
                ]
                kept = sum(p[2] for p in pairs)
                payload = {
                    "month": month, "dow": dow, "peak": peak,
                    "total": round(tot, 2), "kept": round(kept, 2), "rows": pairs,
                }
                path.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
                print(f"{path.name}: {len(pairs)} pairs, kept {kept:,.0f}/{tot:,.0f} "
                      f"({kept / tot * 100 if tot else 0:.1f}%) in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
