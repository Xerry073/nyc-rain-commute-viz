"""第二轮探测：确认 NYC 数据的覆盖时长、体量、可聚合性，以及备选模式数据。"""
from __future__ import annotations

import json
import urllib.error
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (compatible; course-project-probe/1.0)",
      "Accept": "*/*"}


def get(url, timeout=40, headers=None):
    req = urllib.request.Request(url, headers={**UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, dict(r.headers), r.read()


def show(name, fn):
    print(f"\n--- {name} " + "-" * max(0, 60 - len(name)))
    try:
        fn()
    except urllib.error.HTTPError as e:
        print(f"  [HTTP {e.code}] {e.reason} :: {str(e.read())[:200]}")
    except Exception as e:  # noqa: BLE001
        print(f"  [FAIL] {type(e).__name__}: {str(e)[:160]}")


# ------------------------------------------------ 1. 目录里到底有哪些客流数据集
def catalog():
    st, _, b = get("https://data.ny.gov/api/views.json?limit=30&q=hourly+ridership")
    rows = json.loads(b)
    print(f"  命中 {len(rows)} 个数据集：")
    for r in rows[:12]:
        print(f"    {r.get('id'):<10} {r.get('name','')[:62]}")


show("data.ny.gov 数据集目录检索", catalog)


# ------------------------------------------------ 2. 覆盖时长与总行数
def coverage(ds):
    st, _, b = get(f"https://data.ny.gov/resource/{ds}.json"
                   f"?$select=min(transit_timestamp) as t0,max(transit_timestamp) as t1,count(*) as n")
    print(f"  {ds}: {json.loads(b)}")


for ds in ["wujg-7c2s", "5wq4-mkjj", "i8zf-knvi", "tkrt-m5am"]:
    show(f"覆盖范围 {ds}", lambda ds=ds: coverage(ds))


# ------------------------------------------------ 3. 单日行数（估算抓取体量）
def one_day():
    q = ("https://data.ny.gov/resource/wujg-7c2s.json"
         "?$select=date_trunc_ymd(transit_timestamp) as d,sum(ridership) as total,count(*) as rows"
         "&$where=transit_timestamp >= '2025-06-03T00:00:00' AND transit_timestamp < '2025-06-04T00:00:00'"
         "&$group=d")
    st, _, b = get(q)
    print(f"  2025-06-03 明细：{json.loads(b)}")


show("单日行数估算", one_day)


# ------------------------------------------------ 4. 站点级聚合（可行性验证）
def station_agg():
    q = ("https://data.ny.gov/resource/wujg-7c2s.json"
         "?$select=station_complex,borough,sum(ridership) as total"
         "&$where=transit_timestamp >= '2025-06-01T00:00:00' AND transit_timestamp < '2025-07-01T00:00:00'"
         "&$group=station_complex,borough&$order=total DESC&$limit=5")
    st, _, b = get(q)
    print(f"  2025-06 月度 Top5 站点：")
    for r in json.loads(b):
        print(f"    {r['station_complex'][:44]:<46} {r['borough']:<12} {r['total']}")


show("站点级聚合（证明可直接出图）", station_agg)


# ------------------------------------------------ 5. GTFS 真实体量
def gtfs():
    st, hd, b = get("http://web.mta.info/developers/data/nyct/subway/google_transit.zip")
    print(f"  下载成功：{len(b) / 1024 / 1024:.2f} MB  zip_magic={b[:2]!r}")


show("MTA GTFS 静态包体量", gtfs)


# ------------------------------------------------ 6. Citi Bike 月度文件
def citibike():
    st, _, b = get("https://tripdata.s3.amazonaws.com/?list-type=2&prefix=202506&max-keys=10")
    txt = b.decode("utf-8", "replace")
    import re
    keys = re.findall(r"<Key>([^<]+)</Key>", txt)
    sizes = re.findall(r"<Size>(\d+)</Size>", txt)
    print(f"  2025-06 前缀命中 {len(keys)} 个对象：")
    for k, s in zip(keys, sizes):
        print(f"    {k:<52} {int(s) / 1024 / 1024:>7.1f} MB")


show("Citi Bike 月度明细", citibike)


# ------------------------------------------------ 7. 天气（NYC 中央公园）
def weather():
    st, _, b = get("https://archive-api.open-meteo.com/v1/archive?latitude=40.7831&longitude=-73.9712"
                   "&start_date=2025-06-01&end_date=2025-06-03"
                   "&hourly=temperature_2m,precipitation,relative_humidity_2m,wind_speed_10m"
                   "&timezone=America/New_York")
    d = json.loads(b)
    h = d["hourly"]
    print(f"  小时数={len(h['time'])}  首条={h['time'][0]}  降水样本={h['precipitation'][:6]}")


show("Open-Meteo NYC 气象", weather)
