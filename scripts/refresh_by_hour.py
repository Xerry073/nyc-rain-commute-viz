"""重算 network_hourly.json 的 by_hour：工作日/周末 × 晴/雨 四组，保留 rain_effect 两套。

只读 data/raw 与 web/public/data/daily.json，不依赖 numpy。
"""
import glob
import json
import os
import statistics

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "web", "public", "data", "network_hourly.json")
RAIN_THRESHOLD_MM = 0.1


def load_hourly():
    totals = {}
    for f in sorted(glob.glob(os.path.join(ROOT, "data", "raw", "mta__network_hourly_*.json"))):
        for row in json.load(open(f, encoding="utf-8")):
            key = (row["d"][:10], int(row["hh"]))
            totals[key] = totals.get(key, 0.0) + float(row["r"])
    by_day = {}
    for (d, h), v in totals.items():
        by_day.setdefault(d, {})[h] = v
    return by_day


def main():
    flags = {x["date"]: x for x in json.load(open(os.path.join(ROOT, "web", "public", "data", "daily.json"),
                                                  encoding="utf-8"))}
    prof = {"wd_dry": {}, "wd_rain": {}, "we_dry": {}, "we_rain": {}}
    counts = {"wd_dry": 0, "wd_rain": 0, "we_dry": 0, "we_rain": 0}
    for d, hs in load_hourly().items():
        f = flags.get(d)
        if not f or f.get("is_anomaly"):
            continue
        rain = (f.get("rain_mm") or 0.0) >= RAIN_THRESHOLD_MM
        key = ("wd_" if f["dow"] < 5 else "we_") + ("rain" if rain else "dry")
        counts[key] += 1
        for h, v in hs.items():
            prof[key].setdefault(h, []).append(v)

    def mean(key, h):
        vals = prof[key].get(h)
        return round(statistics.mean(vals), 0) if vals else None

    by_hour = []
    for h in range(24):
        we = prof["we_dry"].get(h, []) + prof["we_rain"].get(h, [])
        by_hour.append({
            "hour": h,
            "weekday_dry": mean("wd_dry", h),
            "weekday_rain": mean("wd_rain", h),
            "weekend_dry": mean("we_dry", h),
            "weekend_rain": mean("we_rain", h),
            "weekend": round(statistics.mean(we), 0) if we else 0,
        })

    data = json.load(open(OUT, encoding="utf-8"))
    data["by_hour"] = by_hour
    json.dump(data, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))

    print("天数", counts)
    for r in by_hour:
        if r["hour"] in (7, 8, 9, 17, 18, 19):
            print(r["hour"], r["weekday_dry"], r["weekday_rain"], r["weekend_dry"], r["weekend_rain"])


if __name__ == "__main__":
    main()
