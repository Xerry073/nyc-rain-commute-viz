"""口径审计复算：三套雨效 + 固定效应 + 稳健性。

用法（在项目根目录）：
    python review/audit_rain.py

只读 data/raw 与 web/public/data，不修改任何文件。
"""
from __future__ import annotations

import datetime as dt
import glob
import json
import math
import statistics
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline import features as F  # noqa: E402


def load_network_hourly() -> dict[str, dict[int, float]]:
    net: dict[str, dict[int, float]] = {}
    for path in glob.glob(str(ROOT / "data/raw/mta__network_hourly_*.json")):
        for row in json.load(open(path, encoding="utf-8")):
            day, hour = row["d"][:10], int(row["hh"])
            net.setdefault(day, {})[hour] = net.get(day, {}).get(hour, 0.0) + float(row["r"])
    return net


def load_weather_hourly() -> dict[str, dict[int, dict[str, float]]]:
    meteo = json.load(open(ROOT / "data/raw/meteo_year.json", encoding="utf-8"))["hourly"]
    out: dict[str, dict[int, dict[str, float]]] = {}
    for t, p in zip(meteo["time"], meteo["precipitation"]):
        out.setdefault(t[:10], {})[int(t[11:13])] = {"rain_mm": p or 0.0}
    return out


def load_daily() -> list[dict]:
    return json.load(open(ROOT / "web/public/data/daily.json", encoding="utf-8"))


def ols_cluster(X: np.ndarray, y: np.ndarray, groups: np.ndarray) -> tuple[np.ndarray, np.ndarray, float]:
    n, k = X.shape
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    uniq = {g: i for i, g in enumerate(sorted(set(groups)))}
    idx = np.array([uniq[g] for g in groups])
    meat = np.zeros((k, k))
    for gi in range(len(uniq)):
        mask = idx == gi
        s = X[mask].T @ resid[mask]
        meat += np.outer(s, s)
    bread = np.linalg.inv(X.T @ X)
    g_count = len(uniq)
    cov = bread @ meat @ bread * (g_count / (g_count - 1)) * ((n - 1) / (n - k))
    se = np.sqrt(np.diag(cov))
    r2 = 1 - (resid @ resid) / ((y - y.mean()) @ (y - y.mean()))
    return beta, se, r2


def pct(beta: float) -> float:
    return 100 * (math.exp(beta) - 1)


def report_three_definitions(net, weather, daily):
    flags = {r["date"]: {"is_anomaly": bool(r.get("is_anomaly"))} for r in daily}
    naive = F.hourly_rain_effect(net, weather)
    adj = F.hourly_rain_effect_adjusted(net, weather, flags)
    n_by_hour = {r["hour"]: r for r in naive}
    a_by_hour = {r["hour"]: r for r in adj}
    am = [7, 8, 9]
    pm = [17, 18, 19]

    def mean(rows, key):
        return sum(r[key] for r in rows) / len(rows)

    print("\n== 三套口径（7–9 / 17–19 均值） ==")
    print("未校正（全部日）      : 早 %+.2f%%  晚 %+.2f%%" % (mean([n_by_hour[h] for h in am], "pct"), mean([n_by_hour[h] for h in pm], "pct")))
    print("工作日 + 剔异常（pct）: 早 %+.2f%%  晚 %+.2f%%" % (mean([a_by_hour[h] for h in am], "pct"), mean([a_by_hour[h] for h in pm], "pct")))
    print("再按月分层（pct_month）: 早 %+.2f%%  晚 %+.2f%%" % (mean([a_by_hour[h] for h in am], "pct_month"), mean([a_by_hour[h] for h in pm], "pct_month")))
    print("  逐小时 pct_month 的月份数：", {h: a_by_hour[h]["n_months"] for h in am + pm})


