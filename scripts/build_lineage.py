"""Stamp every data source's local arrival time into meta.json (public + dist).

The UI's "数据与口径" sheet shows these so a reviewer can see, at a glance,
when each dataset was fetched and over what window it runs.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PUBLIC = ROOT / "web" / "public" / "data"
DIST = ROOT / "web" / "dist" / "data"

SOURCES = [
    ("MTA 闸机客流", "2024 全年 · 366 天 · 424 复合站", sorted(RAW.glob("mta__network_hourly_*.json"))),
    ("MTA GTFS Static", "496 父站 · 29 线 · 39 分支 · 1,942 条站间边", [RAW / "gtfs_subway.zip"]),
    ("Open-Meteo（ERA5）", "8,784 小时 · 逐小时降水/气温", [RAW / "meteo_year.json"]),
    ("Citi Bike", "2024-04 / 2024-10 · 834 万次行程", sorted(RAW.glob("citibike_*.zip"))),
    ("MTA O-D 估计", "16 个日型切片 · 4 个月 × 周一/周六", sorted((RAW / "od" / "daytype").glob("od_2024_*.json"))),
    ("NYC DCP 行政区", "5 区 · 70 个多边形 · 简化至 13 m", [RAW / "nyc_borough.topo.json"]),
]


def stamp(paths: list[Path]) -> str | None:
    paths = [p for p in paths if p.exists()]
    if not paths:
        return None
    newest = max(p.stat().st_mtime for p in paths)
    return datetime.fromtimestamp(newest).strftime("%Y-%m-%d")


def main() -> None:
    meta = json.loads((PUBLIC / "meta.json").read_text(encoding="utf-8"))
    meta["lineage"] = [
        {"src": name, "detail": detail, "as_of": stamp(paths)}
        for name, detail, paths in SOURCES
    ]
    text = json.dumps(meta, ensure_ascii=False, separators=(",", ":"))
    for out in (PUBLIC / "meta.json", DIST / "meta.json"):
        out.write_text(text, encoding="utf-8")
    for row in meta["lineage"]:
        print(f"{row['src']:<16} {row['as_of']}  {row['detail']}")


if __name__ == "__main__":
    main()
