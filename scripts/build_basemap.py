#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Build web/public/data/boroughs.json -- simplified NYC borough boundaries.

Input : data/raw/nyc_borough.topo.json  (TopoJSON, preferred)
        data/raw/nyc_borough.geojson    (GeoJSON fallback)
Output: web/public/data/boroughs.json   (compact JSON)

Stdlib only: json, math, pathlib.
Run from anywhere:  python scripts/build_basemap.py
"""

from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
OUT_PATH = ROOT / "web" / "public" / "data" / "boroughs.json"

TOLERANCE = 0.00012  # degrees, ~13 m
MIN_AREA = 1e-7      # deg^2, ~900 m^2 -- drop sliver rings
MIN_RING_POINTS = 4  # closed ring => >= 3 distinct vertices + repeated first
DECIMALS = 5
SOURCE = "NYC DCP Borough Boundaries (simplified, tol 0.00035)"

BOROUGH_ORDER = ["Manhattan", "Brooklyn", "Queens", "Bronx", "Staten Island"]

_NAME_ALIASES = {
    "manhattan": "Manhattan",
    "new york": "Manhattan",
    "newyork": "Manhattan",
    "new york county": "Manhattan",
    "borough of manhattan": "Manhattan",
    "mn": "Manhattan",
    "ny": "Manhattan",
    "brooklyn": "Brooklyn",
    "kings": "Brooklyn",
    "kings county": "Brooklyn",
    "borough of brooklyn": "Brooklyn",
    "bk": "Brooklyn",
    "queens": "Queens",
    "queens county": "Queens",
    "borough of queens": "Queens",
    "qn": "Queens",
    "bronx": "Bronx",
    "the bronx": "Bronx",
    "bronx county": "Bronx",
    "borough of the bronx": "Bronx",
    "bx": "Bronx",
    "staten island": "Staten Island",
    "richmond": "Staten Island",
    "richmond county": "Staten Island",
    "borough of staten island": "Staten Island",
    "si": "Staten Island",
}
_BORO_CODE = {
    1: "Manhattan",
    2: "Bronx",
    3: "Brooklyn",
    4: "Queens",
    5: "Staten Island",
}
# property keys holding the borough name, in priority order
_NAME_KEYS = ("BoroName", "boro_name", "boroname", "BORONAME", "name", "NAME", "Name")


# --------------------------------------------------------------------------- #
# source loading
# --------------------------------------------------------------------------- #
def _norm_name(value) -> str | None:
    if value is None:
        return None
    s = " ".join(str(value).replace(".", " ").split()).strip().lower()
    return _NAME_ALIASES.get(s)


def _pick_name(props: dict) -> str | None:
    for key in _NAME_KEYS:
        if key in props:
            hit = _norm_name(props[key])
            if hit:
                return hit
    # fall back to BoroCode (NYC: 1=MN 2=BX 3=BK 4=QN 5=SI)
    for key in ("BoroCode", "boro_code", "borocode", "BOROCODE"):
        if key in props:
            try:
                code = int(props[key])
            except (TypeError, ValueError):
                continue
            if code in _BORO_CODE:
                return _BORO_CODE[code]
    return None


def _decode_arcs(topo: dict) -> list[list[tuple[float, float]]]:
    """Undo TopoJSON delta encoding, applying transform.scale/translate."""
    transform = topo.get("transform")
    if transform:
        sx, sy = transform["scale"]
        tx, ty = transform["translate"]
    arcs_out = []
    for arc in topo.get("arcs") or []:
        x = y = 0
        pts = []
        for dx, dy in arc:
            x += dx
            y += dy
            if transform:
                pts.append((tx + x * sx, ty + y * sy))
            else:
                pts.append((float(x), float(y)))
        arcs_out.append(pts)
    return arcs_out


def _assemble(arc_indices, arcs) -> list[tuple[float, float]]:
    """Concatenate arcs into one ring; negative index means reversed arc (~i)."""
    pts: list[tuple[float, float]] = []
    for idx in arc_indices:
        a = list(reversed(arcs[~idx])) if idx < 0 else arcs[idx]
        if pts:
            pts.extend(a[1:])  # skip the shared joint point
        else:
            pts.extend(a)
    return pts


def _topo_parts(topo: dict):
    """Yield (properties, [outer, hole, ...]) once per polygon of the first object."""
    arcs = _decode_arcs(topo)
    objects = topo.get("objects") or {}
    if not objects:
        raise ValueError("TopoJSON has no objects")
    first = objects[next(iter(objects))]
    out = []
    stack = [first]
    while stack:
        obj = stack.pop()
        gtype = obj.get("type")
        if gtype == "GeometryCollection":
            parent_props = obj.get("properties") or {}
            for geom in obj.get("geometries") or []:
                if parent_props and not geom.get("properties"):
                    geom = dict(geom, properties=parent_props)
                stack.append(geom)
            continue
        props = obj.get("properties") or {}
        if gtype == "Polygon":
            polygons = [obj["arcs"]]
        elif gtype == "MultiPolygon":
            polygons = obj["arcs"]
        else:
            continue
        for polygon in polygons:
            rings = []
            for seq in polygon:
                ring = _assemble(seq, arcs)
                if ring:
                    rings.append(ring)
            if rings:
                out.append((props, rings))
    return out


def _geojson_parts(geojson: dict):
    features = geojson.get("features")
    if features is None:
        features = [{"properties": {}, "geometry": geojson}]
    out = []
    for feat in features:
        geom = feat.get("geometry") or {}
        props = feat.get("properties") or {}
        gtype = geom.get("type")
        if gtype == "Polygon":
            polygons = [geom["coordinates"]]
        elif gtype == "MultiPolygon":
            polygons = geom["coordinates"]
        else:
            continue
        for polygon in polygons:
            rings = []
            for ring in polygon:
                pts = [(float(c[0]), float(c[1])) for c in ring]
                if pts:
                    rings.append(pts)
            if rings:
                out.append((props, rings))
    return out


def load_parts():
    topo_path = RAW_DIR / "nyc_borough.topo.json"
    geo_path = RAW_DIR / "nyc_borough.geojson"
    for path, kind in ((topo_path, "topo"), (geo_path, "geo")):
        if not path.exists():
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        if kind == "topo" and data.get("type") == "Topology":
            return path, _topo_parts(data)
        if kind == "geo" and data.get("type") in ("FeatureCollection", "Feature", "Polygon", "MultiPolygon"):
            return path, _geojson_parts(data)
        # extension lied about the format -- sniff instead
        if data.get("type") == "Topology":
            return path, _topo_parts(data)
        if data.get("type") in ("FeatureCollection", "Feature", "Polygon", "MultiPolygon"):
            return path, _geojson_parts(data)
        raise ValueError(f"{path.name}: unrecognised JSON (type={data.get('type')!r})")
    raise FileNotFoundError("no data/raw/nyc_borough.topo.json or nyc_borough.geojson")


# --------------------------------------------------------------------------- #
# geometry helpers
# --------------------------------------------------------------------------- #
def _dedupe(pts):
    out = []
    for p in pts:
        if not out or p != out[-1]:
            out.append(p)
    return out


def _close(pts):
    if len(pts) >= 1 and pts[0] != pts[-1]:
        pts.append(pts[0])
    return pts


def rdp(points, tol):
    """Ramer-Douglas-Peucker; first and last points are always kept.

    Applied to a closed ring (first == last) the recursion naturally splits at
    the vertex farthest from the start point, which is the usual treatment for
    rings.
    """
    n = len(points)
    if n < 3:
        return list(points)
    keep = [False] * n
    keep[0] = keep[-1] = True
    stack = [(0, n - 1)]
    while stack:
        a, b = stack.pop()
        if b <= a + 1:
            continue
        ax, ay = points[a]
        bx, by = points[b]
        dx, dy = bx - ax, by - ay
        norm = math.hypot(dx, dy)
        best = -1.0
        best_i = -1
        for i in range(a + 1, b):
            px, py = points[i]
            if norm == 0.0:
                d = math.hypot(px - ax, py - ay)
            else:
                d = abs(dx * (py - ay) - dy * (px - ax)) / norm
            if d > best:
                best = d
                best_i = i
        if best > tol and best_i > 0:
            keep[best_i] = True
            stack.append((a, best_i))
            stack.append((best_i, b))
    return [p for p, k in zip(points, keep) if k]


def ring_area(ring):
    """Unsigned shoelace area in square degrees."""
    s = 0.0
    for i in range(len(ring) - 1):
        x1, y1 = ring[i]
        x2, y2 = ring[i + 1]
        s += x1 * y2 - x2 * y1
    return abs(s) * 0.5


def simplify_ring(ring, tol=None):
    """Dedupe -> simplify -> quantize -> close. Returns None if it degenerates."""
    tol = TOLERANCE if tol is None else tol
    pts = _close(_dedupe([(float(x), float(y)) for x, y in ring]))
    if len(pts) < MIN_RING_POINTS:
        return None
    simplified = _close(rdp(pts, tol))
    quant = [(round(x, DECIMALS), round(y, DECIMALS)) for x, y in simplified]
    quant = _close(_dedupe(quant))
    if len(quant) < MIN_RING_POINTS:
        return None
    if ring_area(quant) < MIN_AREA:
        return None
    return quant


def ring_bbox(ring):
    xs = [p[0] for p in ring]
    ys = [p[1] for p in ring]
    return min(xs), min(ys), max(xs), max(ys)


def iter_rings(borough):
    """Every ring of a borough: each polygon's outer ring, then its holes."""
    for poly in borough["polygons"]:
        yield poly["outer"]
        yield from poly["holes"]


