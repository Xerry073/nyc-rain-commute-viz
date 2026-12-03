"""诊断 MTA 聚合：区分「查询本身太重」还是「被限流」。"""
from __future__ import annotations

import time

from pipeline.sources import mta

CASES = [
    ("A 一周 站×日", 90, {
        "$select": "station_complex_id, date_trunc_ymd(transit_timestamp) as d, sum(ridership) as r",
        "$where": "transit_timestamp >= '2024-03-04T00:00:00' AND transit_timestamp < '2024-03-11T00:00:00' AND transit_mode = 'subway'",
        "$group": "station_complex_id, d",
        "$limit": 10000,
    }),
    ("B 一月 全网×时", 90, {
        "$select": "date_trunc_ymd(transit_timestamp) as d, date_extract_hh(transit_timestamp) as hh, sum(ridership) as r",
        "$where": "transit_timestamp >= '2024-03-01T00:00:00' AND transit_timestamp < '2024-04-01T00:00:00' AND transit_mode = 'subway'",
        "$group": "d, hh",
        "$limit": 5000,
    }),
    ("C 半月 站×日", 150, {
        "$select": "station_complex_id, date_trunc_ymd(transit_timestamp) as d, sum(ridership) as r, sum(transfers) as t",
        "$where": "transit_timestamp >= '2024-03-01T00:00:00' AND transit_timestamp < '2024-03-16T00:00:00' AND transit_mode = 'subway'",
        "$group": "station_complex_id, d",
        "$limit": 20000,
    }),
    ("D 一天 明细计数", 60, {
        "$select": "count(*) as n",
        "$where": "transit_timestamp >= '2024-03-04T00:00:00' AND transit_timestamp < '2024-03-05T00:00:00' AND transit_mode = 'subway'",
    }),
]

for label, timeout, params in CASES:
    t0 = time.time()
    try:
        rows = mta.api.get(timeout=timeout, retries=1, **params)
        print(f"  [OK  ] {label:<16} {len(rows):>7,} 行  {time.time() - t0:>6.1f}s")
    except Exception as e:  # noqa: BLE001
        msg = str(e)[:110]
        print(f"  [FAIL] {label:<16} {type(e).__name__}: {msg}  {time.time() - t0:>6.1f}s")
    time.sleep(1.0)
