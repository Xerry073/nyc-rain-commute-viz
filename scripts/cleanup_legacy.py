"""清理旧城市（深圳）遗留的缓存与溯源记录，避免污染附录 A。"""
from __future__ import annotations

import json

from pipeline.config import PROCESSED, RAW

STALE = ["meteo_historical.json", "osm_subway.json", "osm_residential.json",
         "osm_employment.json", "meteo_forecast.json"]

removed = 0
for name in STALE:
    p = RAW / name
    if p.exists():
        p.unlink()
        removed += 1
        print(f"  删除 {name}")

src = PROCESSED / "sources.json"
if src.exists():
    rows = json.loads(src.read_text(encoding="utf-8"))
    keep = [r for r in rows if not r.get("name", "").startswith(("meteo_historical", "osm_"))]
    src.write_text(json.dumps(keep, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"  溯源记录 {len(rows)} → {len(keep)}（移除 {len(rows) - len(keep)} 条旧城市记录）")

print(f"完成，删除 {removed} 个旧缓存文件")
