"""数据管道入口（NYC）：抓取 → 清洗 → 特征 → 落盘。

用法：
    python -m pipeline.build_dataset            # 用缓存
    python -m pipeline.build_dataset --force    # 强制重抓
"""
from __future__ import annotations

import json
import statistics
import sys
import time
from datetime import date, timedelta

from pipeline import features as F
from pipeline.config import (
    CITY, CITIBIKE_MONTHS, HUB_MIN_DAILY, HUB_MIN_LINES, MONTHS,
    PROCESSED, RAIN_THRESHOLD_MM, YEAR,
)
from pipeline.sources import citibike, gtfs, landmarks, meteo, mta


def save(name: str, obj) -> None:
    p = PROCESSED / name
    p.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
    print(f"    → {name:<28} {p.stat().st_size / 1024:>8.1f} KB")


def step(title: str) -> None:
    print("\n" + "=" * 72)
    print(f" {title}")
    print("=" * 72)


def main(force: bool = False) -> int:
    t0 = time.time()

    # ---------------------------------------------------------------- 气象
    step("L0-1 气象（Open-Meteo，真实再分析）")
    try:
        wx = meteo.YearWeather().fetch(force=force, timeout=180)
        weather = meteo.parse_hourly(wx)
        print(f"    [ok] {len(weather)} 小时")
    except Exception as e:  # noqa: BLE001
        print(f"    [!!] 气象失败：{str(e)[:120]}")
        return 1

    # ---------------------------------------------------------------- GTFS
    step("L0-2 GTFS 时刻表（真实站间运行时间）")
    try:
        g = gtfs.parse(force=force)
    except Exception as e:  # noqa: BLE001
        print(f"    [!!] GTFS 失败：{str(e)[:120]}")
        return 1

    # ---------------------------------------------------------------- MTA
    step("L0-3 MTA 分时客流（Socrata 服务端聚合）")
    stations_raw = mta.fetch_stations(force=force)
    print(f"    [ok] 复合站 {len(stations_raw)} 个")

    daily_chunks, hourly_chunks, week_chunks = [], [], []

    # 站×日：按 3 天分片（实测单次扫描越小越快，大窗口会被限流）
    ranges = mta.chunk_ranges(YEAR, 3)
    print(f"    站×日 分片 {len(ranges)} 个（每片 3 天）")
    for i, (start, end) in enumerate(ranges, 1):
        try:
            daily_chunks.append(mta.fetch_station_daily_range(start, end, force=force))
        except Exception as e:  # noqa: BLE001
            print(f"    [!!] 站×日 {start} 失败：{str(e)[:80]}")
        if i % 10 == 0 or i == len(ranges):
            print(f"    [ok] 站×日进度 {i}/{len(ranges)}")
        time.sleep(0.8)

    # 全网×时：一个月仅 744 行，快
    for m in MONTHS:
        try:
            hourly_chunks.append(mta.fetch_network_hourly(YEAR, m, force=force))
            print(f"    [ok] 全网×时 {YEAR}-{m:02d}  {len(hourly_chunks[-1]):,} 行")
        except Exception as e:  # noqa: BLE001
            print(f"    [!!] 全网×时 {YEAR}-{m:02d} 失败：{str(e)[:90]}")
        time.sleep(0.8)

    # 站×时：4 个代表性周，逐日取再本地求和
    rep_days = []
    for start, _end in mta.STATION_HOUR_WEEKS:
        d0 = date.fromisoformat(start)
        rep_days.extend((d0 + timedelta(days=k)).isoformat() for k in range(7))
    print(f"    站×时 代表日 {len(rep_days)} 天")
    for i, day in enumerate(rep_days, 1):
        try:
            week_chunks.append(mta.fetch_station_hour_day(day, force=force))
        except Exception as e:  # noqa: BLE001
            print(f"    [!!] 站×时 {day} 失败：{str(e)[:80]}")
        if i % 7 == 0 or i == len(rep_days):
            print(f"    [ok] 站×时进度 {i}/{len(rep_days)}")
        time.sleep(0.6)

    for start, end in mta.STATION_HOUR_WEEKS:
        try:
            week_chunks.append(mta.fetch_station_hour(start, end, force=force))
            print(f"    [ok] 代表周 {start} 站×时 {len(week_chunks[-1]):,} 行")
        except Exception as e:  # noqa: BLE001
            print(f"    [!!] 代表周 {start} 失败：{str(e)[:90]}")

    # ---------------------------------------------------------------- 清洗
    step("L1 清洗与聚合")
    weather_d = F.weather_daily(weather)
    print(f"    [ok] 气象日聚合 {len(weather_d)} 天")

    daily = F.merge_station_daily(daily_chunks)
    net_hourly = F.merge_network_hourly(hourly_chunks)
    hourly_prof = F.station_hour_profile(week_chunks)
    print(f"    [ok] 站×日 {len(daily)} 站；全网×时 {len(net_hourly)} 天；"
          f"站×时 {len(hourly_prof)} 站")

    daily_totals = {d: sum(hs.values()) for d, hs in net_hourly.items()}
    # 用站级数据校核全网日总量（两条路径应接近）
    daily_totals_from_st = {}
    for sid, series in daily.items():
        for d, v in series.items():
            daily_totals_from_st[d] = daily_totals_from_st.get(d, 0.0) + v["r"]
    drift = 0.0
    if daily_totals and daily_totals_from_st:
        a = statistics.mean(daily_totals.values())
        b = statistics.mean(daily_totals_from_st.values())
        drift = abs(a - b) / max(a, b) * 100
        print(f"    [校验] 全网日中位 {a:,.0f} vs 站级汇总中位 {b:,.0f}，偏差 {drift:.2f}%")

    flags = F.anomaly_flags(daily_totals_from_st or daily_totals, weather_d)
    n_anom = sum(1 for f in flags.values() if f["is_anomaly"])
    by_reason: dict[str, int] = {}
    for f in flags.values():
        for r in (f["anomaly_reason"].split(",") if f["anomaly_reason"] else []):
            by_reason[r] = by_reason.get(r, 0) + 1
    print(f"    [ok] 异常日 {n_anom} / {len(flags)} 天：{by_reason}")

    # ---------------------------------------------------------------- 特征
    step("L2 特征工程")
    reach_map = F.reachability(g, weather_d)

    rows = F.station_metrics(stations_raw, daily, flags, weather_d, reach_map, g)
    rows = F.add_peak_and_score(rows, hourly_prof)

    # 交通枢纽标记：300 m 内可用线路数 + 日均客流 双条件
    n_hub = 0
    for r in rows:
        r["is_hub"] = 1 if ((r.get("n_lines") or 0) >= HUB_MIN_LINES
                            and (r.get("avg_daily") or 0) >= HUB_MIN_DAILY) else 0
        n_hub += r["is_hub"]
    print(f"    [ok] 交通枢纽 {n_hub} 个"
          f"（300m 内 ≥{HUB_MIN_LINES} 线 且 日均 ≥{HUB_MIN_DAILY:,}）")
    print(f"    [ok] 站点指标 {len(rows)} 行 × {len(rows[0])} 列")

    # 天气弹性（含/不含异常日，做敏感性对比）
    w_hour: dict[str, dict[int, dict]] = {}
    for w in weather:
        d, hh = (w.get("time") or "")[:10], int((w.get("time") or "T00")[11:13] or 0)
        w_hour.setdefault(d, {})[hh] = {"rain_mm": w.get("rain_mm") or 0.0,
                                        "temp_c": w.get("temp_c")}
    el_main = F.rain_elasticity(daily_totals_from_st, weather_d, flags, include_anomaly=False)
    el_all = F.rain_elasticity(daily_totals_from_st, weather_d, flags, include_anomaly=True)
    rain_hour = F.hourly_rain_effect(net_hourly, w_hour)
    rain_hour_adj = F.hourly_rain_effect_adjusted(net_hourly, w_hour, flags)

    if "error" not in el_main:
        r = el_main["rain_day"]
        print(f"    [ok] 降雨日效应 {r['pct']:+.2f}%  (t={r['t']}, p={r['p']}, "
              f"R²={el_main['r2']}, n={el_main['n']})")
    if rain_hour:
        worst = min(rain_hour, key=lambda x: x["pct"])
        best = max(rain_hour, key=lambda x: x["pct"])
        print(f"    [ok] 分时降雨效应：{worst['hour']:02d}时 {worst['pct']:+.1f}%；"
              f"{best['hour']:02d}时 {best['pct']:+.1f}%")

    # ---------------------------------------------------------------- Citi Bike
    step("L3 Citi Bike（双模式）")
    bike_months = {}
    for m in CITIBIKE_MONTHS:
        try:
            bike_months[m] = citibike.aggregate(m)
        except Exception as e:  # noqa: BLE001
            print(f"    [--] {m} 未就绪：{str(e)[:90]}")

    # 地铁站 300 m 内的单车行程量（决策 F）
    # 注意单位：Citi Bike 聚合是「月借车量」，而地铁指标是「日均进站」，
    # 必须先把月量折成日均（按月 30 天计），否则接驳比会被放大 30 倍。
    if bike_months and rows:
        bike_stations = []
        for bm in bike_months.values():
            bike_stations.extend(bm["stations"])
        n_month = len(bike_months)
        for r in rows:
            near = [b for b in bike_stations
                    if F.haversine_m(r["lon"], r["lat"], b["lon"], b["lat"]) <= 300]
            monthly = sum(b["starts"] for b in near) / n_month
            r["bike_daily"] = round(monthly / 30.0, 1)
            r["bike_ratio"] = round(r["bike_daily"] / r["avg_daily"], 4) if r["avg_daily"] else None
        matched = sum(1 for r in rows if r.get("bike_daily"))
        ratios = sorted(r["bike_ratio"] for r in rows if r.get("bike_ratio"))
        print(f"    [ok] 已为 {matched} 个地铁站匹配单车接驳量；"
              f"接驳比中位 {ratios[len(ratios) // 2]:.3f}" if ratios else "")

    # 单车 ↔ 地铁 OD 互补（起终点一侧接地铁、一侧不接）
    od_links = []
    if bike_months:
        lonlat = {b["id"]: (b["lon"], b["lat"]) for bm in bike_months.values()
                  for b in bm["stations"]}
        for bm in bike_months.values():
            for od in bm["od_top"][:400]:
                a, b = od["a"], od["b"]
                if a in lonlat and b in lonlat:
                    od_links.append({"a": a, "b": b, "n": od["n"],
                                     "month": bm["month"]})
        print(f"    [ok] OD 记录 {len(od_links)} 条")

    # ---------------------------------------------------------------- 落盘
    step("L4 落盘")

    # 网络日内曲线：工作日晴/雨、周末
    prof: dict[str, dict[int, list[float]]] = {"wd_dry": {}, "wd_rain": {},
                                               "we_dry": {}, "we_rain": {}}
    for d, hs in net_hourly.items():
        if flags.get(d, {}).get("is_anomaly"):
            continue
        rain_day = (weather_d.get(d, {}).get("rain_mm") or 0) >= RAIN_THRESHOLD_MM
        wd = F.weekday_of(d) < 5
        key = ("wd_" if wd else "we_") + ("rain" if rain_day else "dry")
        for h, v in hs.items():
            prof[key].setdefault(h, []).append(v)
    by_hour = []
    for h in range(24):
        by_hour.append({
            "hour": h,
            "weekday_dry": round(statistics.mean(prof["wd_dry"].get(h, [0])), 0),
            "weekday_rain": round(statistics.mean(prof["wd_rain"].get(h, [0])), 0)
            if prof["wd_rain"].get(h) else None,
            "weekend_dry": round(statistics.mean(prof["we_dry"].get(h, [0])), 0),
            "weekend_rain": round(statistics.mean(prof["we_rain"].get(h, [0])), 0)
            if prof["we_rain"].get(h) else None,
            "weekend": round(statistics.mean(
                (prof["we_dry"].get(h, []) + prof["we_rain"].get(h, [])) or [0]), 0),
        })

    matrix = [{"id": r["id"], "name": r["name"], "peak_ratio": r["peak_ratio"],
               "avg_daily": r["avg_daily"], "values": r["hourly_shape"]}
              for r in rows if r.get("hourly_shape")]

    save("stations.json", rows)
    save("cells.json", F.grid_cells(rows))
    save("lines.json", [{"id": ln["id"], "name": ln["name"], "color": ln["color"],
                         "desc": ln.get("desc", ""),
                         "stops": [{"id": s, "lon": _c(g, s)[0], "lat": _c(g, s)[1]}
                                   for s in ln["stops"]]} for ln in g["lines"]])
    save("network_hourly.json", {"by_hour": by_hour, "rain_effect": rain_hour,
                                 "rain_effect_adj": rain_hour_adj})
    save("station_hour.json", matrix)
    save("daily.json", [{"date": d, "total": round(t, 0),
                         "rain_mm": weather_d.get(d, {}).get("rain_mm"),
                         "snow_mm": weather_d.get(d, {}).get("snow_mm"),
                         "temp_avg": weather_d.get(d, {}).get("temp_avg"),
                         "dow": F.weekday_of(d),
                         **flags.get(d, {})} for d, t in sorted(daily_totals_from_st.items())])
    save("elasticity.json", {"main": el_main, "with_anomaly": el_all})
    save("bike.json", {
        "months": [{"month": m, "kept": bm["kept"], "dropped": bm["dropped"],
                    "avg_duration_min": bm["avg_duration_min"],
                    "avg_distance_m": bm["avg_distance_m"],
                    "hourly": bm["hourly"], "member_split": bm["member_split"],
                    "stations": bm["stations"][:900]}
                   for m, bm in bike_months.items()],
        "od": od_links[:2000],
    })
    step("L3-c 地标（OSM）")
    lm = []
    if (PROCESSED / "landmarks.json").exists():
        import json as _json
        lm = _json.loads((PROCESSED / "landmarks.json").read_text(encoding="utf-8"))
        print(f"    [ok] 地标 {len(lm)} 处（已缓存）")
    else:
        try:
            lm = landmarks.fetch()
        except Exception as e:  # noqa: BLE001
            print(f"    [--] 地标抓取失败：{str(e)[:80]}")

    save("landmarks.json", lm)
    save("gtfs_graph.json", g)
    save("meta.json", {
        "city": CITY["name"], "city_en": CITY["name_en"], "year": YEAR,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "station_count": len(rows), "gtfs_stations": len(g["stations"]),
        "line_count": len(g["lines"]), "daily_days": len(daily_totals_from_st),
        "anomaly_days": n_anom, "drift_pct": round(drift, 2),
        "bike_months": list(bike_months.keys()),
        "rain_threshold_mm": RAIN_THRESHOLD_MM,
        "peak_hours": [7, 8, 9, 17, 18, 19],
        "mode": "subway only",
    })

    step(f"完成，用时 {time.time() - t0:.0f}s")
    print("\n 脆弱性 Top-8（综合需求规模 / 峰均比 / 降雨敏感）")
    for r in rows[:8]:
        print(f"  {r['name'][:34]:<36} {str(r['borough'])[:10]:<11} "
              f"日均{r['avg_daily']:>8,.0f}  峰均{r['peak_ratio']}  "
              f"雨{r['rain_pct']}%  可达{r['reach_30']}")
    return 0


def _c(g: dict, sid: str) -> tuple[float, float]:
    for s in g["stations"]:
        if s["id"] == sid:
            return s["lon"], s["lat"]
    return 0.0, 0.0


if __name__ == "__main__":
    raise SystemExit(main(force="--force" in sys.argv))
