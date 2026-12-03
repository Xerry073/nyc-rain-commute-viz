"""MTA GTFS Static 解析：把时刻表变成「真实站间运行时间」图。

这是把可达性从「拍脑袋 2.5 分钟/站」升级为「真实时刻表」的关键模块。
决策 K：用典型工作日时刻表（周一至周五、非周末专表）。
"""
from __future__ import annotations

import csv
import io
import statistics
import urllib.request
import zipfile
from collections import defaultdict
from pathlib import Path

from pipeline.config import GTFS_URL, RAW, TRANSFER_PENALTY_MIN
from pipeline.sources.base import UA_MARK, log_source

GTFS_ZIP = RAW / "gtfs_subway.zip"


def ensure_zip(force: bool = False) -> Path:
    if GTFS_ZIP.exists() and not force:
        # 缓存命中也要登记，否则附录 A 会漏掉 GTFS 这一行
        log_source({
            "name": "gtfs_subway", "url": GTFS_URL,
            "license": "MTA Open Data（GTFS 公开时刻表）",
            "note": f"地铁时刻表静态包 {GTFS_ZIP.stat().st_size / 1024 / 1024:.2f} MB（缓存）",
            "raw_file": GTFS_ZIP.name, "status": "ok",
        })
        return GTFS_ZIP
    req = urllib.request.Request(GTFS_URL, headers={"User-Agent": UA_MARK})
    with urllib.request.urlopen(req, timeout=180) as r:
        data = r.read()
    GTFS_ZIP.write_bytes(data)
    log_source({
        "name": "gtfs_subway", "url": GTFS_URL,
        "license": "MTA Open Data（GTFS 公开时刻表）",
        "note": f"地铁时刻表静态包 {len(data) / 1024 / 1024:.2f} MB",
        "raw_file": GTFS_ZIP.name, "status": "ok",
    })
    return GTFS_ZIP


def _rows(zf: zipfile.ZipFile, name: str):
    with zf.open(name) as f:
        text = io.TextIOWrapper(f, encoding="utf-8-sig", newline="")
        yield from csv.DictReader(text)


def _secs(t: str) -> int:
    """GTFS 时刻 → 秒；支持 24:xx:xx 跨日。"""
    h, m, s = t.split(":")
    return int(h) * 3600 + int(m) * 60 + int(s)


