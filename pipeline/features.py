"""特征工程：把真实客流、GTFS 拓扑、气象、Citi Bike 合成为可分析、可解释的指标。

论文对应 3.3 / 3.4 / 3.5 节。
所有指标要么是**实测派生**（由真实记录聚合而成），要么明确标注 `modeled_`。
"""
from __future__ import annotations

import heapq
import math
import statistics
from collections import defaultdict
from datetime import date

import numpy as np

from pipeline.config import (
    BIKE_STATION_MATCH_M,
    HOURS, RAIN_THRESHOLD_MM, REACH_MINUTES, TRANSFER_PENALTY_MIN,
    WALK_ACCESS_MIN, WEIGHTS,
)
from pipeline.sources.base import haversine_m

# ---------------------------------------------------------------- 日历
# 2024 年美国联邦假日 + 纽约市特有的高影响日（决策 D）
HOLIDAYS_2024 = {
    "2024-01-01": "New Year's Day",
    "2024-01-15": "MLK Day",
    "2024-02-19": "Presidents Day",
    "2024-05-27": "Memorial Day",
    "2024-06-19": "Juneteenth",
    "2024-07-04": "Independence Day",
    "2024-09-02": "Labor Day",
    "2024-10-14": "Columbus Day",
    "2024-11-11": "Veterans Day",
    "2024-11-28": "Thanksgiving",
    "2024-11-29": "Day after Thanksgiving",
    "2024-12-24": "Christmas Eve",
    "2024-12-25": "Christmas Day",
    "2024-12-31": "New Year's Eve",
}


def weekday_of(d: str) -> int:
    """0=周一 … 6=周日。"""
    return date.fromisoformat(d[:10]).weekday()


# ---------------------------------------------------------------- OLS
def ols(X: np.ndarray, y: np.ndarray):
    """最小二乘 + 标准误。返回 (beta, se, t, r2, n, k)。"""
    n, k = X.shape
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    ssr = float(resid @ resid)
    sst = float(((y - y.mean()) ** 2).sum()) or 1e-12
    r2 = 1 - ssr / sst
    dof = max(n - k, 1)
    sigma2 = ssr / dof
    try:
        cov = sigma2 * np.linalg.pinv(X.T @ X)
        se = np.sqrt(np.diag(cov))
    except np.linalg.LinAlgError:
        se = np.full(k, np.nan)
    with np.errstate(divide="ignore", invalid="ignore"):
        t = np.where(se > 0, beta / se, np.nan)
    return beta, se, t, r2, n, k


def two_sided_p(t: float, dof: int) -> float:
    """正态近似（n 大时与 t 分布几乎一致，论文中说明即可）。"""
    if not np.isfinite(t):
        return float("nan")
    z = abs(t)
    # 正态尾概率的初等近似（Abramowitz-Stegun 26.2.17 的互补）
    return float(2 * (1 - 0.5 * (1 + math.erf(z / math.sqrt(2)))))


