"""探测全球可公开获取的城市交通数据源（只读，不写数据）。

目的：验证「真实站点级分时客流」是否可得，避免论文建立在模型推断上。
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (compatible; course-project-probe/1.0)"}


def get(url, timeout=25, head=False):
    req = urllib.request.Request(url, headers=UA, method="HEAD" if head else "GET")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = b"" if head else r.read()
        return r.status, dict(r.headers), body


def probe(name, url, parser=None, head=False):
    try:
        st, hd, body = get(url, head=head)
        info = f"OK {st} {len(body)}B"
        if parser and body:
            try:
                info += " | " + parser(body)
            except Exception as e:  # noqa: BLE001
                info += f" | parse-fail {str(e)[:60]}"
        if not head:
            info += f" | ctype={hd.get('Content-Type','?')[:30]}"
        print(f"  [OK ] {name:<38} {info}")
        return True
    except urllib.error.HTTPError as e:
        print(f"  [HTTP] {name:<38} {e.code} {e.reason}")
        return False
    except Exception as e:  # noqa: BLE001
        print(f"  [FAIL] {name:<38} {type(e).__name__}: {str(e)[:70]}")
        return False


def jq(body):
    d = json.loads(body)
    return f"keys={list(d[0].keys())[:9] if isinstance(d, list) and d else d}"


print("=" * 78)
print(" 1. Socrata 开放数据目录（找站点级分时客流数据集）")
print("=" * 78)

CATALOG = "https://api.us.socrata.com/api/catalog/v1?q={q}&domains={d}&limit=4"
for dom, q in [
    ("data.ny.gov", "MTA Subway Hourly Ridership"),
    ("data.cityofchicago.org", "CTA Ridership"),
    ("data.sfgov.org", "bike share"),
    ("data.gov.uk", "public transport"),
]:
    try:
        st, _, body = get(CATALOG.format(q=urllib.request.quote(q), d=dom))
        res = json.loads(body).get("results", [])
        print(f"\n  · {dom}  (q={q})  → {len(res)} 条")
        for r in res:
            rr = r.get("resource", {})
            print(f"      {rr.get('id')}  {rr.get('name')[:56]:<58} rows={rr.get('rowsUpdatedAt') and ''}")
            print(f"        类型={rr.get('type')} 更新时间={rr.get('updatedAt','')[:10]}")
    except Exception as e:  # noqa: BLE001
        print(f"  [FAIL] {dom}: {str(e)[:80]}")

print("\n" + "=" * 78)
print(" 2. 直接探测已知端点")
print("=" * 78)

probe("NYC MTA 分时客流 (Socrata)", "https://data.ny.gov/resource/wujg-7c2s.json?$limit=3", jq)
probe("NYC MTA GTFS 静态包", "http://web.mta.info/developers/data/nyct/subway/google_transit.zip", head=True)
probe("NYC Citi Bike 月度数据清单", "https://tripdata.s3.amazonaws.com/?list-type=2&max-keys=3")
probe("Open-Meteo NYC 气象", "https://archive-api.open-meteo.com/v1/archive?latitude=40.71&longitude=-74.01&start_date=2024-06-01&end_date=2024-06-02&hourly=temperature_2m,precipitation&timezone=America/New_York")
probe("TfL 站点 API (London)", "https://api.tfl.gov.uk/StopPoint/Mode/tube")
probe("Overpass (全球 OSM)", "https://overpass-api.de/api/interpreter?data=%5Bout%3Ajson%5D%3Bnode(40.75,-74.00,40.76,-73.99)%5B%22railway%22%3D%22station%22%5D%3Bout%201%3B")

print("\n" + "=" * 78)
print(" 3. MTA 分时客流数据字段与时间覆盖")
print("=" * 78)
try:
    st, _, body = get("https://data.ny.gov/resource/wujg-7c2s.json?$limit=1&$order=:id")
    rec = json.loads(body)[0]
    for k, v in rec.items():
        print(f"    {k:<28} = {str(v)[:60]}")
except Exception as e:  # noqa: BLE001
    print(f"  [FAIL] {str(e)[:120]}")

for ds in ["wujg-7c2s", "5wq4-mkjj", "i8zf-knvi"]:
    try:
        st, _, body = get(f"https://data.ny.gov/resource/{ds}.json?$select=min(hour),max(hour),count(*)")
        print(f"    {ds}: {json.loads(body)}")
    except Exception as e:  # noqa: BLE001
        print(f"    {ds}: {type(e).__name__} {str(e)[:60]}")
