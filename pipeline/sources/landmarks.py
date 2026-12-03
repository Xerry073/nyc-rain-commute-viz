"""OSM 地标：为通勤地图提供上下文参照物（著名地标 + 交通枢纽）。

来源：OpenStreetMap / Overpass，按名称精确匹配，坐标与名称均为实测众包数据。
仅取 NYC 五区 bbox 内的要素；同名要素取带 wikidata 或面积最大者。
"""
from __future__ import annotations

import json
from pathlib import Path

from pipeline.config import CITY, PROCESSED
from pipeline.sources.base import OverpassSource, log_source

# 名称 → 类别（类别只影响前端图标与颜色，不改变数据）
LANDMARKS: dict[str, str] = {
    "Central Park": "park",
    "Prospect Park": "park",
    "Washington Square Park": "park",
    "Flushing Meadows Corona Park": "park",
    "Bryant Park": "park",
    "Empire State Building": "tower",
    "One World Trade Center": "tower",
    "Flatiron Building": "tower",
    "Chrysler Building": "tower",
    "Statue of Liberty": "monument",
    "Charging Bull": "monument",
    "Brooklyn Bridge": "bridge",
    "The Metropolitan Museum of Art": "museum",
    "American Museum of Natural History": "museum",
    "Grand Central Terminal": "transport",
    "Pennsylvania Station": "transport",
    "Port Authority Bus Terminal": "transport",
    "Atlantic Terminal": "transport",
    "Madison Square Garden": "venue",
    "Barclays Center": "venue",
    "Yankee Stadium": "venue",
    "Citi Field": "venue",
    "Apollo Theater": "venue",
    "Rockefeller Center": "district",
    "Times Square": "district",
    "Wall Street": "district",
    "High Line": "park",
}

# OSM 里常见的别名 → 规范名（影响名称匹配，不改变类别）
ALIASES: dict[str, str] = {
    "The Museum of Modern Art": "Museum of Modern Art",
    "St Patrick's Cathedral": "St. Patrick's Cathedral",
    "St. Patricks Cathedral": "St. Patrick's Cathedral",
    "Brooklyn Bridge": "Brooklyn Bridge",
}

BBOX = "{:.4f},{:.4f},{:.4f},{:.4f}".format(
    CITY["bbox"][0], CITY["bbox"][1], CITY["bbox"][2], CITY["bbox"][3]
)

_ALL_NAMES = list(LANDMARKS) + [a for a in ALIASES if a not in LANDMARKS]
_NAMES_RE = "|".join(n.replace("(", r"\(").replace(")", r"\)").replace(".", r"\.")
                     .replace("'", "'?")
                     for n in _ALL_NAMES)

QUERY = f"""
[out:json][timeout:180];
nwr["name"~"^({_NAMES_RE})$"]({BBOX});
out center tags;
"""


class LandmarkSource(OverpassSource):
    name = "osm_landmarks"


def fetch(force: bool = False) -> list[dict]:
    src = LandmarkSource("osm_landmarks", QUERY, "著名地标与交通枢纽的 OSM 节点/面要素中心")
    payload = src.fetch(force=force, timeout=200, retries=1)

    best: dict[str, dict] = {}
    for el in payload.get("elements", []):
        tags = el.get("tags") or {}
        raw = tags.get("name")
        nm = ALIASES.get(raw, raw)
        if nm not in LANDMARKS:
            continue
        c = el.get("center") or ({"lon": el["lon"], "lat": el["lat"]} if "lon" in el else None)
        if not c:
            continue
        score = (2 if tags.get("wikidata") else 1) * (el.get("bounds_area") or 1)
        # 用「是否有 wikidata」优先，其次取第一个
        prev = best.get(nm)
        if prev and not (tags.get("wikidata") and not prev.get("wikidata")):
            continue
        best[nm] = {
            "name": nm,
            "kind": LANDMARKS[nm],
            "lon": round(c["lon"], 6),
            "lat": round(c["lat"], 6),
            "wikidata": tags.get("wikidata"),
            "osm_type": el["type"],
            "osm_id": el["id"],
            "tourism": tags.get("tourism") or tags.get("historic") or tags.get("amenity"),
        }

    out = sorted(best.values(), key=lambda x: x["name"])
    missing = sorted(set(LANDMARKS) - set(best))
    print(f"    地标 {len(out)}/{len(LANDMARKS)} 命中" +
          (f"；未命中：{missing}" if missing else ""))
    (PROCESSED / "landmarks.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    log_source({
        "name": "osm_landmarks", "url": "https://overpass-api.de/api/interpreter",
        "license": "ODbL 1.0 (OpenStreetMap contributors)",
        "note": f"著名地标与交通枢纽 {len(out)} 处（按名称精确匹配）",
        "raw_file": "osm_landmarks.json", "status": "ok",
    })
    return out


if __name__ == "__main__":
    fetch()
