"""Rain-intensity bins and the extreme-rain event list.

The paper's main model *removes* anomaly days (holidays, service disruptions,
>=25 mm storms), which throws away the operational case people care about most:
what actually happens on a storm day.  This script keeps those days and reports
them as a separate descriptive branch.

Definitions
-----------
* weekday = Mon-Fri (weekend is a different demand regime)
* baseline = weekday, non-anomaly, rain < 0.1 mm
* bins     = weekday days by daily rain: dry / light (<5) / moderate (<25) / heavy (>=25)
* CI       = percentile bootstrap (2000 resamples) of the bin/base ratio,
             resampling bin days and baseline days independently

Output: web/public/data/storm.json
"""
from __future__ import annotations

import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "web" / "public" / "data"
DIST = ROOT / "web" / "dist" / "data"
random.seed(20241209)
REPS = 2000


def mean(xs: list[float]) -> float:
    return sum(xs) / len(xs)


def boot_ratio(heavy: list[float], base: list[float]) -> tuple[float, float]:
    out = []
    for _ in range(REPS):
        h = [random.choice(heavy) for _ in range(len(heavy))]
        b = [random.choice(base) for _ in range(len(base))]
        out.append(mean(h) / mean(b) - 1)
    out.sort()
    return out[int(REPS * 0.025)] * 100, out[int(REPS * 0.975)] * 100


def main() -> None:
    days = json.loads((PUBLIC / "daily.json").read_text(encoding="utf-8"))
    wd = [d for d in days if d["dow"] < 5]
    base_days = [d for d in wd if (d.get("rain_mm") or 0) < 0.1 and not d.get("is_anomaly")]
    base = [d["total"] for d in base_days]
    base_mean = mean(base)

    def bucket(d: dict) -> str:
        r = d.get("rain_mm") or 0
        if r < 0.1:
            return "dry"
        if r < 5:
            return "light"
        if r < 25:
            return "moderate"
        return "heavy"

    groups: dict[str, list[dict]] = {"dry": [], "light": [], "moderate": [], "heavy": []}
    for d in wd:
        groups[bucket(d)].append(d)

    labels = {"dry": "无雨 <0.1", "light": "小雨 0.1–5", "moderate": "中雨 5–25",
              "heavy": "暴雨 ≥25（全部）", "heavy_clean": "暴雨（剔假日）"}
    bins = []
    for key in ("dry", "light", "moderate", "heavy", "heavy_clean"):
        if key == "heavy":
            rows = groups["heavy"]
        elif key == "heavy_clean":
            rows = [d for d in groups["heavy"] if "holiday" not in (d.get("anomaly_reason") or "")]
        else:
            rows = [d for d in groups[key] if not d.get("is_anomaly")]
        vals = [d["total"] for d in rows]
        if not vals:
            continue
        lo, hi = boot_ratio(vals, base)
        bins.append({
            "key": key,
            "label": labels[key],
            "n": len(vals),
            "mean": round(mean(vals), 1),
            "pct": round((mean(vals) / base_mean - 1) * 100, 2),
            "lo": round(lo, 2),
            "hi": round(hi, 2),
            "anomalies": sum(1 for d in rows if d.get("is_anomaly")),
        })

    events = []
    for d in groups["heavy"]:
        events.append({
            "date": d["date"],
            "rain": round(d.get("rain_mm") or 0, 1),
            "snow": round(d.get("snow_mm") or 0, 1),
            "total": round(d["total"]),
            "pct": round((d["total"] / base_mean - 1) * 100, 1),
            "reason": d.get("anomaly_reason") or "",
            "temp": d.get("temp_avg"),
        })

    payload = {
        "source": "web/public/data/daily.json + data/raw/meteo_year.json (Open-Meteo ERA5)",
        "note": "weekday only; baseline = non-anomaly dry weekdays; CI = 2000x bootstrap of the ratio; "
                "storm days kept on purpose (they are excluded from the main regression)",
        "baselineMean": round(base_mean, 1),
        "baselineN": len(base),
        "bins": bins,
        "events": events,
        "heavyExHoliday": round(mean([e["total"] for e in groups["heavy"] if "holiday" not in (e.get("anomaly_reason") or "")]) / base_mean * 100 - 100, 1)
        if any("holiday" not in (e.get("anomaly_reason") or "") for e in groups["heavy"]) else None,
    }

    for out in (PUBLIC / "storm.json", DIST / "storm.json"):
        out.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    for b in bins:
        print(f"{b['label']:<12} n={b['n']:>3}  {b['pct']:+.1f}%  [{b['lo']:+.1f}, {b['hi']:+.1f}]  异常 {b['anomalies']}")
    print(f"heavy ex-holiday {payload['heavyExHoliday']:+.1f}%   events {len(events)}")


if __name__ == "__main__":
    main()
