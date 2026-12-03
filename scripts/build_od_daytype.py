"""Build web/public/data/od.json from the Monday/Saturday day-type slices.

Why day types: the O-D table has no calendar dates.  Each row is a
(month, day_of_week, hour) average, so the finest day-level unit is a
"day type".  We keep Monday as the weekday proxy and Saturday as the
weekend proxy, four months (Mar/Jun/Sep/Dec), morning (7-9) and
evening (17-19) peaks.

Input : data/raw/od/daytype/od_2024_m{03,06,09,12}_{mon,sat}_{am,pm}.json
        data/raw/od/od_2024_m*_{am,pm}.json   (carry the id -> name/coords map)
Output: web/public/data/od.json (+ dist copy)
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "od"
DAY = RAW / "daytype"
PUBLIC = ROOT / "web" / "public" / "data"
DIST = ROOT / "web" / "dist" / "data"
MONTHS = (3, 6, 9, 12)
KEYS = [("Monday", "mon"), ("Saturday", "sat")]
KEEP = 5000  # pairs per slice; one early file held 20k, re-trimmed here for a uniform caliber

CORE_LAT = 40.764  # Manhattan south of 59 St: the CBD destination proxy
CORE_LON = (-74.05, -73.90)


def load_station_map() -> dict[str, dict]:
    """id -> {name, lat, lon}, harvested from the corridor slices."""
    out: dict[str, dict] = {}
    for path in sorted(RAW.glob("od_2024_m*_*.json")):
        if path.parent != RAW:
            continue
        for row in json.loads(path.read_text(encoding="utf-8")):
            for side in ("origin", "destination"):
                sid = row[f"{side}_station_complex_id"]
                if sid not in out:
                    out[sid] = {
                        "name": row[f"{side}_station_complex_name"],
                        "lat": float(row[f"{side}_latitude"]),
                        "lon": float(row[f"{side}_longitude"]),
                    }
    return out


def main() -> None:
    stations = {s["name"].split(" (")[0]: s for s in json.loads((PUBLIC / "stations.json").read_text(encoding="utf-8"))}
    smap = load_station_map()

    total: dict[tuple[str, str], float] = defaultdict(float)
    counts: dict[tuple[str, str], int] = defaultdict(int)
    pairs: dict[tuple[str, str], dict[tuple[str, str], float]] = defaultdict(lambda: defaultdict(float))
    slices: list[dict] = []

    for month in MONTHS:
        for dow, tag in KEYS:
            for peak in ("am", "pm"):
                path = DAY / f"od_2024_m{month:02d}_{tag}_{peak}.json"
                data = json.loads(path.read_text(encoding="utf-8"))
                rows = data["rows"]
                if len(rows) > KEEP:
                    rows = sorted(rows, key=lambda r: -r[2])[:KEEP]
                kept = sum(r[2] for r in rows)
                slices.append({
                    "month": month, "dow": tag, "peak": peak,
                    "pairs": len(rows), "kept": round(kept, 1), "total": round(float(data["total"]), 1),
                    "coverage": round(kept / float(data["total"]), 4) if data["total"] else None,
                })
                key = (tag, peak)
                total[key] += data["total"]
                counts[key] += 1
                for o, d, v in rows:
                    pairs[key][(o, d)] += v

    def avg_total(tag: str, peak: str) -> float:
        n = max(1, counts[(tag, peak)])
        return total[(tag, peak)] / n

    def top_pairs(tag: str, peak: str, n: int = 150) -> list[dict]:
        rows = []
        for (o, d), v in sorted(pairs[(tag, peak)].items(), key=lambda kv: -kv[1])[:n]:
            so, sd = smap.get(o), smap.get(d)
            if not so or not sd:
                continue
            rows.append({
                "o": so["name"], "d": sd["name"],
                "lon": round(so["lon"], 6), "lat": round(so["lat"], 6),
                "dlon": round(sd["lon"], 6), "dlat": round(sd["lat"], 6),
                "v": round(v / max(1, counts[(tag, peak)]), 1),
            })
        return rows

    am = top_pairs("mon", "am")
    pm = top_pairs("mon", "pm")

    # Destination core share from the untruncated per-destination totals (all day types).
    core = dest_all = 0.0
    months_seen = 0
    for path in sorted(RAW.glob("totals_2024_m*_am_d.json")):
        months_seen += 1
        for row in json.loads(path.read_text(encoding="utf-8")):
            info = smap.get(row["id"])
            if not info:
                continue
            v = float(row["riders"])
            dest_all += v
            if info["lat"] <= CORE_LAT and CORE_LON[0] <= info["lon"] <= CORE_LON[1]:
                core += v
    core_share = core / dest_all if dest_all else None

    # Rain sensitivity weighted by morning origins vs. plain station mean.
    num = den = 0.0
    for row in am:
        base = row["o"].split(" (")[0]
        st = stations.get(base)
        if not st or st.get("rain_pct") is None:
            continue
        num += row["v"] * st["rain_pct"]
        den += row["v"]
    rider_rain = num / den if den else None
    station_rain = sum(s["rain_pct"] for s in stations.values() if s.get("rain_pct") is not None) / max(
        1, sum(1 for s in stations.values() if s.get("rain_pct") is not None))

    mon_am, mon_pm = avg_total("mon", "am"), avg_total("mon", "pm")
    sat_am, sat_pm = avg_total("sat", "am"), avg_total("sat", "pm")

    # Weekday totals from the untruncated per-station totals (Mon-Fri sums, 4 months).
    wd_am = wd_pm = 0.0
    wd_months = 0
    for path in sorted(RAW.glob("totals_2024_m*_am_o.json")):
        wd_months += 1
        wd_am += sum(float(r["riders"]) for r in json.loads(path.read_text(encoding="utf-8")))
    for path in sorted(RAW.glob("totals_2024_m*_pm_o.json")):
        wd_pm += sum(float(r["riders"]) for r in json.loads(path.read_text(encoding="utf-8")))
    wd_am /= max(1, wd_months) * 5
    wd_pm /= max(1, wd_months) * 5

    payload = {
        "source": "MTA Subway Origin-Destination Ridership Estimate: 2024 (data.ny.gov jsu2-fbtj)",
        "note": ("day-type means: Monday = weekday proxy, Saturday = weekend proxy; "
                 "Mar/Jun/Sep/Dec 2024; peaks 7-9 and 17-19; corridors from top-5000 pairs"),
        "am": am,
        "pm": pm,
        "amTotal": round(wd_am, 1),
        "pmTotal": round(wd_pm, 1),
        "monday": {"amTotal": round(mon_am, 1), "pmTotal": round(mon_pm, 1)},
        "coreShare": round(core_share, 4) if core_share else None,
        "riderRain": round(rider_rain, 2) if rider_rain is not None else None,
        "stationRain": round(station_rain, 2),
        "slices": slices,
        "coverageAvg": round(
            sum(s["kept"] for s in slices) / max(1.0, sum(s["total"] for s in slices)), 4
        ),
        "weekend": {
            "amTotal": round(sat_am, 1),
            "pmTotal": round(sat_pm, 1),
            "amRatio": round(sat_am / wd_am, 3) if wd_am else None,
            "pmRatio": round(sat_pm / wd_pm, 3) if wd_pm else None,
        },
    }

    for out in (PUBLIC / "od.json", DIST / "od.json"):
        out.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    print(f"weekday AM {wd_am:,.0f}  PM {wd_pm:,.0f}")
    print(f"weekend AM {sat_am:,.0f} ({sat_am / wd_am:.1%})  PM {sat_pm:,.0f} ({sat_pm / wd_pm:.1%})")
    print(f"core share {payload['coreShare']:.1%}  rider rain {payload['riderRain']}%  "
          f"station rain {payload['stationRain']}%")
    print(f"top corridor: {am[0]['o']} -> {am[0]['d']} {am[0]['v']:,.0f}")


if __name__ == "__main__":
    main()