def report_fixed_effects(net, weather, daily):
    anomaly = {r["date"] for r in daily if r.get("is_anomaly")}
    rows = []
    for day, hours in net.items():
        for hour, total in hours.items():
            if total > 0:
                rows.append((day, hour, total, weather.get(day, {}).get(hour, {}).get("rain_mm", 0.0)))

    def fit(subset, label, continuous=False):
        n = len(subset)
        y = np.log(np.array([r[2] for r in subset], dtype=float))
        cols = [np.ones(n)]
        names = ["const"]
        for name, lo, hi in [("早 7–9", 7, 9), ("晚 17–19", 17, 19), ("其他时段", -1, -1)]:
            if continuous:
                if lo >= 0:
                    v = np.array([r[3] if lo <= r[1] <= hi else 0.0 for r in subset])
                else:
                    v = np.array([r[3] if not (7 <= r[1] <= 9 or 17 <= r[1] <= 19) else 0.0 for r in subset])
                names.append(name + " (mm)")
            else:
                if lo >= 0:
                    v = np.array([1.0 if (r[3] >= 0.1 and lo <= r[1] <= hi) else 0.0 for r in subset])
                else:
                    v = np.array([1.0 if (r[3] >= 0.1 and not (7 <= r[1] <= 9 or 17 <= r[1] <= 19)) else 0.0 for r in subset])
                names.append(name)
            cols.append(v)
        # hour FE, month FE, within-day-type weekday FE
        for h in range(1, 24):
            cols.append(np.array([1.0 if r[1] == h else 0.0 for r in subset]))
        for m in range(2, 13):
            cols.append(np.array([1.0 if int(r[0][5:7]) == m else 0.0 for r in subset]))
        dows = sorted({F.weekday_of(r[0]) for r in subset})
        baseline = dows[0]
        for d in dows[1:]:
            cols.append(np.array([1.0 if F.weekday_of(r[0]) == d else 0.0 for r in subset]))
        X = np.column_stack(cols)
        groups = np.array([r[0] for r in subset])
        beta, se, r2 = ols_cluster(X, y, groups)
        print("\n%s（n=%d, R²=%.3f，按日聚类）" % (label, n, r2))
        for i, name in enumerate(names[1:], start=1):
            lo = pct(beta[i] - 1.96 * se[i])
            hi = pct(beta[i] + 1.96 * se[i])
            print("  %-12s %+7.2f%%  (t=%+.1f)  95%%CI [%+.2f, %+.2f]" % (name, pct(beta[i]), beta[i] / se[i], lo, hi))

    clean = [r for r in rows if r[0] not in anomaly]
    weekday = [r for r in clean if F.weekday_of(r[0]) < 5]
    weekend = [r for r in clean if F.weekday_of(r[0]) >= 5]
    fit(weekday, "工作日、剔异常（雨日哑变量）")
    fit(weekday, "工作日、剔异常（雨量连续）", continuous=True)
    fit(weekend, "周末、剔异常（雨日哑变量）")
    fit(weekend, "周末、剔异常（雨量连续）", continuous=True)


def report_robustness(daily, weather_raw):
    # 日级回归：完全复刻 pipeline.features.rain_elasticity 的设计矩阵，再加天气项
    daily_by_date = {r["date"]: r for r in daily}
    hourly = weather_raw["hourly"]
    extra_by_date = {}
    for i, t in enumerate(hourly["time"]):
        day = t[:10]
        e = extra_by_date.setdefault(day, {"rh": [], "wind": [], "rain_hours": 0, "rain_max": 0.0})
        p = hourly["precipitation"][i] or 0.0
        e["rh"].append(hourly["relative_humidity_2m"][i] or 0.0)
        e["wind"].append(hourly["wind_speed_10m"][i] or 0.0)
        e["rain_hours"] += int(p >= 0.1)
        e["rain_max"] = max(e["rain_max"], p)

    rows = []
    for day, r in daily_by_date.items():
        if r["total"] <= 0 or r.get("is_anomaly"):
            continue
        e = extra_by_date.get(day)
        if not e:
            continue
        rows.append(dict(day=day, total=r["total"], rain=r["rain_mm"] or 0.0,
                         temp=r["temp_avg"] if r["temp_avg"] is not None else 12.0,
                         rh=statistics.mean(e["rh"]), wind=statistics.mean(e["wind"]),
                         rain_hours=e["rain_hours"], rain_max=e["rain_max"],
                         snow_day=1.0 if (r["snow_mm"] or 0.0) >= 0.1 else 0.0))

    def fit(extras, label):
        n = len(rows)
        cols = [np.ones(n),
                np.array([r["rain"] for r in rows]),
                np.array([1.0 if r["rain"] >= 0.1 else 0.0 for r in rows]),
                np.array([r["temp"] for r in rows])]
        for d in range(1, 7):
            cols.append(np.array([1.0 if F.weekday_of(r["day"]) == d else 0.0 for r in rows]))
        for m in range(2, 13):
            cols.append(np.array([1.0 if int(r["day"][5:7]) == m else 0.0 for r in rows]))
        cols.extend(extras)
        X = np.column_stack(cols)
        y = np.log(np.array([r["total"] for r in rows], dtype=float))
        beta, *_ = np.linalg.lstsq(X, y, rcond=None)
        resid = y - X @ beta
        k = X.shape[1]
        inv = np.linalg.inv(X.T @ X)
        s = (X * resid[:, None]).T @ (X * resid[:, None])
        cov = inv @ s @ inv * n / (n - k)
        se = np.sqrt(np.diag(cov))
        r2 = 1 - (resid @ resid) / ((y - y.mean()) @ (y - y.mean()))
        print("  %-34s rain_mm=%+.3f%% (t=%+.1f)  rain_day=%+.2f%% (t=%+.1f)  R²=%.4f"
              % (label, pct(beta[1]), beta[1] / se[1], pct(beta[2]), beta[2] / se[2], r2))

    print("\n== 日级回归稳健性（n=%d） ==" % len(rows))
    fit([], "基准（含温度线性项）")
    fit([np.array([((r["temp"] - 20) ** 2) / 100 for r in rows])], "+ 温度二次项")
    fit([np.array([r["wind"] for r in rows]),
         np.array([r["snow_day"] for r in rows])], "+ 风速 + 雪日")
    fit([np.array([r["rh"] for r in rows])], "+ 湿度")
    fit([np.array([r["rh"] for r in rows]),
         np.array([r["rain_hours"] for r in rows]),
         np.array([r["rain_max"] for r in rows])], "+ 湿度 + 雨时数 + 最大小时雨")


