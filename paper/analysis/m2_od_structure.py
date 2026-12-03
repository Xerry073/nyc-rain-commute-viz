"""M2: 工作日(周一) vs 周末(周六) 的 OD 结构对照。

数据: data/raw/od/daytype/od_2024_m{MM}_{mon|sat}_{am|pm}.json
      rows = [origin_id, destination_id, riders]，月度·日型·高峰聚合值（top-N 截断）。
输出: paper/analysis/out_m2.json + 控制台表格

指标（按客流加权，跨月合并）:
  - coverage          保留客流 / 全量客流（截断率，必须披露）
  - top10_dest_share  前 10 个目的地承担的客流占比（集中度）
  - hhi_dest          目的地 HHI（观测到的部分，截断会抬高，只作相对比较）
  - core_share        目的地落在曼哈顿 59 St 以南核心区（lat<=40.765, lon∈[-74.02,-73.90]）
  - cross_boro_share  跨区
  - cross_river_share 外区 ↔ 曼哈顿
  - intra_boro_share  同区
  - mean_km           客流加权直线距离（haversine）
"""
import json, os, glob, math
from collections import defaultdict

ROOT = r"C:\Users\Book14\Desktop\可视化论文"
PROC = os.path.join(ROOT, "data", "processed")
RAW = os.path.join(ROOT, "data", "raw", "od", "daytype")
OUT = os.path.join(ROOT, "paper", "analysis")
os.makedirs(OUT, exist_ok=True)

stations = json.load(open(os.path.join(PROC, "stations.json"), encoding="utf-8"))
S = {s["id"]: s for s in stations}

CORE_LAT = 40.765
CORE_W, CORE_E = -74.020, -73.900
OUTER = {"Brooklyn", "Queens", "Bronx"}


def hav(lon1, lat1, lon2, lat2):
    r = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def is_core(sid):
    s = S.get(sid)
    if not s:
        return False
    return s["lat"] <= CORE_LAT and CORE_W <= s["lon"] <= CORE_E


def boro(sid):
    s = S.get(sid)
    return s["borough"] if s else "Unknown"


files = sorted(glob.glob(os.path.join(RAW, "od_2024_m*_*.json")))
acc = defaultdict(lambda: defaultdict(float))
coverage = defaultdict(lambda: [0.0, 0.0])
dest_names = defaultdict(lambda: defaultdict(float))

for p in files:
    d = json.load(open(p, encoding="utf-8"))
    key = (d["dow"].lower(), d["peak"])  # (mon|sat, am|pm)
    total = float(d["total"])
    riders_sum = 0.0
    for row in d["rows"]:
        o, dd, r = row[0], row[1], float(row[2])
        riders_sum += r
        a = acc[key]
        a["riders"] += r
        a["top_dest"] += 0  # placeholder
        b_o, b_d = boro(o), boro(dd)
        if b_o != "Unknown" and b_d != "Unknown":
            if b_o != b_d:
                a["cross_boro"] += r
            if b_d == "Manhattan" and b_o in OUTER:
                a["cross_river"] += r
            if b_o == b_d:
                a["intra_boro"] += r
        if is_core(dd):
            a["core"] += r
        so, sd = S.get(o), S.get(dd)
        if so and sd:
            a["km"] += r * hav(so["lon"], so["lat"], sd["lon"], sd["lat"])
        dest_names[key][dd] += r
    coverage[key][0] += riders_sum
    coverage[key][1] += total

result = {}
for key, a in acc.items():
    riders = a["riders"]
    dn = sorted(dest_names[key].items(), key=lambda kv: -kv[1])
    top10 = sum(v for _, v in dn[:10])
    hhi = sum((v / riders) ** 2 for _, v in dn)
    result["_".join(key)] = {
        "riders": round(riders),
        "coverage_pct": round(100 * coverage[key][0] / coverage[key][1], 1),
        "n_dest": len(dn),
        "top10_dest_share_pct": round(100 * top10 / riders, 1),
        "hhi_dest": round(hhi, 4),
        "core_share_pct": round(100 * a["core"] / riders, 1),
        "cross_boro_pct": round(100 * a["cross_boro"] / riders, 1),
        "cross_river_pct": round(100 * a["cross_river"] / riders, 1),
        "intra_boro_pct": round(100 * a["intra_boro"] / riders, 1),
        "mean_km": round(a["km"] / riders, 2),
        "top10_dest": [
            {"id": i, "name": S[i]["name"] if i in S else i, "share_pct": round(100 * v / riders, 1)}
            for i, v in dn[:10]
        ],
    }

json.dump(result, open(os.path.join(OUT, "out_m2.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=2)

hdr = ["riders", "coverage_pct", "n_dest", "top10_dest_share_pct", "hhi_dest",
       "core_share_pct", "cross_boro_pct", "cross_river_pct", "intra_boro_pct", "mean_km"]
print("key".ljust(10), "".join(h.rjust(20) for h in hdr))
for k, v in result.items():
    print(k.ljust(10), "".join(str(v[h]).rjust(20) for h in hdr))
print("\n-- top10 destinations AM --")
for k in result:
    if k.endswith("_am"):
        print("\n[" + k + "]")
        for t in result[k]["top10_dest"]:
            print("   %5.1f%%  %s" % (t["share_pct"], t["name"]))
