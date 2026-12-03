"""列出被标记为交通枢纽的站点。"""
from __future__ import annotations

import json

from pipeline.config import PROCESSED

st = json.loads((PROCESSED / "stations.json").read_text(encoding="utf-8"))
hubs = [s for s in st if s.get("is_hub")]
hubs.sort(key=lambda s: (-(s["n_lines"] or 0), -(s["avg_daily"] or 0)))
print(f"交通枢纽 {len(hubs)} 个（途经线路数阈值见 config.HUB_MIN_LINES）")
for s in hubs:
    print(f"  {s['n_lines']:>2} 线  {s['name'][:44]:<46} {s['borough']:<11} "
          f"日均 {s['avg_daily']:>8,.0f}  可达 {s['reach_30']} 站")
