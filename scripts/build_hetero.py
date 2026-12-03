"""Station rain sensitivity by size band and by borough, with bootstrap CIs.

stations.json carries `rain_pct` (percent change in daily entries on rain days,
station-level, fitted by the pipeline).  The README only compared two crude
size groups; this keeps five size bands and the five boroughs, and puts a
percentile-bootstrap CI on each median so small groups are not over-read.

Output: web/public/data/hetero.json
"""
from __future__ import annotations

import json
import random
import statistics as st
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "web" / "public" / "data"
DIST = ROOT / "web" / "dist" / "data"
random.seed(20241209)
REPS = 2000

SIZE_BANDS = [
    ("lt5k", "<5k", lambda v: v < 5000),
    ("5to10k", "5–10k", lambda v: 5000 <= v < 10000),
    ("10to20k", "10–20k", lambda v: 10000 <= v < 20000),
    ("20to35k", "20–35k", lambda v: 20000 <= v < 35000),
    ("ge35k", "≥35k", lambda v: v >= 35000),
]
BOROUGH_CN = {
    "Manhattan": "曼哈顿", "Brooklyn": "布鲁克林", "Queens": "皇后区",
    "Bronx": "布朗克斯", "Staten Island": "斯塔滕岛",
}


def boot_median_ci(vals: list[float]) -> tuple[float, float]:
    out = []
    for _ in range(REPS):
        s = [random.choice(vals) for _ in range(len(vals))]
        out.append(st.median(s))
    out.sort()
    return out[int(REPS * 0.025)], out[int(REPS * 0.975)]


def describe(vals: list[float]) -> dict:
    lo, hi = boot_median_ci(vals)
    vals = sorted(vals)
    q1 = vals[int(len(vals) * 0.25)]
    q3 = vals[int(len(vals) * 0.75)]
    return {
        "n": len(vals),
        "median": round(st.median(vals), 2),
        "lo": round(lo, 2),
        "hi": round(hi, 2),
        "q1": round(q1, 2),
        "q3": round(q3, 2),
    }


def main() -> None:
    stations = json.loads((PUBLIC / "stations.json").read_text(encoding="utf-8"))
    rows = [s for s in stations if s.get("rain_pct") is not None and s.get("avg_daily")]
    print(f"{len(rows)} / {len(stations)} stations with rain_pct and avg_daily")

    bands = []
    for key, label, test in SIZE_BANDS:
        vals = [s["rain_pct"] for s in rows if test(s["avg_daily"])]
        if not vals:
            continue
        d = describe(vals)
        d.update({"key": key, "label": label, "avgDaily": round(st.mean(s["avg_daily"] for s in rows if test(s["avg_daily"])))})
        bands.append(d)
        print(f"{label:<8} n={d['n']:>3}  median {d['median']:+.2f}%  [{d['lo']:+.2f}, {d['hi']:+.2f}]")

    boroughs = []
    for name, cn in BOROUGH_CN.items():
        vals = [s["rain_pct"] for s in rows if s.get("borough") == name]
        if not vals:
            continue
        d = describe(vals)
        d.update({"key": name, "label": cn})
        boroughs.append(d)
        print(f"{cn:<6} n={d['n']:>3}  median {d['median']:+.2f}%  [{d['lo']:+.2f}, {d['hi']:+.2f}]")

    payload = {
        "source": "web/public/data/stations.json (rain_pct from the station regression)",
        "note": "median of station-level rain_pct; CI = 2000x bootstrap of the median; "
                "size bands use avg_daily entries",
        "overall": describe([s["rain_pct"] for s in rows]),
        "bands": bands,
        "boroughs": boroughs,
    }
    for out in (PUBLIC / "hetero.json", DIST / "hetero.json"):
        out.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("overall", payload["overall"])


if __name__ == "__main__":
    main()
