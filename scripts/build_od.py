"""Build the O-D summary used by the web app and the paper.

Inputs
  data/raw/od/od_2024_m{01..12}_{am,pm}.json    top-1200 pair slices (scripts/fetch_od.py)
  data/raw/od/totals_2024_m{03,06,09,12}_{am,pm}_{o,d}.json   full totals by complex id
  web/public/data/stations.json                  our 424 complexes

Outputs
  web/public/data/od.json         top corridors + headline shares (UI)
  data/processed/od_summary.json  printable stats (paper)

Conventions
  * A monthly slice is the sum over the 5 weekdays and the 3 peak hours of
    "estimated_average_ridership", i.e. the average weekday peak-period flow
    for that month.  Averaging the available months gives the average weekday.
  * Pair lists are truncated to the top 1,200 per slice, so totals and shares
    come from the full per-station totals instead; pairs are only used for
    corridor ranking (the head of the distribution, unaffected by truncation).
"""

from __future__ import annotations

import json
import math
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "od"
STATIONS = ROOT / "web" / "public" / "data" / "stations.json"
OUT_WEB = ROOT / "web" / "public" / "data" / "od.json"
OUT_PROC = ROOT / "data" / "processed" / "od_summary.json"

GRID = 0.01
MAX_DIST_M = 260.0


def hav_m(lat1, lon1, lat2, lon2) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


class Matcher:
    def __init__(self, stations: list[dict]) -> None:
        self.stations = stations
        self.grid: dict[tuple[int, int], list[dict]] = defaultdict(list)
        for s in stations:
            self.grid[(int(s["lat"] / GRID), int(s["lon"] / GRID))].append(s)
        self.cache: dict[tuple[str, float, float], dict | None] = {}

    def match(self, name: str, lat: float, lon: float) -> dict | None:
        key = (name, round(lat, 5), round(lon, 5))
        if key in self.cache:
            return self.cache[key]
        base = name.split(" (")[0]
        hit = next((s for s in self.stations if s["name"] == base), None)
        if hit is None:
            gx, gy = int(lat / GRID), int(lon / GRID)
            best, bestd = None, 1e9
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for s in self.grid.get((gx + dx, gy + dy), []):
                        d = hav_m(lat, lon, s["lat"], s["lon"])
                        if d < bestd:
                            best, bestd = s, d
            hit = best if bestd <= MAX_DIST_M else None
        self.cache[key] = hit
        return hit


def load_pairs() -> tuple[dict[str, list[dict]], dict[str, dict], dict[str, int]]:
    """Return per-peak averaged pair flows, id→station info, months used."""
    acc: dict[str, dict[tuple[str, str], float]] = {"am": defaultdict(float), "pm": defaultdict(float)}
    months_seen: dict[str, set[int]] = {"am": set(), "pm": set()}
    ids: dict[str, dict] = {}
    for path in sorted(RAW.glob("od_2024_m*_*.json")):
        month = int(path.stem.split("_m")[1][:2])
        peak = path.stem.rsplit("_", 1)[1]
        months_seen[peak].add(month)
        for row in json.loads(path.read_text(encoding="utf-8")):
            o, d = row["origin_station_complex_name"], row["destination_station_complex_name"]
            acc[peak][(o, d)] += float(row["riders"])
            ids[row["origin_station_complex_id"]] = {
                "name": o, "lat": float(row["origin_latitude"]), "lon": float(row["origin_longitude"]),
            }
            ids[row["destination_station_complex_id"]] = {
                "name": d, "lat": float(row["destination_latitude"]), "lon": float(row["destination_longitude"]),
            }
    pairs = {
        peak: {k: v / (max(1, len(months_seen[peak])) * 5) for k, v in bucket.items()}
        for peak, bucket in acc.items()
    }
    return pairs, ids, {"am": len(months_seen["am"]), "pm": len(months_seen["pm"])}


def load_totals(matcher: Matcher, ids: dict[str, dict]) -> dict:
    """Average weekday peak totals and per-station flows from the id-grouped totals."""
    out = {"am_total": 0.0, "pm_total": 0.0, "am_dest": defaultdict(float), "pm_orig": defaultdict(float),
           "am_orig": defaultdict(float), "months": 0}
    files = sorted(RAW.glob("totals_2024_m*_*.json"))
    per_month: dict[int, dict] = defaultdict(dict)
    for path in files:
        stem = path.stem  # totals_2024_m03_am_o
        parts = stem.split("_")
        month, peak, side = int(parts[2][1:]), parts[3], parts[4]
        per_month[month][(peak, side)] = json.loads(path.read_text(encoding="utf-8"))
    months = sorted(per_month)
    out["months"] = len(months)
    for month in months:
        slices = per_month[month]
        for (peak, side), rows in slices.items():
            for row in rows:
                info = ids.get(row["id"])
                if not info:
                    continue
                st = matcher.match(info["name"], info["lat"], info["lon"])
                if st is None:
                    continue
                v = float(row["riders"])
                if side == "o":
                    out[f"{peak}_total"] += v
                    if peak == "am":
                        out["am_orig"][st["name"]] += v
                else:
                    if peak == "am":
                        out["am_dest"][st["name"]] += v
                    if peak == "pm":
                        out["pm_orig"][st["name"]] += v
    # each slice sums the 5 weekdays; divide by weekdays to get a per-weekday mean
    n = max(1, len(months)) * 5
    for k in ("am_total", "pm_total"):
        out[k] /= n
    for k in ("am_orig", "am_dest", "pm_orig"):
        out[k] = {name: v / n for name, v in out[k].items()}
    return out