def report_anomalies(daily):
    print("\n== 正向尖峰（未被 is_anomaly 标记的前 12 天） ==")
    for r in sorted(daily, key=lambda x: -x["total"])[:12]:
        print("  %s  %10.0f  rain=%.1fmm  anomaly=%s" % (r["date"], r["total"], r["rain_mm"] or 0.0, bool(r.get("is_anomaly"))))
    marathon = [r for r in daily if r["date"] == "2024-11-03"]
    if marathon:
        print("  2024-11-03（NYC 马拉松周日）: %.0f" % marathon[0]["total"])


def report_moran():
    stations = json.load(open(ROOT / "web/public/data/stations.json", encoding="utf-8"))
    n = len(stations)
    lat = np.radians(np.array([s["lat"] for s in stations]))
    lon = np.radians(np.array([s["lon"] for s in stations]))
    dlat = lat[:, None] - lat[None, :]
    dlon = lon[:, None] - lon[None, :]
    a = np.sin(dlat / 2) ** 2 + np.cos(lat[:, None]) * np.cos(lat[None, :]) * np.sin(dlon / 2) ** 2
    dist = 6371.0 * 2 * np.arcsin(np.sqrt(np.clip(a, 0, 1)))
    np.fill_diagonal(dist, np.inf)
    k = 8
    W = np.zeros((n, n))
    idx = np.argsort(dist, axis=1)[:, :k]
    for i in range(n):
        W[i, idx[i]] = 1.0 / k

    rng = np.random.default_rng(42)

    def moran(v):
        z = v - v.mean()
        obs = (n / W.sum()) * (z @ W @ z) / (z @ z)
        perm = 0
        for _ in range(499):
            zp = rng.permutation(z)
            if abs((n / W.sum()) * (zp @ W @ zp) / (zp @ zp)) >= abs(obs):
                perm += 1
        return obs, (perm + 1) / 500

    print("\n== 空间自相关（8-NN 行标准化，499 次置换） ==")
    for key in ["rain_pct", "vulnerability"]:
        v = np.array([s[key] for s in stations], dtype=float)
        i_val, p_val = moran(v)
        print("  %-14s Moran's I = %+.3f  (p=%.3f)" % (key, i_val, p_val))


def main():
    net = load_network_hourly()
    weather = load_weather_hourly()
    daily = load_daily()
    print("数据：%d 天 / %d 个站×时小时" % (len(net), sum(len(v) for v in net.values())))
    report_three_definitions(net, weather, daily)
    report_fixed_effects(net, weather, daily)
    report_robustness(daily, json.load(open(ROOT / "data/raw/meteo_year.json", encoding="utf-8")))
    report_anomalies(daily)
    report_moran()


if __name__ == "__main__":
    main()
