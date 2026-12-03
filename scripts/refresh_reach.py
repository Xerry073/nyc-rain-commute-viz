"""Recompute 30-minute reachability from gtfs_graph.json.

The pipeline built the graph from each route's longest trip, so the Lefferts
Blvd spur stations (A63/A64/A65) were missing from the graph and had no
reach_30 value at all.  They are now in the graph; this script recomputes the
two reachability figures (pure ride / with 8-minute walk access) for every
station and patches stations.json.
"""

import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipeline.config import REACH_MINUTES, WALK_ACCESS_MIN  # noqa: E402
from pipeline.features import build_graph, reachable  # noqa: E402

DATA = ROOT / "web" / "public" / "data"
DIST = ROOT / "web" / "dist" / "data"


def main():
    graph = json.loads((DATA / "gtfs_graph.json").read_text(encoding="utf-8"))
    adj = build_graph(graph)
    ids = [s["id"] for s in graph["stations"]]
    pure = {sid: reachable(adj, sid, REACH_MINUTES) for sid in ids}
    walk = {sid: reachable(adj, sid, REACH_MINUTES - WALK_ACCESS_MIN) for sid in ids}

    stations = json.loads((DATA / "stations.json").read_text(encoding="utf-8"))
    changed, missing = 0, []
    for s in stations:
        # 与流水线一致：用最近的那个父站（gtfs_id）作为该复合站的可达性
        gid = s.get("gtfs_id")
        if gid not in pure:
            gids = [g for g in (s.get("gtfs_ids") or []) if g in pure]
            gid = gids[0] if gids else None
        if gid is None:
            missing.append(s["name"])
            continue
        r, rw = pure[gid], walk[gid]
        if s.get("reach_30") != r or s.get("reach_30_walk") != rw:
            changed += 1
        s["reach_30"] = r
        s["reach_30_walk"] = rw

    for target in (DATA, DIST):
        target.mkdir(parents=True, exist_ok=True)
        (target / "stations.json").write_text(
            json.dumps(stations, separators=(",", ":"), ensure_ascii=False), encoding="utf-8"
        )

    vals = [s["reach_30"] for s in stations if s.get("reach_30") is not None]
    top = max(stations, key=lambda s: s.get("reach_30") or 0)
    print(f"stations: {len(stations)}  with reach: {len(vals)}  changed: {changed}")
    print(f"reach mean {statistics.mean(vals):.1f}  max {max(vals)} ({top['name']})  min {min(vals)}")
    if missing:
        print("still without reach:", missing)
    for name in ("111 St (A)", "104 St (A)", "Ozone Park-Lefferts Blvd (A)"):
        s = next(x for x in stations if x["name"] == name)
        print(f"  {name}: reach_30={s['reach_30']}  reach_30_walk={s['reach_30_walk']}")


if __name__ == "__main__":
    main()
