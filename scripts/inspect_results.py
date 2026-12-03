"""核对分析产物的真实数值，确保论文与智能体的表述与数据一致。"""
from __future__ import annotations

import json
import statistics

from pipeline.config import PROCESSED


def load(n):
    return json.loads((PROCESSED / n).read_text(encoding="utf-8"))


nh = load("network_hourly.json")
el = load("elasticity.json")
st = load("stations.json")
dl = load("daily.json")

print("=" * 78)
print(" 1. 分时降雨效应（雨天 - 晴天，按小时，未加控制变量）")
print("=" * 78)
eff = nh["rain_effect"]
for e in eff:
    bar = "█" * min(30, int(abs(e["pct"]) * 2))
    print(f"  {e['hour']:>2}时  雨{e['rain_mean']:>10,.0f}  晴{e['dry_mean']:>10,.0f}  "
          f"{e['pct']:>+7.2f}%  (n雨={e['n_rain']:>4}, n晴={e['n_dry']:>4})  {bar}")
pos = [e for e in eff if e["pct"] > 0]
print(f"\n  正效应小时数 = {len(pos)} / {len(eff)} ; "
      f"最大正效应 = {max(eff, key=lambda x: x['pct'])['pct']:+.2f}% "
      f"@ {max(eff, key=lambda x: x['pct'])['hour']}时")

print("\n" + "=" * 78)
print(" 2. 日级降雨弹性（控制气温/星期/月份）")
print("=" * 78)
for tag in ("main", "with_anomaly"):
    e = el[tag]
    if e.get("error"):
        print(f"  {tag}: {e}")
        continue
    print(f"  [{tag}]  n={e['n']}  R²={e['r2']}")
    for k in ("rain_mm", "rain_day", "temp"):
        r = e[k]
        print(f"      {r['label']:<28} 系数={r['coef']:>9.5f}  t={r['t']:>7.2f}  "
              f"p={r['p']:>7.4f}  效应={r['pct']:>+7.2f}%")

print("\n" + "=" * 78)
print(" 3. 站点雨敏度分布")
print("=" * 78)
rp = [s["rain_pct"] for s in st if s.get("rain_pct") is not None]
print(f"  n={len(rp)}  中位={statistics.median(rp):+.2f}%  均值={statistics.mean(rp):+.2f}%")
qs = sorted(rp)
for q, name in [(0.05, "P5"), (0.25, "P25"), (0.5, "P50"), (0.75, "P75"), (0.95, "P95")]:
    print(f"  {name} = {qs[int(q * (len(qs) - 1))]:+.2f}%")
print(f"  雨敏最严重 5 站：")
for s in sorted(st, key=lambda x: x.get("rain_pct") or 0)[:5]:
    print(f"    {s['name'][:40]:<42} {s['borough']:<11} 日均{s['avg_daily']:>8,.0f}  "
          f"雨{s['rain_pct']:>+7.2f}%")
print(f"  雨敏最轻 5 站：")
for s in sorted(st, key=lambda x: -(x.get("rain_pct") or -99))[:5]:
    print(f"    {s['name'][:40]:<42} {s['borough']:<11} 日均{s['avg_daily']:>8,.0f}  "
          f"雨{s['rain_pct']:>+7.2f}%")

print("\n" + "=" * 78)
print(" 4. 峰均比与日客流的关系（判断是否需要用规模归一）")
print("=" * 78)
big = [s for s in st if s["avg_daily"] > 50000]
small = [s for s in st if s["avg_daily"] < 10000]
print(f"  大站(>5万, n={len(big)}) 峰均比中位 = {statistics.median([s['peak_ratio'] for s in big]):.2f}  "
      f"雨敏中位 = {statistics.median([s['rain_pct'] for s in big]):+.2f}%")
print(f"  小站(<1万, n={len(small)}) 峰均比中位 = {statistics.median([s['peak_ratio'] for s in small]):.2f}  "
      f"雨敏中位 = {statistics.median([s['rain_pct'] for s in small]):+.2f}%")

print("\n" + "=" * 78)
print(" 5. 日内峰值与周末效应")
print("=" * 78)
bh = nh["by_hour"]
wd = [(r["hour"], r["weekday_dry"]) for r in bh]
print("  工作日高峰 Top5：" + "、".join(f"{h}时({v:,.0f})" for h, v in
                                  sorted(wd, key=lambda x: -x[1])[:5]))
wk = [(r["hour"], r["weekend"] or 0) for r in bh]
print("  周末高峰 Top3：" + "、".join(f"{h}时({v:,.0f})" for h, v in
                                 sorted(wk, key=lambda x: -x[1])[:3]))

print("\n" + "=" * 78)
print(" 6. 日客流与降水的直接关系（不控制变量）")
print("=" * 78)
rain = [d["total"] for d in dl if (d.get("rain_mm") or 0) >= 0.1 and not d["is_anomaly"]]
dry = [d["total"] for d in dl if (d.get("rain_mm") or 0) < 0.1 and not d["is_anomaly"]]
print(f"  降雨日 n={len(rain)} 均值={statistics.mean(rain):,.0f}")
print(f"  非雨日 n={len(dry)} 均值={statistics.mean(dry):,.0f}")
print(f"  原始差异 = {(statistics.mean(rain) / statistics.mean(dry) - 1) * 100:+.2f}%")

print("\n" + "=" * 78)
print(" 7. 异常日清单")
print("=" * 78)
for d in dl:
    if d["is_anomaly"]:
        print(f"  {d['date']}  {d['anomaly_reason']:<28} 客流={d['total']:>10,.0f}  "
              f"雨={d.get('rain_mm')}  雪={d.get('snow_mm')}")
