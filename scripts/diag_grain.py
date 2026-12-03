"""测试更细的分片：按天 / 按 3 天取「站×日」与「站×小时」，找出可行的批量粒度。"""
from __future__ import annotations

import time

from pipeline.sources import mta

CASES = [
    ("1 天 站×日", 60, {
        "$select": "station_complex_id, date_trunc_ymd(transit_timestamp) as d, sum(ridership) as r, sum(transfers) as t",
        "$where": "transit_timestamp >= '2024-03-04T00:00:00' AND transit_timestamp < '2024-03-05T00:00:00' AND transit_mode = 'subway'",
        "$group": "station_complex_id, d",
        "$limit": 5000,
    }),
    ("3 天 站×日", 90, {
        "$select": "station_complex_id, date_trunc_ymd(transit_timestamp) as d, sum(ridership) as r, sum(transfers) as t",
        "$where": "transit_timestamp >= '2024-03-04T00:00:00' AND transit_timestamp < '2024-03-07T00:00:00' AND transit_mode = 'subway'",
        "$group": "station_complex_id, d",
        "$limit": 5000,
    }),
    ("1 天 站×时", 90, {
        "$select": "station_complex_id, date_extract_hh(transit_timestamp) as hh, sum(ridership) as r",
        "$where": "transit_timestamp >= '2024-03-04T00:00:00' AND transit_timestamp < '2024-03-05T00:00:00' AND transit_mode = 'subway'",
        "$group": "station_complex_id, hh",
        "$limit": 20000,
    }),
    ("1 天 站×日 无date_trunc", 60, {
        "$select": "station_complex_id, sum(ridership) as r, sum(transfers) as t",
        "$where": "transit_timestamp >= '2024-03-04T00:00:00' AND transit_timestamp < '2024-03-05T00:00:00' AND transit_mode = 'subway'",
        "$group": "station_complex_id",
        "$limit": 5000,
    }),
]

for label, timeout, params in CASES:
    t0 = time.time()
    try:
        rows = mta.api.get(timeout=timeout, retries=1, **params)
        print(f"  [OK  ] {label:<22} {len(rows):>7,} 行  {time.time() - t0:>6.1f}s")
        if rows:
            print(f"         样例 {rows[0]}")
    except Exception as e:  # noqa: BLE001
        print(f"  [FAIL] {label:<22} {type(e).__name__}: {str(e)[:70]}  {time.time() - t0:>6.1f}s")
    time.sleep(1.0)
