"""验证 MTA 抽取层：先用一个月跑通，看耗时与返回量，再决定是否全量 12 个月。"""
from __future__ import annotations

import time

from pipeline.sources import mta

Y, M = 2024, 3


def t(label, fn):
    t0 = time.time()
    try:
        rows = fn()
        dt = time.time() - t0
        print(f"  [OK] {label:<26} {len(rows):>7,} 行  {dt:>6.1f}s")
        if rows:
            print(f"       样例: {rows[0]}")
        return rows
    except Exception as e:  # noqa: BLE001
        print(f"  [!!] {label:<26} {type(e).__name__}: {str(e)[:140]}")
        return None


print("=" * 76)
print(f" MTA 抽取层冒烟测试  ({Y}-{M:02d})")
print("=" * 76)

print("\n[0] 原始体量")
try:
    t0 = time.time()
    c = mta.count_rows(Y, M)
    print(f"  {c}  ({time.time() - t0:.1f}s)")
except Exception as e:  # noqa: BLE001
    print(f"  [!!] {type(e).__name__}: {str(e)[:140]}")

print("\n[1] L1 站点表")
st = t("fetch_stations", mta.fetch_stations)
if st:
    print(f"       站点数 = {len(st)}")
    bs = {}
    for s in st:
        bs[s.get("borough")] = bs.get(s.get("borough"), 0) + 1
    print(f"       borough 分布 = {bs}")

print("\n[2] L2 站 × 日")
t("fetch_station_daily", lambda: mta.fetch_station_daily(Y, M))

print("\n[3] L3 站 × 小时")
t("fetch_station_hour", lambda: mta.fetch_station_hour(Y, M))

print("\n[4] L4 全网 × 日 × 小时")
nh = t("fetch_network_hourly", lambda: mta.fetch_network_hourly(Y, M))
if nh:
    tot = sum(float(r["r"]) for r in nh)
    print(f"       3 月总客流 = {tot:,.0f}")