# ---------------------------------------------------------------- 气象聚合
def weather_daily(hourly: list[dict]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for w in hourly:
        d = (w.get("time") or "")[:10]
        if not d:
            continue
        r = out.setdefault(d, {"rain_mm": 0.0, "snow_mm": 0.0, "tmax": None, "tmin": None,
                               "rain_hours": 0, "rh_sum": 0.0, "rh_n": 0})
        rain = w.get("rain_mm") or 0.0
        r["rain_mm"] += rain
        r["snow_mm"] += w.get("snow_mm") or 0.0
        if rain >= RAIN_THRESHOLD_MM:
            r["rain_hours"] += 1
        t = w.get("temp_c")
        if t is not None:
            r["tmax"] = t if r["tmax"] is None else max(r["tmax"], t)
            r["tmin"] = t if r["tmin"] is None else min(r["tmin"], t)
        if w.get("rh") is not None:
            r["rh_sum"] += w["rh"]
            r["rh_n"] += 1
    for d, r in out.items():
        r["temp_avg"] = round((r["tmax"] + r["tmin"]) / 2, 1) if r["tmax"] is not None else None
        r["rh"] = round(r["rh_sum"] / r["rh_n"], 0) if r["rh_n"] else None
        r["rain_mm"] = round(r["rain_mm"], 2)
        r["snow_mm"] = round(r["snow_mm"], 2)
        r.pop("rh_sum", None)
        r.pop("rh_n", None)
    return out


# ---------------------------------------------------------------- 站点日聚合
def merge_station_daily(chunks: list[list[dict]]) -> dict[str, dict[str, dict]]:
    """{station_id: {date: {r, t}}}，同一天同一站若多次出现则累加（决策 M）。"""
    out: dict[str, dict[str, dict]] = defaultdict(dict)
    for rows in chunks:
        for row in rows:
            sid = row["station_complex_id"]
            d = (row.get("d") or "")[:10]
            if not d:
                continue
            cell = out[sid].setdefault(d, {"r": 0.0, "t": 0.0})
            cell["r"] += float(row.get("r") or 0)
            cell["t"] += float(row.get("t") or 0)
    return out


def merge_network_hourly(chunks: list[list[dict]]) -> dict[str, dict[int, float]]:
    out: dict[str, dict[int, float]] = defaultdict(lambda: defaultdict(float))
    for rows in chunks:
        for row in rows:
            d = (row.get("d") or "")[:10]
            if not d:
                continue
            out[d][int(float(row.get("hh") or 0))] += float(row.get("r") or 0)
    return out


def anomaly_flags(daily_totals: dict[str, float], weather_d: dict[str, dict]) -> dict[str, dict]:
    """决策 D：节假日 / 极端天气 / 停运日。返回 {date: {is_anomaly, anomaly_reason}}。"""
    from pipeline.config import DISRUPTION_RATIO, EXTREME_RAIN_MM, EXTREME_SNOW_MM

    vals = [v for v in daily_totals.values() if v > 0]
    med = statistics.median(vals) if vals else 0.0
    flags: dict[str, dict] = {}
    for d, total in daily_totals.items():
        reason = []
        if d in HOLIDAYS_2024:
            reason.append("holiday")
        w = weather_d.get(d, {})
        if (w.get("rain_mm") or 0) >= EXTREME_RAIN_MM:
            reason.append("extreme_rain")
        if (w.get("snow_mm") or 0) >= EXTREME_SNOW_MM:
            reason.append("extreme_snow")
        if med and total < med * DISRUPTION_RATIO:
            reason.append("service_disruption")
        flags[d] = {"is_anomaly": 1 if reason else 0, "anomaly_reason": ",".join(reason)}
    return flags


# ---------------------------------------------------------------- 降雨弹性
def rain_elasticity(daily_totals: dict[str, float], weather_d: dict[str, dict],
                    flags: dict[str, dict], include_anomaly: bool = False) -> dict:
    """回归：log(日客流) ~ 降水(mm) + 是否降雨 + 星期 + 月份。

    含/不含异常日两组结果都返回，供论文做敏感性对比（决策 D）。
    """
    rows = []
    for d, total in daily_totals.items():
        if total <= 0:
            continue
        if not include_anomaly and flags.get(d, {}).get("is_anomaly"):
            continue
        w = weather_d.get(d)
        if not w:
            continue
        rows.append((d, total, w.get("rain_mm") or 0.0, w.get("snow_mm") or 0.0,
                     (w.get("temp_avg") if w.get("temp_avg") is not None else 12.0)))

    if len(rows) < 60:
        return {"n": len(rows), "error": "样本不足"}

    n = len(rows)
    # 设计矩阵：常数 + 降水 + 是否降雨 + 气温 + 星期(6) + 月份(11)
    X = np.zeros((n, 4 + 6 + 11))
    y = np.zeros(n)
    for i, (d, total, rain, snow, temp) in enumerate(rows):
        X[i, 0] = 1.0
        X[i, 1] = rain
        X[i, 2] = 1.0 if rain >= RAIN_THRESHOLD_MM else 0.0
        X[i, 3] = temp
        wd = weekday_of(d)
        if wd > 0:
            X[i, 3 + wd] = 1.0
        month = int(d[5:7])
        if month > 1:
            X[i, 9 + (month - 1)] = 1.0
        y[i] = math.log(total)

    beta, se, t, r2, nn, k = ols(X, y)

    def rep(idx, label):
        return {
            "label": label,
            "coef": round(float(beta[idx]), 5),
            "se": round(float(se[idx]), 5),
            "t": round(float(t[idx]), 2),
            "p": round(two_sided_p(float(t[idx]), nn - k), 4),
            # 系数在 log 尺度：换算成百分比效应
            "pct": round((math.exp(float(beta[idx])) - 1) * 100, 2),
        }

    return {
        "n": nn,
        "params": k,
        "r2": round(r2, 4),
        "rain_mm": rep(1, "每 1mm 降水的日客流变化"),
        "rain_day": rep(2, "降雨日相对非降雨日"),
        "temp": rep(3, "每 1°C 的日客流变化"),
        "include_anomaly": include_anomaly,
    }


def hourly_rain_effect(hourly_totals: dict[str, dict[int, float]],
                       weather_h: dict[str, dict[int, dict]]) -> list[dict]:
    """按小时看「降雨 vs 不降雨」的客流差异 —— 支撑「雨天早晚高峰反向变化」这一洞察。"""
    acc: dict[int, dict[str, list[float]]] = {h: {"rain": [], "dry": []} for h in HOURS}
    for d, hs in hourly_totals.items():
        wh = weather_h.get(d, {})
        for h, v in hs.items():
            if h not in acc or v <= 0:
                continue
            rain = (wh.get(h, {}).get("rain_mm") or 0.0)
            acc[h]["rain" if rain >= RAIN_THRESHOLD_MM else "dry"].append(v)
    out = []
    for h in HOURS:
        r, dr = acc[h]["rain"], acc[h]["dry"]
        if len(r) >= 5 and len(dr) >= 5:
            mr, md = statistics.mean(r), statistics.mean(dr)
            out.append({"hour": h, "rain_mean": round(mr, 0), "dry_mean": round(md, 0),
                        "n_rain": len(r), "n_dry": len(dr),
                        "pct": round((mr - md) / md * 100, 2) if md else 0.0})
    return out


def hourly_rain_effect_adjusted(hourly_totals: dict[str, dict[int, float]],
                                weather_h: dict[str, dict[int, dict]],
                                flags: dict[str, dict],
                                weekday_only: bool = True,
                                exclude_anomaly: bool = True) -> list[dict]:
    """对 ``hourly_rain_effect`` 的构成偏差做校正：只比工作日、剔除异常日。

    ``pct``      = 工作日 + 非异常日的原始差值；
    ``pct_month``= 按月分层（每个月的雨/晴差值再按雨小时数加权），
                   用来吸收「雨天集中在哪些月份」的季节构成。
    原函数保留作「未校正」对照，两者一起写盘，论文里作为稳健性检验。
    """
    acc: dict[int, dict[str, list[float]]] = {h: {"rain": [], "dry": []} for h in HOURS}
    by_month: dict[int, dict[int, dict[str, list[float]]]] = {
        h: defaultdict(lambda: {"rain": [], "dry": []}) for h in HOURS
    }
    for d, hs in hourly_totals.items():
        f = flags.get(d) or {}
        if weekday_only and weekday_of(d) >= 5:
            continue
        if exclude_anomaly and f.get("is_anomaly"):
            continue
        month = int(d[5:7])
        for h, v in hs.items():
            if h not in acc or v <= 0:
                continue
            rain = (weather_h.get(d, {}).get(h, {}).get("rain_mm") or 0.0) >= RAIN_THRESHOLD_MM
            key = "rain" if rain else "dry"
            acc[h][key].append(v)
            by_month[h][month][key].append(v)

    out = []
    for h in HOURS:
        r, dr = acc[h]["rain"], acc[h]["dry"]
        if len(r) < 5 or len(dr) < 5:
            continue
        mr, md = statistics.mean(r), statistics.mean(dr)
        num = den = 0.0
        months = 0
        for cell in by_month[h].values():
            if len(cell["rain"]) >= 3 and len(cell["dry"]) >= 3:
                pm = (statistics.mean(cell["rain"]) / statistics.mean(cell["dry"]) - 1) * 100
                num += pm * len(cell["rain"])
                den += len(cell["rain"])
                months += 1
        out.append({"hour": h, "rain_mean": round(mr, 0), "dry_mean": round(md, 0),
                    "n_rain": len(r), "n_dry": len(dr),
                    "pct": round((mr - md) / md * 100, 2) if md else 0.0,
                    "pct_month": round(num / den, 2) if den else None,
                    "n_months": months})
    return out


# ---------------------------------------------------------------- 可达性
def build_graph(gtfs: dict) -> dict[str, list[tuple[str, float, str]]]:
    adj: dict[str, list[tuple[str, float, str]]] = defaultdict(list)
    for e in gtfs["edges"]:
        adj[e["a"]].append((e["b"], float(e["minutes"]), e["route"]))
        adj[e["b"]].append((e["a"], float(e["minutes"]), e["route"]))
    for t in gtfs["transfers"]:
        adj[t["a"]].append((t["b"], float(t["minutes"]), "WALK"))
        adj[t["b"]].append((t["a"], float(t["minutes"]), "WALK"))
    return adj


def reachable(adj, start: str, budget: float, penalty: float = TRANSFER_PENALTY_MIN) -> int:
    best: dict[tuple[str, str | None], float] = {(start, None): 0.0}
    pq = [(0.0, start, None)]
    seen_stations = {start}
    while pq:
        t, node, line = heapq.heappop(pq)
        if t > best.get((node, line), 1e9):
            continue
        for nxt, w, ln in adj.get(node, []):
            extra = 0.0
            if line is not None and ln != line and ln != "WALK" and line != "WALK":
                extra = penalty
            nt = t + w + extra
            if nt > budget:
                continue
            key = (nxt, ln)
            if nt < best.get(key, 1e9):
                best[key] = nt
                seen_stations.add(nxt)
                heapq.heappush(pq, (nt, nxt, ln))
    return len(seen_stations) - 1


def reachability(gtfs: dict, weather_d: dict[str, dict]) -> dict[str, dict]:
    """真实时刻表可达性（决策 L：两个口径 —— 纯乘车 / 含 8 分钟步行接驳）。"""
    adj = build_graph(gtfs)
    out: dict[str, dict] = {}
    for s in gtfs["stations"]:
        sid = s["id"]
        out[sid] = {
            "reach_30": reachable(adj, sid, REACH_MINUTES),
            "reach_30_walk": reachable(adj, sid, REACH_MINUTES - WALK_ACCESS_MIN),
        }
    vals = [v["reach_30"] for v in out.values()]
    print(f"    可达性：30 分钟内平均可达 {statistics.mean(vals):.1f} 站，"
          f"最大 {max(vals)}，最小 {min(vals)}")
    return out


# ---------------------------------------------------------------- 站点指标
def station_metrics(stations: list[dict], daily: dict[str, dict[str, dict]],
                    flags: dict[str, dict], weather_d: dict[str, dict],
                    reach_map: dict[str, dict], gtfs: dict) -> list[dict]:
    # GTFS 站 → MTA 复合站映射（300 m，决策 F）
    gtfs_st = gtfs["stations"]
    # GTFS 父站 → 途经线路名集合（用于正确统计复合站的线路数）
    gtfs_routes: dict[str, set[str]] = defaultdict(set)
    for ln in gtfs["lines"]:
        label = ln.get("name") or ln["id"]
        for sid in ln["stops"]:
            gtfs_routes[sid].add(label)
    rows = []
    for st in stations:
        sid = st["station_complex_id"]
        name = st["station_complex"]
        try:
            lon, lat = float(st["longitude"]), float(st["latitude"])
        except (TypeError, ValueError):
            continue

        series = daily.get(sid, {})
        if not series:
            continue

        # 正常日（决策 D）
        normal = {d: v for d, v in series.items() if not flags.get(d, {}).get("is_anomaly")}
        vals = [v["r"] for v in normal.values() if v["r"] > 0]
        if not vals:
            continue

        weekday_vals = [v["r"] for d, v in normal.items()
                        if weekday_of(d) < 5 and v["r"] > 0]
        weekend_vals = [v["r"] for d, v in normal.items()
                        if weekday_of(d) >= 5 and v["r"] > 0]
        trans = [v["t"] for v in normal.values()]

        # 该站附近 300 m 内**所有** GTFS 父站。
        # 一个 MTA 复合站通常对应多个 GTFS 父站（如时代广场对应 1/2/3、7、N/Q/R/W、S、A/C/E 各自的父站），
        # 只取最近的一个会严重低估途经线路数——必须按 300 m 半径全部汇总。
        near, best, bestd = [], None, 1e9
        for g in gtfs_st:
            dd = haversine_m(lon, lat, g["lon"], g["lat"])
            if dd <= BIKE_STATION_MATCH_M:
                near.append(g)
            if dd < bestd:
                best, bestd = g, dd
        reach = reach_map.get(best["id"], {}) if best and bestd <= BIKE_STATION_MATCH_M else {}
        lines_here: set[str] = set()
        for g in near:
            lines_here |= gtfs_routes.get(g["id"], set())

        # 该站降雨日/晴日对比（站点级弹性）
        rain_days = [v["r"] for d, v in normal.items()
                     if (weather_d.get(d, {}).get("rain_mm") or 0) >= RAIN_THRESHOLD_MM]
        dry_days = [v["r"] for d, v in normal.items()
                    if (weather_d.get(d, {}).get("rain_mm") or 0) < RAIN_THRESHOLD_MM]
        rain_pct = None
        if len(rain_days) >= 10 and len(dry_days) >= 10:
            mr, md = statistics.mean(rain_days), statistics.mean(dry_days)
            if md:
                rain_pct = round((mr - md) / md * 100, 2)

        rows.append({
            "id": sid,
            "name": name,
            "borough": st.get("borough"),
            "lon": lon, "lat": lat,
            "gtfs_id": best["id"] if bestd <= 300 else None,
            "gtfs_dist_m": round(bestd, 0) if bestd < 1e9 else None,
            "total_riders": int(sum(vals)),
            "avg_daily": round(statistics.mean(vals), 0),
            "avg_weekday": round(statistics.mean(weekday_vals), 0) if weekday_vals else None,
            "avg_weekend": round(statistics.mean(weekend_vals), 0) if weekend_vals else None,
            "weekend_ratio": round(statistics.mean(weekend_vals) / statistics.mean(weekday_vals), 3)
            if weekend_vals and weekday_vals and statistics.mean(weekday_vals) else None,
            "cv": round(statistics.pstdev(vals) / statistics.mean(vals), 3) if len(vals) > 1 else None,
            "transfer_share": round(sum(trans) / sum(vals), 4) if sum(vals) else None,
            "rain_pct": rain_pct,
            "n_days": len(vals),
            "reach_30": reach.get("reach_30"),
            "reach_30_walk": reach.get("reach_30_walk"),
            "n_lines": len(lines_here),
            "gtfs_ids": [g["id"] for g in near],
        })
    return rows


def station_hour_profile(chunks: list[list[dict]]) -> dict[str, list[float]]:
    """站 × 小时：4 个代表性周的合计，归一化为日内形状。"""
    acc: dict[str, list[float]] = defaultdict(lambda: [0.0] * 24)
    for rows in chunks:
        for row in rows:
            sid = row.get("station_complex_id")
            h = int(float(row.get("hh") or 0))
            if sid is None or not (0 <= h < 24):
                continue
            acc[sid][h] += float(row.get("r") or 0)
    return dict(acc)


def add_peak_and_score(rows: list[dict], hourly: dict[str, list[float]]) -> list[dict]:
    """补峰时、峰均比，并合成脆弱性综合分（论文 3.5 节）。"""
    for r in rows:
        prof = hourly.get(r["id"])
        if prof and sum(prof) > 0:
            peak_h = max(range(24), key=lambda h: prof[h])
            mean_h = sum(prof) / 24
            r["peak_hour"] = peak_h
            r["peak_ratio"] = round(prof[peak_h] / mean_h, 3) if mean_h else None
            r["hourly_shape"] = [round(v / sum(prof), 5) for v in prof]
        else:
            r["peak_hour"] = None
            r["peak_ratio"] = None
            r["hourly_shape"] = None

    def norm(key, invert=False):
        vals = [r[key] for r in rows if isinstance(r.get(key), (int, float))]
        if not vals:
            return lambda _v: 0.0
        lo, hi = min(vals), max(vals)
        span = (hi - lo) or 1.0

        def f(v):
            if not isinstance(v, (int, float)):
                return 0.0
            x = (v - lo) / span
            return 1 - x if invert else x
        return f

    nd = norm("avg_daily")
    npk = norm("peak_ratio")
    nr = norm("rain_pct", invert=True)   # 降雨时掉得越多，越脆弱

    for r in rows:
        r["vulnerability"] = round(
            WEIGHTS["demand"] * nd(r["avg_daily"])
            + WEIGHTS["peak_ratio"] * npk(r["peak_ratio"])
            + WEIGHTS["rain_drop"] * nr(r["rain_pct"]), 4)
    rows.sort(key=lambda x: -(x["vulnerability"] or 0))
    return rows


# ---------------------------------------------------------------- 网格
def grid_cells(rows: list[dict], size_deg: float = 0.01) -> list[dict]:
    """把站点客流聚合到 ~1.1 km 网格，供地图热力底图使用。"""
    cells: dict[tuple[int, int], dict] = {}
    for r in rows:
        i = math.floor(r["lon"] / size_deg)
        j = math.floor(r["lat"] / size_deg)
        c = cells.get((i, j))
        if c is None:
            c = cells[(i, j)] = {"lon": (i + 0.5) * size_deg, "lat": (j + 0.5) * size_deg,
                                 "riders": 0.0, "stations": 0, "vuln": 0.0}
        c["riders"] += r["avg_daily"] or 0
        c["stations"] += 1
        c["vuln"] += r["vulnerability"] or 0
    out = list(cells.values())
    for c in out:
        c["riders"] = int(c["riders"])
        c["vuln"] = round(c["vuln"] / max(c["stations"], 1), 4)
    out.sort(key=lambda c: -c["riders"])
    return out