# --------------------------------------------------------------------------- #
# build
# --------------------------------------------------------------------------- #
def build():
    src_path, parts = load_parts()
    grouped: dict[str, list] = {name: [] for name in BOROUGH_ORDER}
    dropped = 0
    for props, rings in parts:
        name = _pick_name(props)
        if name is None:
            continue
        simplified_rings = []
        for ring in rings:
            simplified = simplify_ring(ring)
            if simplified is None:
                dropped += 1
                continue
            simplified_rings.append(simplified)
        if simplified_rings:
            # one part == one polygon: ring 0 is the outer ring, the rest are holes
            grouped[name].append(simplified_rings)

    boroughs = []
    for name in BOROUGH_ORDER:
        polys = grouped[name]
        if not polys:
            continue
        polys.sort(key=lambda rs: ring_area(rs[0]), reverse=True)
        polygons = [{"outer": rs[0], "holes": rs[1:]} for rs in polys]
        outer = polys[0][0][:-1]  # drop repeated closing vertex for the centroid
        label = [
            round(sum(p[0] for p in outer) / len(outer), DECIMALS),
            round(sum(p[1] for p in outer) / len(outer), DECIMALS),
        ]
        boroughs.append({"name": name, "label": label, "polygons": polygons})

    all_pts = [p for b in boroughs for r in iter_rings(b) for p in r]
    bbox = [
        round(min(p[0] for p in all_pts), DECIMALS),
        round(min(p[1] for p in all_pts), DECIMALS),
        round(max(p[0] for p in all_pts), DECIMALS),
        round(max(p[1] for p in all_pts), DECIMALS),
    ]
    payload = {"source": SOURCE, "bbox": bbox, "boroughs": boroughs}
    return src_path, payload, dropped


