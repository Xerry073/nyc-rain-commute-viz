"""Rebuild the per-route branch polylines in lines.json and repair the few
stations whose GTFS parent never got matched.

The original pipeline kept only the longest trip of each route, so branches such
as the A train's Lefferts Blvd spur were never drawn.  This script re-reads the
raw GTFS feed (already in data/raw) and:

  * collects every distinct weekday stop sequence per route,
  * drops sequences that are a contiguous slice of a longer one (short-turns),
  * keeps up to 3 branches and writes them as ``branches`` on lines.json,
  * fills in gtfs_ids / gtfs_id / n_lines for stations that had none.
"""

from __future__ import annotations

import csv
import io
import json
import statistics
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
RAW = ROOT / "data" / "raw" / "gtfs_subway.zip"
DATA = ROOT / "web" / "public" / "data"
DIST = ROOT / "web" / "dist" / "data"


def _rows(zf, name):
    with zf.open(name) as fh:
        yield from csv.DictReader(io.TextIOWrapper(fh, encoding="utf-8-sig"))


def _is_weekday(zf):
    services = set()
    try:
        for r in _rows(zf, "calendar.txt"):
            if all(r.get(k) == "1" for k in ("monday", "tuesday", "wednesday", "thursday", "friday")):
                services.add(r["service_id"])
    except KeyError:
        pass
    if not services:
        services = {"1"}
    return services


def build_branches():
    with zipfile.ZipFile(RAW) as zf:
        child_to_parent = {}
        for r in _rows(zf, "stops.txt"):
            child_to_parent[r["stop_id"]] = r.get("parent_station") or r["stop_id"]

        weekday = _is_weekday(zf)
        trip_route = {}
        for r in _rows(zf, "trips.txt"):
            if r["service_id"] in weekday:
                trip_route[r["trip_id"]] = r["route_id"]

        seq = {}
        for r in _rows(zf, "stop_times.txt"):
            tid = r["trip_id"]
            if tid not in trip_route:
                continue
            parent = child_to_parent.get(r["stop_id"], r["stop_id"])
            seq.setdefault(tid, []).append((int(r["stop_sequence"]), parent))

    per_route = {}
    for tid, stops in seq.items():
        stops.sort()
        names = tuple(s[1] for s in stops)
        if len(names) < 2:
            continue
        # a run and its reverse are the same branch
        canonical = min(names, names[::-1])
        per_route.setdefault(trip_route[tid], set()).add(canonical)

    def is_slice(short, long_):
        n, m = len(short), len(long_)
        if n >= m:
            return False
        for i in range(m - n + 1):
            if long_[i:i + n] == short:
                return True
        return False

    branches = {}
    for route, variants in per_route.items():
        pool = [v for v in variants if not any(is_slice(v, o) or is_slice(v, o[::-1]) for o in variants)]
        kept, covered = [], set()
        while pool and len(kept) < 5:
            # greedily keep the variant that reaches the most new stations
            def gain(v):
                return (len(set(v) - covered), len(v))
            best = max(pool, key=gain)
            if gain(best)[0] == 0:
                break
            kept.append(best)
            covered.update(best)
            pool.remove(best)
        branches[route] = kept
    return branches


def gtfs_stop_index():
    """id -> (name, lon, lat) for GTFS parent stations."""
    out = {}
    with zipfile.ZipFile(RAW) as zf:
        for r in _rows(zf, "stops.txt"):
            sid = r.get("parent_station") or r["stop_id"]
            out[sid] = (r.get("stop_name", sid), float(r["stop_lon"]), float(r["stop_lat"]))
    return out


def _secs(hhmmss: str) -> int:
    h, m, s = (int(x) for x in hhmmss.split(":"))
    return h * 3600 + m * 60 + s


def gtfs_segment_minutes():
    """(route, a, b) -> list of minutes between consecutive parent stations."""
    out: dict[tuple[str, str, str], list[float]] = {}
    with zipfile.ZipFile(RAW) as zf:
        weekday = _is_weekday(zf)
        trip_route = {
            r["trip_id"]: r["route_id"]
            for r in _rows(zf, "trips.txt")
            if r["service_id"] in weekday
        }
        parent = {
            r["stop_id"]: (r.get("parent_station") or r["stop_id"])
            for r in _rows(zf, "stops.txt")
        }
        by_trip: dict[str, list[tuple[int, str, int]]] = {}
        for r in _rows(zf, "stop_times.txt"):
            t = r["trip_id"]
            if t not in trip_route:
                continue
            dep = r.get("departure_time") or r.get("arrival_time")
            if not dep:
                continue
            by_trip.setdefault(t, []).append(
                (int(r["stop_sequence"]), parent[r["stop_id"]], _secs(dep))
            )
        for t, rows in by_trip.items():
            rows.sort()
            route = trip_route[t]
            for (_, a, ta), (_, b, tb) in zip(rows, rows[1:]):
                out.setdefault((route, a, b), []).append((tb - ta) / 60.0)
    return out


