"""核对前端新功能依赖的字段是否都在产物里。"""
from __future__ import annotations

import json
from pathlib import Path

D = Path("web/public/data")


def load(n):
    return json.loads((D / f"{n}.json").read_text(encoding="utf-8"))


st = load("stations")
lm = load("landmarks")
g = load("gtfs_graph")

need_station = ["is_hub", "gtfs_id", "gtfs_ids", "hourly_shape", "peak_hour",
                "reach_30", "reach_30_walk", "n_lines", "bike_ratio",
                "weekend_ratio", "vulnerability", "rain_pct", "avg_daily", "peak_ratio"]
missing = [k for k in need_station if k not in st[0]]
print(f"stations.json 字段检查：{'全部齐备' if not missing else '缺 ' + str(missing)}")
print(f"  is_hub 站点数 = {sum(1 for s in st if s.get('is_hub'))}")
print(f"  有 gtfs_ids 的站 = {sum(1 for s in st if s.get('gtfs_ids'))}/{len(st)}")
print(f"  有 hourly_shape 的站 = {sum(1 for s in st if s.get('hourly_shape'))}/{len(st)}")
n = sum(1 for s in st if s.get("hourly_shape"))
print(f"  hourly_shape 长度都是 24 = {all(len(s['hourly_shape']) == 24 for s in st if s.get('hourly_shape'))}")

print(f"\nlandmarks.json：{len(lm)} 处")
kinds = {}
for x in lm:
    kinds[x["kind"]] = kinds.get(x["kind"], 0) + 1
    assert {"name", "lon", "lat", "kind"} <= set(x), x
print(f"  类别分布 = {kinds}")
print(f"  坐标落在 NYC bbox 内 = "
      f"{all(40.477 <= x['lat'] <= 40.917 and -74.26 <= x['lon'] <= -73.70 for x in lm)}")

print(f"\ngtfs_graph.json：{len(g['edges'])} 边 / {len(g['transfers'])} 换乘 / {len(g['stations'])} 站")
print(f"  前端所需键 = {sorted(g.keys())}")

# 抽样：时代广场应当同时是枢纽且可达 290
ts = next(s for s in st if s["name"].startswith("Times Sq"))
print(f"\n抽样 Times Sq：is_hub={ts['is_hub']} n_lines={ts['n_lines']} "
      f"gtfs_ids={ts['gtfs_ids']} reach_30={ts['reach_30']}")
