"""第五轮：测量 Socrata 聚合耗时，抽取站点元数据，确定抓取策略。"""
from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

UA = {"User-Agent": "Mozilla/5.0 (compatible; course-project/1.0)"}
DS = "wujg-7c2s"  # 2020-2024


def q(**params):
    url = f"https://data.ny.gov/resource/{DS}.json?" + urllib.parse.urlencode(params)
    t0 = time.time()
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=180) as r:
        body = r.read()
    return json.loads(body), time.time() - t0


def section(t):
    print("\n" + "=" * 74)
    print(f" {t}")
    print("=" * 74)


section("1. 站点元数据（取单日明细，本地去重 —— 避免全表 GROUP BY）")
try:
    rows, dt = q(**{
        "$select": "station_complex_id, station_complex, borough, latitude, longitude",
        "$where": "transit_timestamp >= '2024-06-03T00:00:00' AND transit_timestamp < '2024-06-04T00:00:00'",
        "$limit": 20000,
    })
    seen = {}
    for r in rows:
        seen.setdefault(r["station_complex_id"], r)
    print(f"   {len(rows)} 行 → 去重 {len(seen)} 个 station_complex_id，耗时 {dt:.1f}s")
    for k, v in list(seen.items())[:5]:
        print(f"     {k:<12} {v['station_complex'][:40]:<42} {v.get('borough'):<12} {v.get('latitude')}, {v.get('longitude')}")
    Path("data/raw/mta_stations.json").write_text(json.dumps(list(seen.values()), ensure_ascii=False), encoding="utf-8")
    print("   已存 data/raw/mta_stations.json")
except Exception as e:  # noqa: BLE001
    print(f"   [FAIL] {type(e).__name__}: {str(e)[:140]}")


section("2. 单月 station×date 聚合耗时（决定是否要按月分批）")
try:
    rows, dt = q(**{
        "$select": "station_complex_id, date_trunc_ymd(transit_timestamp) as d, sum(ridership) as r",
        "$where": "transit_timestamp >= '2024-03-01T00:00:00' AND transit_timestamp < '2024-04-01T00:00:00'",
        "$group": "station_complex_id, d",
        "$limit": 40000,
    })
    print(f"   返回 {len(rows):,} 行，耗时 {dt:.1f}s")
    print(f"   样例：{rows[:3]}")
except Exception as e:  # noqa: BLE001
    print(f"   [FAIL] {type(e).__name__}: {str(e)[:140]}")


section("3. 单月 全网×日期×小时 聚合耗时（天气弹性用，粒度更细）")
try:
    rows, dt = q(**{
        "$select": "date_trunc_ymd(transit_timestamp) as d, date_extract_hh(transit_timestamp) as hh, sum(ridership) as r",
        "$where": "transit_timestamp >= '2024-03-01T00:00:00' AND transit_timestamp < '2024-04-01T00:00:00'",
        "$group": "d, hh",
        "$limit": 40000,
    })
    print(f"   返回 {len(rows):,} 行，耗时 {dt:.1f}s")
    print(f"   样例：{rows[:3]}")
except Exception as e:  # noqa: BLE001
    print(f"   [FAIL] {type(e).__name__}: {str(e)[:140]}")


section("4. 单日明细体量（判断是否需要分页）")
try:
    rows, dt = q(**{
        "$select": "count(*) as n",
        "$where": "transit_timestamp >= '2024-06-03T00:00:00' AND transit_timestamp < '2024-06-04T00:00:00'",
    })
    print(f"   2024-06-03 行数：{rows}  耗时 {dt:.1f}s")
except Exception as e:  # noqa: BLE001
    print(f"   [FAIL] {type(e).__name__}: {str(e)[:140]}")


section("5. 客流字段的口径确认（payment_method / fare_class 是否重复计数）")
try:
    rows, dt = q(**{
        "$select": "payment_method, fare_class_category, sum(ridership) as r, count(*) as n",
        "$where": "transit_timestamp >= '2024-06-03T06:00:00' AND transit_timestamp < '2024-06-03T07:00:00'",
        "$group": "payment_method, fare_class_category",
        "$limit": 50,
    })
    print(f"   同一小时的不同口径组合数 = {len(rows)}（若>1 说明 sum 需按组合累加）")
    for r in rows[:8]:
        print(f"     {r.get('payment_method'):<12} {r.get('fare_class_category')[:34]:<36} r={r.get('r')} n={r.get('n')}")
except Exception as e:  # noqa: BLE001
    print(f"   [FAIL] {type(e).__name__}: {str(e)[:140]}")