def add_branch_edges(graph, branches):
    """补上分支里缺失的相邻站边，长度取该班次的运行时间中位数。"""
    existing = {(e["a"], e["b"]) for e in graph["edges"]}
    existing |= {(e["b"], e["a"]) for e in graph["edges"]}
    segs = gtfs_segment_minutes()
    added = 0
    for route, variants in branches.items():
        for names in variants:
            for a, b in zip(names, names[1:]):
                if (a, b) in existing:
                    continue
                dts = segs.get((route, a, b)) or segs.get((route, b, a)) or []
                minutes = round(statistics.median(dts), 2) if dts else 2.0
                graph["edges"].append(
                    {"a": a, "b": b, "route": route, "minutes": max(0.5, minutes), "n": len(dts)}
                )
                existing.add((a, b))
                existing.add((b, a))
                added += 1
    return added


def main():
    graph = json.loads((DATA / "gtfs_graph.json").read_text(encoding="utf-8"))
    coord = {s["id"]: (s["lon"], s["lat"]) for s in graph["stations"]}

    lines = json.loads((DATA / "lines.json").read_text(encoding="utf-8"))
    branches = build_branches()

    # the pipeline trimmed gtfs_graph to the longest trip of each route, which
    # dropped the Lefferts Blvd spur (A63/A64/A65); add those parents back
    stops = gtfs_stop_index()
    added = 0
    for variants in branches.values():
        for names in variants:
            for sid in names:
                if sid in coord:
                    continue
                nm, lon, lat = stops[sid]
                graph["stations"].append({"id": sid, "name": nm, "lon": lon, "lat": lat})
                coord[sid] = (lon, lat)
                added += 1

    # the graph has no edges along the recovered spur either; add them so the
    # 30-minute reachability is meaningful for those stations
    edges_added = add_branch_edges(graph, branches)

    missing = 0
    for ln in lines:
        variants = []
        for names in branches.get(ln["id"], []):
            pts = [{"id": i, "lon": coord[i][0], "lat": coord[i][1]} for i in names if i in coord]
            if len(pts) >= 2:
                variants.append(pts)
        if not variants:
            missing += 1
            variants = [ln["stops"]]
        ln["branches"] = variants

    # ---- repair stations whose GTFS parent was never matched -----------------
    stations = json.loads((DATA / "stations.json").read_text(encoding="utf-8"))
    served = {}
    for route, variants in branches.items():
        for names in variants:
            for sid in names:
                served.setdefault(sid, set()).add(route)

    # the three orphans are exact 0 m matches to these parents
    orphans = {
        "111 St (A)": "A64",
        "104 St (A)": "A63",
        "Ozone Park-Lefferts Blvd (A)": "A65",
    }
    fixed = []
    for s in stations:
        if s["name"] in orphans and not s["gtfs_ids"]:
            sid = orphans[s["name"]]
            s["gtfs_id"] = sid
            s["gtfs_ids"] = [sid]
            s["n_lines"] = len(served.get(sid, ()))
            fixed.append((s["name"], sid, s["n_lines"]))

    for target in (DATA, DIST):
        target.mkdir(parents=True, exist_ok=True)
        (target / "gtfs_graph.json").write_text(
            json.dumps(graph, separators=(",", ":"), ensure_ascii=False), encoding="utf-8"
        )
        (target / "lines.json").write_text(
            json.dumps(lines, separators=(",", ":"), ensure_ascii=False), encoding="utf-8"
        )
        (target / "stations.json").write_text(
            json.dumps(stations, separators=(",", ":"), ensure_ascii=False), encoding="utf-8"
        )

    total = sum(len(ln["branches"]) for ln in lines)
    print(f"lines: {len(lines)}  branches: {total}  routes without variants: {missing}")
    print(f"graph stations added: {added}  -> {len(graph['stations'])}")
    print(f"graph edges added: {edges_added}  -> {len(graph['edges'])}")
    print("repaired stations:", fixed)
    for ln in lines:
        if len(ln["branches"]) > 1:
            print(f"  {ln['name']:<3} {len(ln['branches'])} branches: " + ", ".join(str(len(b)) for b in ln["branches"]))


if __name__ == "__main__":
    main()