def main():
    src_path, payload, dropped = build()

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
    OUT_PATH.write_text(text, encoding="utf-8")
    size = OUT_PATH.stat().st_size

    print("=" * 68)
    print("NYC borough basemap")
    print("=" * 68)
    print(f"input  : {src_path.relative_to(ROOT)}  ({src_path.stat().st_size:,} bytes)")
    print(f"output : {OUT_PATH.relative_to(ROOT)}  ({size:,} bytes)")
    print(f"dropped degenerate rings: {dropped}")
    print()

    print(f"{'borough':<16}{'polys':>7}{'rings':>7}{'points':>9}   label")
    for b in payload["boroughs"]:
        rings = list(iter_rings(b))
        pts = sum(len(r) for r in rings)
        print(f"{b['name']:<16}{len(b['polygons']):>7}{len(rings):>7}{pts:>9}   {b['label']}")
    total_pts = sum(len(r) for b in payload["boroughs"] for r in iter_rings(b))
    total_rings = sum(1 for b in payload["boroughs"] for _ in iter_rings(b))
    print(f"{'TOTAL':<16}{sum(len(b['polygons']) for b in payload['boroughs']):>7}{total_rings:>7}{total_pts:>9}")
    print()

    print(f"global bbox: {payload['bbox']}")
    for target in ("Manhattan", "Staten Island"):
        b = next((x for x in payload["boroughs"] if x["name"] == target), None)
        if b is None:
            print(f"{target}: MISSING")
            continue
        bb = ring_bbox([p for r in iter_rings(b) for p in r])
        ob = ring_bbox(b["polygons"][0]["outer"])
        print(f"{target:<15} bbox (all rings): [{bb[0]:.5f}, {bb[1]:.5f}, {bb[2]:.5f}, {bb[3]:.5f}]")
        print(f"{'':<15} bbox (outer ring): [{ob[0]:.5f}, {ob[1]:.5f}, {ob[2]:.5f}, {ob[3]:.5f}]")
    print("note: Manhattan borough also contains Liberty / Ellis / Governors Islands")
    print("      and Marble Hill, so its full bbox reaches further W/S/N than Manhattan Island.")
    print()

    # ---------------- self checks ----------------
    checks = []

    def check(label, ok, detail=""):
        checks.append((label, ok, detail))
        print(f"[{'PASS' if ok else 'FAIL'}] {label}{(' -- ' + detail) if detail else ''}")

    names = [b["name"] for b in payload["boroughs"]]
    check("5 boroughs present", names == BOROUGH_ORDER, ", ".join(names))
    check("output < 120 KB", size < 120 * 1024, f"{size:,} bytes")
    check("output non-trivial (> 20 KB)", size > 20 * 1024, f"{size:,} bytes")

    lon_ok = all(-74.4 <= p[0] <= -73.6 for b in payload["boroughs"] for r in iter_rings(b) for p in r)
    lat_ok = all(40.4 <= p[1] <= 41.1 for b in payload["boroughs"] for r in iter_rings(b) for p in r)
    check("all lon in [-74.4, -73.6]", lon_ok)
    check("all lat in [40.4, 41.1]", lat_ok)

    closed_ok = all(
        r[0] == r[-1] and len(r) >= MIN_RING_POINTS
        for b in payload["boroughs"]
        for r in iter_rings(b)
    )
    check("every ring closed with >= 4 points", closed_ok)

    outer_ok = all(
        ring_area(poly["outer"]) >= ring_area(hole)
        for b in payload["boroughs"]
        for poly in b["polygons"]
        for hole in poly["holes"]
    ) and all(
        ring_area(b["polygons"][0]["outer"]) >= ring_area(poly["outer"])
        for b in payload["boroughs"]
        for poly in b["polygons"]
    )
    check("each outer ring >= its holes; first polygon is the largest", outer_ok)

    mh = next((x for x in payload["boroughs"] if x["name"] == "Manhattan"), None)
    si = next((x for x in payload["boroughs"] if x["name"] == "Staten Island"), None)
    mh_bb = ring_bbox([p for r in iter_rings(mh) for p in r]) if mh else None
    si_bb = ring_bbox([p for r in iter_rings(si) for p in r]) if si else None
    mh_outer = ring_bbox(mh["polygons"][0]["outer"]) if mh else None
    # Manhattan Island proper against the expected window.
    mh_ok = bool(mh_outer) and -74.05 <= mh_outer[0] <= -74.00 and -73.93 <= mh_outer[2] <= -73.88 \
        and 40.69 <= mh_outer[1] <= 40.71 and 40.86 <= mh_outer[3] <= 40.89
    # Whole borough: islands pull the envelope out, but only by a little.
    mh_all_ok = bool(mh_bb) and -74.07 <= mh_bb[0] <= -74.00 and -73.93 <= mh_bb[2] <= -73.88 \
        and 40.67 <= mh_bb[1] <= 40.71 and 40.86 <= mh_bb[3] <= 40.89
    si_ok = bool(si_bb) and -74.27 <= si_bb[0] <= -74.23 and -74.07 <= si_bb[2] <= -74.03 \
        and 40.48 <= si_bb[1] <= 40.51 and 40.62 <= si_bb[3] <= 40.66
    check("Manhattan Island bbox ~ lon -74.05..-73.90, lat 40.70..40.88", mh_ok,
          f"{mh_outer[0]:.5f}..{mh_outer[2]:.5f}, {mh_outer[1]:.5f}..{mh_outer[3]:.5f}" if mh_outer else "")
    check("Manhattan bbox (incl. islands) within 0.03 deg of expected", mh_all_ok)
    check("Staten Island bbox ~ lon -74.26..-74.05, lat 40.49..40.65", si_ok,
          f"{si_bb[0]:.5f}..{si_bb[2]:.5f}, {si_bb[1]:.5f}..{si_bb[3]:.5f}" if si_bb else "")

    try:
        reread = json.loads(OUT_PATH.read_text(encoding="utf-8"))
        reparsed = (
            reread["source"] == SOURCE
            and reread["bbox"] == payload["bbox"]
            and len(reread["boroughs"]) == 5
            and all(set(b) == {"name", "label", "polygons"} for b in reread["boroughs"])
        )
        check("json.load re-read + schema ok", reparsed)
    except Exception as exc:  # noqa: BLE001
        check("json.load re-read + schema ok", False, f"{type(exc).__name__}: {exc}")

    failed = [c[0] for c in checks if not c[1]]
    print()
    if failed:
        print(f"RESULT: FAILED ({len(failed)} check(s)): " + "; ".join(failed))
        raise SystemExit(1)
    print(f"RESULT: ALL {len(checks)} CHECKS PASSED")
    print(f"size budget: {size / 1024:.1f} KB / 120 KB")


if __name__ == "__main__":
    main()
