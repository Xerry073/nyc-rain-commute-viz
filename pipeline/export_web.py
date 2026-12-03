"""把 data/processed 的分析宽表导出为前端消费的静态 JSON。

前端零后端依赖：所有聚合在离线阶段完成，产物可直接部署到 GitHub Pages / Vercel。
"""
from __future__ import annotations

import json
import shutil

from pipeline.config import PROCESSED, WEB_DATA

# 前端实际需要的文件（其余留在 processed 里供论文引用）
FILES = [
    "meta.json",
    "stations.json",
    "cells.json",
    "lines.json",
    "network_hourly.json",
    "station_hour.json",
    "daily.json",
    "elasticity.json",
    "bike.json",
    "landmarks.json",
    "gtfs_graph.json",
]


def main() -> int:
    WEB_DATA.mkdir(parents=True, exist_ok=True)
    total = 0
    missing = []
    for name in FILES:
        src = PROCESSED / name
        if not src.exists():
            missing.append(name)
            print(f"  [skip] 缺少 {name}")
            continue
        dst = WEB_DATA / name
        shutil.copyfile(src, dst)
        size = dst.stat().st_size
        total += size
        print(f"  [ok] web/public/data/{name:<26} {size / 1024:>9.1f} KB")

    src = PROCESSED / "sources.json"
    if src.exists():
        rows = json.loads(src.read_text(encoding="utf-8"))
        # 附录 A 用「按数据源归并」的版本：170 条逐分片记录对读者没有意义，
        # 归并后每类数据一行，写明调用次数、许可与端点。
        groups: dict[str, dict] = {}
        for r in rows:
            key = (r.get("name") or "?").split("__")[0]
            g = groups.setdefault(key, {
                "source": key, "calls": 0, "status": set(),
                "url": r.get("url"), "license": r.get("license"),
            })
            g["calls"] += 1
            g["status"].add(r.get("status") or "?")
            if r.get("url") and not g["url"]:
                g["url"] = r["url"]
        summary = sorted(
            ({"source": g["source"], "calls": g["calls"],
              "status": "/".join(sorted(s for s in g["status"] if s)),
              "url": g["url"], "license": g["license"]} for g in groups.values()),
            key=lambda x: -x["calls"])
        (WEB_DATA / "sources.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"  [ok] 溯源表 {len(rows)} 条 → 归并为 {len(summary)} 类（附录 A）")
        for r in summary:
            print(f"       · {r['source']:<26} {r['calls']:>4} 次  {r['status']:<6} {str(r['license'])[:34]}")

    print(f"\n合计 {total / 1024:.1f} KB → web/public/data/")
    if missing:
        print(f"缺失 {len(missing)} 个文件：{missing}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