def parse(force: bool = False) -> dict:
    zf = zipfile.ZipFile(ensure_zip(force))

    # ---------- 1. 站点：只保留 location_type=1 的父站 ----------
    stations: dict[str, dict] = {}
    child_to_parent: dict[str, str] = {}
    for r in _rows(zf, "stops.txt"):
        sid = r["stop_id"]
        if r.get("location_type") == "1":
            stations[sid] = {
                "id": sid,
                "name": r["stop_name"].strip(),
                "lon": float(r["stop_lon"]),
                "lat": float(r["stop_lat"]),
            }
        elif r.get("parent_station"):
            child_to_parent[sid] = r["parent_station"]

    # ---------- 2. 选典型工作日 service_id ----------
    services = {}
    for r in _rows(zf, "calendar.txt"):
        services[r["service_id"]] = r

    def weekday_only(flags: dict) -> bool:
        return (flags.get("monday") == "1" and flags.get("tuesday") == "1"
                and flags.get("wednesday") == "1" and flags.get("thursday") == "1"
                and flags.get("friday") == "1" and flags.get("saturday") != "1"
                and flags.get("sunday") != "1")

    weekday_services = {sid for sid, f in services.items() if weekday_only(f)}
    # 兜底：若没有严格周一至周五的表，取覆盖天数最多的可用表
    if not weekday_services:
        weekday_services = {sid for sid, f in services.items()
                            if f.get("monday") == "1" and f.get("saturday") != "1"}
        print(f"    [warn] 未找到严格工作日表，退化为 {len(weekday_services)} 个 service_id")

    # ---------- 3. 航班（trip）过滤 ----------
    trip_route: dict[str, str] = {}
    for r in _rows(zf, "trips.txt"):
        if r["service_id"] in weekday_services:
            trip_route[r["trip_id"]] = r["route_id"]

    # ---------- 4. 停站序列 ----------
    seq: dict[str, list] = defaultdict(list)
    for r in _rows(zf, "stop_times.txt"):
        tid = r["trip_id"]
        if tid not in trip_route:
            continue
        parent = child_to_parent.get(r["stop_id"], r["stop_id"])
        if parent not in stations:
            continue
        seq[tid].append((int(r["stop_sequence"]), parent,
                         _secs(r["arrival_time"]), _secs(r["departure_time"])))

    # ---------- 5. 站间运行时间（同一线路相邻站，取中位数） ----------
    edge_samples: dict[tuple[str, str, str], list[int]] = defaultdict(list)
    route_stop_count: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    longest: dict[str, list[str]] = {}

    for tid, stops in seq.items():
        stops.sort()
        route = trip_route[tid]
        names = [s[1] for s in stops]
        if len(names) > len(longest.get(route, [])):
            longest[route] = names
        for i in range(len(stops) - 1):
            a, b = stops[i][1], stops[i + 1][1]
            if a == b:
                continue
            dt = stops[i + 1][2] - stops[i][3]
            if 0 < dt <= 1800:                      # 超过 30 分钟的视为异常
                edge_samples[(a, b, route)].append(dt)
            route_stop_count[route][a] += 1

    edges = []
    for (a, b, route), samples in edge_samples.items():
        if len(samples) < 3:                        # 至少 3 个班次才采信
            continue
        edges.append({"a": a, "b": b, "route": route,
                      "minutes": round(statistics.median(samples) / 60, 2),
                      "n": len(samples)})

    # ---------- 6. 站内换乘时间 ----------
    transfers = []
    try:
        for r in _rows(zf, "transfers.txt"):
            pa = child_to_parent.get(r["from_stop_id"], r["from_stop_id"])
            pb = child_to_parent.get(r["to_stop_id"], r["to_stop_id"])
            if pa in stations and pb in stations and pa != pb:
                secs = int(r["min_transfer_time"] or 0)
                if secs > 0:
                    transfers.append({"a": pa, "b": pb, "minutes": round(secs / 60, 1)})
    except KeyError:
        pass

    # ---------- 7. 线路折线（取最长班次的站序） ----------
    routes_meta = {}
    for r in _rows(zf, "routes.txt"):
        routes_meta[r["route_id"]] = {
            "id": r["route_id"],
            "short": r.get("route_short_name", ""),
            "long": r.get("route_long_name", ""),
            "color": "#" + (r.get("route_color") or "3b82f6"),
        }

    lines = []
    for rid, names in longest.items():
        if len(names) < 2:
            continue
        m = routes_meta.get(rid, {"short": rid, "color": "#3b82f6"})
        lines.append({
            "id": rid,
            "name": m.get("short") or rid,
            "desc": m.get("long", ""),
            "color": m.get("color", "#3b82f6"),
            "stops": names,
        })

    used = {n for ln in lines for n in ln["stops"]}
    stations = {k: v for k, v in stations.items() if k in used}

    print(f"    GTFS: {len(stations)} 站 / {len(lines)} 线 / {len(edges)} 条站间边 / "
          f"{len(transfers)} 条换乘边 / {len(seq)} 个工作日班次")
    return {
        "stations": list(stations.values()),
        "lines": lines,
        "edges": edges,
        "transfers": transfers,
        "transfer_penalty_min": TRANSFER_PENALTY_MIN,
        "service_note": f"典型工作日 service_id {len(weekday_services)} 个",
    }


if __name__ == "__main__":
    import json

    from pipeline.config import PROCESSED

    g = parse()
    (PROCESSED / "gtfs_graph.json").write_text(json.dumps(g, ensure_ascii=False), encoding="utf-8")
    print("  → data/processed/gtfs_graph.json")
