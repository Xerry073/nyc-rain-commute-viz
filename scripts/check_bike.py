"""检查修正单位后的 单车/地铁 接驳比。"""
from __future__ import annotations

import json

from pipeline.config import PROCESSED

st = json.loads((PROCESSED / "stations.json").read_text(encoding="utf-8"))
rows = [s for s in st if s.get("bike_ratio")]
rows.sort(key=lambda s: -s["bike_ratio"])

print("接驳比 Top8（单车日均借车 / 地铁日均进站）")
for s in rows[:8]:
    print(f"  {s['name'][:38]:<40} {s['borough']:<11} "
          f"地铁{s['avg_daily']:>8,.0f}  单车{s['bike_daily']:>7,.0f}  比{s['bike_ratio']:.3f}")

vals = sorted(s["bike_ratio"] for s in rows)
print(f"\n  中位接驳比 = {vals[len(vals) // 2]:.3f}   最大 {vals[-1]:.3f}   n={len(rows)}")

print("\n地铁客流最大 5 站的接驳比（应为低值，说明通勤主导）")
for s in sorted(st, key=lambda x: -x["avg_daily"])[:5]:
    print(f"  {s['name'][:38]:<40} 地铁{s['avg_daily']:>8,.0f}  "
          f"单车{s.get('bike_daily', 0):>6,.0f}  比{s.get('bike_ratio')}")