def main() -> None:
    stations = json.loads(STATIONS.read_text(encoding="utf-8"))
    if isinstance(stations, dict):
        stations = stations["stations"]
    by_name = {s["name"]: s for s in stations}
    matcher = Matcher(stations)

    pairs, ids, months = load_pairs()
    totals = load_totals(matcher, ids)

    matched: dict[str, list[dict]] = {"am": [], "pm": []}
    dropped = 0
    info_by_name: dict[str, dict] = {}
    for info in ids.values():
        info_by_name.setdefault(info["name"], info)

    def resolve(name: str) -> dict | None:
        hit = by_name.get(name.split(" (")[0])
        if hit is not None:
            return hit
        info = info_by_name.get(name)
        return matcher.match(info["name"], info["lat"], info["lon"]) if info else None

    for peak, bucket in pairs.items():
        for (o, d), riders in bucket.items():
            so, sd = resolve(o), resolve(d)
            if so is None or sd is None or so["name"] == sd["name"]:
                dropped += 1
                continue
            matched[peak].append({
                "o": so["name"], "d": sd["name"],
                "lon": so["lon"], "lat": so["lat"], "dlon": sd["lon"], "dlat": sd["lat"],
                "v": round(riders, 1),
            })
        matched[peak].sort(key=lambda r: -r["v"])

    am_total = totals["am_total"]
    pm_total = totals["pm_total"]
    manhattan_core = {s["name"] for s in stations if s["borough"] == "Manhattan" and s["lat"] < 40.775}
    am_core = sum(v for n, v in totals["am_dest"].items() if n in manhattan_core) / max(1e-9, sum(totals["am_dest"].values()))

    rain = {s["name"]: s["rain_pct"] for s in stations if s.get("rain_pct") is not None}
    num = sum(v * rain[n] for n, v in totals["am_orig"].items() if n in rain)
    den = sum(v for n, v in totals["am_orig"].items() if n in rain)
    rider_rain = num / den if den else float("nan")
    station_mean = sum(rain.values()) / len(rain)

    pm_map = {(p["o"], p["d"]): p["v"] for p in matched["pm"]}
    one_way = [
        (p, pm_map.get((p["d"], p["o"]), 0.0)) for p in matched["am"][:600]
    ]
    one_way.sort(key=lambda t: -t[0]["v"])
    examples = [
        {"o": p["o"], "d": p["d"], "am": round(p["v"]), "reverse": round(rv),
         "ratio": round(rv / p["v"], 2) if p["v"] else None}
        for p, rv in one_way[:12]
    ]

    summary = {
        "source": "MTA Subway Origin-Destination Ridership Estimate: 2024 (data.ny.gov jsu2-fbtj)",
        "note": "weekday 7-9 / 17-19; 12-month mean for corridors, 4-month mean for totals",
        "months_pairs": months,
        "months_totals": totals["months"],
        "am_total": round(am_total),
        "pm_total": round(pm_total),
        "am_core_share": round(am_core, 4),
        "rider_weighted_rain_pct": round(rider_rain, 3),
        "station_mean_rain_pct": round(station_mean, 3),
        "top_am": matched["am"][:40],
        "top_pm": matched["pm"][:40],
        "one_way": examples,
    }
    OUT_PROC.parent.mkdir(parents=True, exist_ok=True)
    OUT_PROC.write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")

    web = {
        "source": summary["source"],
        "note": summary["note"],
        "am": matched["am"][:150],
        "pm": matched["pm"][:150],
        "amTotal": round(am_total),
        "pmTotal": round(pm_total),
        "coreShare": round(am_core, 4),
        "riderRain": round(rider_rain, 2),
        "stationRain": round(station_mean, 2),
    }
    OUT_WEB.write_text(json.dumps(web, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"months pairs={months} totals={totals['months']}  dropped={dropped}")
    print(f"AM total {am_total:,.0f}   PM total {pm_total:,.0f}")
    print(f"AM -> Manhattan core {am_core:.1%}")
    print(f"rider-weighted rain {rider_rain:.2f}%  (station mean {station_mean:.2f}%)")
    print(f"wrote {OUT_WEB.relative_to(ROOT)} ({OUT_WEB.stat().st_size/1024:.1f} KB)")
    for p in matched["am"][:8]:
        print(f"  {p['v']:8.0f}  {p['o']} -> {p['d']}")


if __name__ == "__main__":
    main()
