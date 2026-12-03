"""第三轮探测：Socrata 查询参数正确编码后，确认覆盖范围与体量。"""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://data.ny.gov/resource/{ds}.json"
UA = {"User-Agent": "Mozilla/5.0 (compatible; course-project-probe/1.0)"}


def q(ds, **params):
    url = BASE.format(ds=ds) + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


def show(name, fn):
    print(f"\n--- {name} " + "-" * max(0, 58 - len(name)))
    try:
        fn()
    except urllib.error.HTTPError as e:
        print(f"  [HTTP {e.code}] {str(e.read())[:160]}")
    except Exception as e:  # noqa: BLE001
        print(f"  [FAIL] {type(e).__name__}: {str(e)[:140]}")


def catalog():
    url = "https://api.us.socrata.com/api/catalog/v1?" + urllib.parse.urlencode(
        {"q": "subway hourly ridership", "domains": "data.ny.gov", "limit": 6})
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
        res = json.loads(r.read())["results"]
    print(f"  命中 {len(res)}：")
    for x in res:
        rr = x["resource"]
        print(f"    {rr['id']:<10} {rr['name'][:60]}")
        print(f"       {rr.get('description','')[:110]}")


show("官方目录检索（带域名过滤）", catalog)

CANDIDATES = ["wujg-7c2s", "5wq4-mkjj", "i8zf-knvi", "tkrt-m5am", "h9wf-d3ru"]

for ds in CANDIDATES:
    def cov(ds=ds):
        rows = q(ds, **{"$select": "min(transit_timestamp) as t0, max(transit_timestamp) as t1, count(*) as n"})
        r = rows[0]
        print(f"  {ds}: {r.get('t0')} → {r.get('t1')}  共 {int(r.get('n', 0)):,} 行")
    show(f"覆盖 {ds}", cov)


def one_day():
    rows = q("wujg-7c2s", **{
        "$select": "date_trunc_ymd(transit_timestamp) as d, sum(ridership) as total, count(*) as rows",
        "$where": "transit_timestamp >= '2025-06-03T00:00:00' AND transit_timestamp < '2025-06-04T00:00:00'",
        "$group": "d",
    })
    print(f"  2025-06-03：{rows}")


show("单日体量", one_day)


def station_agg():
    rows = q("wujg-7c2s", **{
        "$select": "station_complex, borough, sum(ridership) as total",
        "$where": "transit_timestamp >= '2025-06-01T00:00:00' AND transit_timestamp < '2025-07-01T00:00:00'",
        "$group": "station_complex, borough",
        "$order": "total DESC",
        "$limit": 6,
    })
    print("  2025-06 月度 Top6 站点：")
    for r in rows:
        print(f"    {r['station_complex'][:42]:<44} {r['borough']:<12} {float(r['total']):>12,.0f}")


show("站点级聚合", station_agg)


def hourly_profile():
    rows = q("wujg-7c2s", **{
        "$select": "date_extract_hh(transit_timestamp) as hh, avg(ridership) as avg_r",
        "$where": "transit_timestamp >= '2025-06-02T00:00:00' AND transit_timestamp < '2025-06-07T00:00:00'",
        "$group": "hh",
        "$order": "hh",
    })
    print("  工作日分时平均客流（小时→均值）：")
    print("   " + "  ".join(f"{int(r['hh']):02d}:{float(r['avg_r']):.1f}" for r in rows))


show("日内分布（直接支撑图②）", hourly_profile)


def modes():
    rows = q("wujg-7c2s", **{"$select": "transit_mode, count(*) as n", "$group": "transit_mode"})
    print(f"  交通模式构成：{rows}")


show("模式构成", modes)
