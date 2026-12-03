"""查看 stations.json 的字段与 n_lines 分布，确定枢纽判定阈值。"""
from __future__ import annotations

import json
from collections import Counter

from pipeline.config import PROCESSED

st = json.loads((PROCESSED / "stations.json").read_text(encoding="utf-8"))
print(f"站点数 {len(st)}，字段 {len(st[0])} 个：")
for k, v in st[0].items():
    print(f"  {k:<22} = {str(v)[:70]}")

print("\nn_lines 分布：")
c = Counter(s.get("n_lines") or 0 for s in st)
for k in sorted(c):
    print(f"  {k} 条线: {c[k]} 站")

print("\nn_lines >= 3 的站（候选枢纽，前 15）：")
hubs = [s for s in st if (s.get("n_lines") or 0) >= 3]
for s in sorted(hubs, key=lambda x: -x["avg_daily"])[:15]:
    print(f"  {s['name'][:44]:<46} {s['borough']:<11} {s['n_lines']} 线  日均{s['avg_daily']:>8,.0f}")

print(f"\n有 gtfs_id 的站：{sum(1 for s in st if s.get('gtfs_id'))} / {len(st)}")

g = json.loads((PROCESSED / "gtfs_graph.json").read_text(encoding="utf-8"))
print(f"\ngtfs_graph: stations {len(g['stations'])}, lines {len(g['lines'])}, "
      f"edges {len(g['edges'])}, transfers {len(g['transfers'])}")
print(f"  edge 样例: {g['edges'][0]}")
print(f"  transfer 样例: {g['transfers'][0] if g['transfers'] else '无'}")
